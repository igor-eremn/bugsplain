"""Adds trace calls to a copy of the user's C++ and records a run of it."""
import json
import re
from pathlib import Path

from ...errors import BugsplainError
from ...runner import TIMEOUT, choose_function, execute, functions, run, syntax_tree
from .. import schema

# The only text the tracer may add. strip() removes exactly this, so anything else shows up as a changed line.
ADDED = re.compile(rb"BUGSPLAIN_STEP\(\d+(?:, BUGSPLAIN_VAR\(\w+\))*\)[;,] | BUGSPLAIN_LOCAL\(\w+\);"
                   rb"|BUGSPLAIN_BEGIN | BUGSPLAIN_END")
# Comments and quoted text, so that a `;` inside them doesn't count as the end of a statement.
TOKEN = re.compile(rb"//[^\n]*|/\*.*?\*/|\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'|.", re.S)


def trace(source, test, expect, out, function=None, timeout=TIMEOUT):
    """Run the test, then trace it into trace.jsonl if it fails. Returns the result of the run."""
    source, out = Path(source).resolve(), Path(out)
    result = run(source, test, expect, out, function, timeout)
    if result["outcome"] in ("pass", "compile_error"):
        return result
    code = source.read_bytes()
    # shortcut: malloc'd nodes aren't in the registry, so they would wrongly show as invalid. Wrap malloc if C code matters.
    if re.search(rb"\b(malloc|calloc|realloc)\s*\(", code):
        raise BugsplainError("Can't trace memory from malloc yet, only from new.")
    tree, _ = syntax_tree(source, code, out / "original")
    traced = instrument(code, tree)
    safety_check(code, traced)

    path, partial = out / "trace.jsonl", out / "trace.partial"
    partial.unlink(missing_ok=True)
    again = execute(source, traced, choose_function(tree, function), result["test"], result["expected"],
                    out / "traced", timeout, trace=partial)
    for key in ("outcome", "actual", "signal"):
        if result.get(key) != again.get(key):
            raise BugsplainError(f"The traced copy didn't fail the same way as the original, so its trace can't be "
                                 f"trusted. {key}: {result.get(key)} became {again.get(key)}.")
    partial.write_text(finish(partial, traced, result["outcome"]))
    schema.read(partial)
    partial.rename(path)
    return result


def finish(partial, traced, outcome):
    """The recorded lines plus the final line."""
    text = partial.read_text(errors="replace")
    lines = text[:text.rfind("\n") + 1].splitlines()  # a killed program can leave half a line
    truncated = bool(lines) and "truncated" in json.loads(lines[-1])
    if truncated:
        lines.pop()
    shown = set()
    for line in lines:
        step = json.loads(line)
        shown |= {*step["vars"], *step["arrays"]}
    # Only names that a recorded step could have shown: a crash may come before the rest.
    reached = {json.loads(line)["line"] for line in lines}
    asked = set()
    for call in re.findall(rb"BUGSPLAIN_STEP\((\d+)([^;]*?)\)[;,] ", traced):
        if int(call[0]) in reached:
            asked |= {name.decode() for name in re.findall(rb"BUGSPLAIN_VAR\((\w+)\)", call[1] + b")")}
    end = {"end": outcome, "steps": len(lines), "truncated": truncated, "untraced": sorted(asked - shown)}
    return "\n".join([*lines, json.dumps(end)]) + "\n"


def strip(traced):
    return ADDED.sub(b"", traced)


def safety_check(code, traced):
    before, after = code.split(b"\n"), strip(traced).split(b"\n")
    if before == after:
        return
    line = next((i for i, (a, b) in enumerate(zip(before, after), 1) if a != b), min(len(before), len(after)) + 1)
    raise BugsplainError(f"Safety check failed: the traced copy differs from the original at line {line}. "
                         f"Nothing was traced.")


# --- adding the calls ---


def instrument(code, tree):
    writer = Writer(code)
    for _, function in functions(tree):
        if not function.get("constexpr"):
            writer.function(function)
    out, at = [], 0
    for offset, text in sorted(writer.added, key=lambda item: item[0]):  # stable: same place keeps its order
        out += [code[at:offset], text.encode()]
        at = offset
    return b"".join([*out, code[at:]])


def offset_of(location):
    return location.get("expansionLoc", location)["offset"]


def start(node):
    return offset_of(node["range"]["begin"])


def is_empty(node):
    return "kind" not in node


class Writer:
    """Walks the statements of a function. `names` is the list of variables visible at each point."""

    def __init__(self, code):
        self.code = code
        self.added = []

    def add(self, offset, text):
        self.added.append((offset, text))

    def step(self, offset, names, end=";"):
        line = self.code.count(b"\n", 0, offset) + 1
        self.add(offset, f"BUGSPLAIN_STEP({', '.join([str(line), *(f'BUGSPLAIN_VAR({n})' for n in names)])}){end} ")

    def function(self, node):
        names = []
        *_, body = (child for child in node["inner"] if child["kind"] == "CompoundStmt")
        for param in node["inner"]:
            if param["kind"] == "ParmVarDecl":
                self.declare(param, names, start(body) + 1)
        self.block(body, names, closing_step=True)

    def declare(self, var, names, after):
        name = var.get("name")
        if var["kind"] not in ("VarDecl", "ParmVarDecl") or not name or var.get("isImplicit"):
            return
        if name in names:
            names.remove(name)  # hides the outer one
        names.append(name)
        # A node can live in a local variable, so its memory has to be known while the variable exists.
        type_ = var["type"].get("desugaredQualType", var["type"]["qualType"])
        if after and not type_.endswith(("*", "&", "*const")) and var.get("storageClass") != "static":
            if re.search(r"bugsplain_user|ListNode", type_) or self.is_user_type(type_):
                self.add(after, f" BUGSPLAIN_LOCAL({name});")

    def is_user_type(self, type_):
        name = re.sub(r"^const |\[\d+\]| $", "", type_).split("::")[-1]
        return name.isidentifier() and re.search(rb"\b(struct|class)\s+" + name.encode() + rb"\b", self.code)

    def block(self, node, names, closing_step=False):
        names = list(names)
        children = node.get("inner", [])
        for child in children:
            self.statement(child, names)
        if closing_step and not (children and children[-1]["kind"] == "ReturnStmt"):
            self.step(offset_of(node["range"]["end"]), names)

    def body(self, node, names):
        if node["kind"] == "CompoundStmt":
            self.block(node, names)
        elif node["kind"] != "NullStmt":
            self.add(start(node), "BUGSPLAIN_BEGIN ")
            self.statement(node, list(names))
            self.add(self.end(node), " BUGSPLAIN_END")

    def declarations(self, node, names, after=None):
        for var in node.get("inner", []):
            self.declare(var, names, after)

    def statement(self, node, names):
        kind, children = node["kind"], node.get("inner", [])
        if kind == "CompoundStmt":
            self.block(node, names)
        elif kind == "DeclStmt":
            if any(child["kind"] == "VarDecl" for child in children):
                self.step(start(node), names)
                self.declarations(node, names, self.end(node))
        elif kind in ("CaseStmt", "DefaultStmt", "LabelStmt"):
            self.statement(children[-1], names)
        elif kind == "IfStmt":
            self.step(start(node), names)
            inner = list(names)
            split = -2 if node.get("hasElse") else -1
            for child in children[:split]:
                if child["kind"] == "DeclStmt":
                    self.declarations(child, inner)
            for branch in children[split:]:
                self.body(branch, inner)
        elif kind == "WhileStmt":
            inner = list(names)
            if node.get("hasVar"):
                self.step(start(node), names)
                self.declarations(children[0], inner)
            else:
                self.step(start(children[0]), names, end=",")
            self.body(children[-1], inner)
        elif kind == "ForStmt":
            self.step(start(node), names)
            inner = list(names)
            init, variable, condition, _, body = children
            if not is_empty(init) and init["kind"] == "DeclStmt":
                self.declarations(init, inner)
            if not is_empty(variable):
                self.declarations(variable, inner)
            elif not is_empty(condition):
                self.step(start(condition), inner, end=",")
            self.body(body, inner)
        elif kind == "CXXForRangeStmt":
            self.step(start(node), names)
            inner = list(names)
            self.declarations(children[-2], inner)
            self.body(children[-1], inner)
        elif kind == "DoStmt":
            self.body(children[0], names)
            self.step(start(children[1]), names, end=",")
        elif kind == "SwitchStmt":
            self.step(start(node), names)
            inner = list(names)
            for child in children[:-1]:
                if child["kind"] == "DeclStmt":
                    self.declarations(child, inner)
            self.block(children[-1], inner)
        elif kind == "CXXTryStmt":
            self.block(children[0], names)
            for catch in children[1:]:
                inner = list(names)
                for child in catch["inner"][:-1]:
                    if not is_empty(child):
                        self.declare(child, inner, None)
                self.block(catch["inner"][-1], inner)
        elif kind not in ("NullStmt", "AttributedStmt"):
            self.step(start(node), names)

    def end(self, node):
        """The offset just after a statement, with its semicolon."""
        kind, last = node["kind"], node["range"]["end"]
        if kind in ("CompoundStmt", "NullStmt", "CXXTryStmt", "SwitchStmt"):
            return offset_of(last) + 1
        if kind in ("IfStmt", "WhileStmt", "ForStmt", "CXXForRangeStmt", "CaseStmt", "DefaultStmt", "LabelStmt"):
            return self.end(node["inner"][-1])
        at = offset_of(last)
        if kind != "DeclStmt" and "expansionLoc" not in last:
            at += last["tokLen"]
        for token in TOKEN.finditer(self.code, at):
            if token[0] == b";":
                return token.end()
        raise BugsplainError("Couldn't find the end of a statement while adding trace calls.")
