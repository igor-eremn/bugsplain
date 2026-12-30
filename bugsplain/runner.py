"""Compiles the user's C++ with a small harness, runs it once and reports what happened."""
import json
import math
import os
import re
import shutil
import signal
import subprocess
from functools import lru_cache
from pathlib import Path

from .errors import BugsplainError

CPP = Path(__file__).parent / "trace" / "cpp"
TIMEOUT = 5
# Pattern init makes uninitialized locals the same on every run, so the bug can't hide in the traced copy.
CLANG = ["clang++", "-std=c++17", "-O0", "-w", "-fno-color-diagnostics", "-ftrivial-auto-var-init=pattern", f"-I{CPP}"]
LIST_NODE = """struct ListNode {
    int val; ListNode* next;
    ListNode() : val(0), next(nullptr) {}
    ListNode(int x) : val(x), next(nullptr) {}
    ListNode(int x, ListNode* n) : val(x), next(n) {}
};"""


def run(source, test, expect, out, function=None, timeout=TIMEOUT):
    """Run the failing test on an unchanged copy of `source`. Writes run.json into `out` and returns it."""
    source, out = Path(source).resolve(), Path(out)
    if not source.is_file():
        raise BugsplainError(f"No such file: {source}")
    args = parse_json(f"[{test}]", "--test", '"[1,2,3], 5" for a list and a number')
    expected = parse_json(expect, "--expect", '"[1,5,2,4,3]"')
    code = source.read_bytes()
    if b"BUGSPLAIN_" in code:
        raise BugsplainError(f"{source.name} already contains BUGSPLAIN_ trace calls. Give the original file.")
    out.mkdir(parents=True, exist_ok=True)
    (out / ".gitignore").write_text("*\n")
    (out / "trace.jsonl").unlink(missing_ok=True)  # never leave a trace that belongs to an older run

    result = {"file": str(source), "test": args, "expected": expected}
    tree, error = syntax_tree(source, code, out / "original")
    if error:
        result |= {"outcome": "compile_error", **error}
    else:
        chosen = choose_function(tree, function)
        result["function"] = chosen["name"]
        result["functions"] = [{"name": node["name"], "lines": [line_of(code, node["range"][end]) for end in ("begin", "end")]}
                               for _, node in functions(tree)]
        result |= execute(source, code, chosen, args, expected, out / "original", timeout)
    (out / "run.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


def parse_json(text, option, example):
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        raise BugsplainError(f"Can't read {option}. Write it like {example}.") from None


# --- building ---


def harness(source, code, folder, call=""):
    """Put `code` in `folder` untouched, next to a harness that includes it. Returns the harness path."""
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    (folder / source.name).write_bytes(code)
    # The user's headers go first, outside the namespace, so their own #include lines have nothing left to add.
    includes = "\n".join(re.findall(r"^[ \t]*#[ \t]*include[ \t]*[<\"].*$", code.decode(errors="replace"), re.M))
    main = folder / "harness.cpp"
    main.write_text(f"""#include <bits/stdc++.h>
#include "trace.hpp"
using namespace std;
{includes}
{LIST_NODE}
#define main bugsplain_user_main
namespace bugsplain_user {{
#include "{source.name}"
}}
#undef main
{call}
""")
    return main


def clang(source, folder, *options):
    try:
        return subprocess.run([*CLANG, f"-I{source.parent}", *options, "harness.cpp"], cwd=folder,
                              capture_output=True, text=True, errors="replace")
    except FileNotFoundError:
        raise BugsplainError("clang++ is missing. Run `bugsplain doctor` to see how to install it.") from None


@lru_cache(1)  # trace() needs the tree that run() has just made
def syntax_tree(source, code, folder):
    """The clang syntax tree of the user's file, or the first compiler error in it."""
    harness(source, code, folder)
    done = clang(source, folder, "-fsyntax-only", "-Xclang", "-ast-dump=json",
                 "-Xclang", "-ast-dump-filter=bugsplain_user")
    if done.returncode:
        first = re.search(r"^(.*?):(\d+):(\d+): (?:fatal )?error: (.*)$", done.stderr, re.M)
        if first and Path(first[1]).name == source.name:
            return None, {"line": int(first[2]), "column": int(first[3]), "message": first[4]}
        raise BugsplainError(f"Couldn't build the test harness around {source.name}:\n{done.stderr[:2000]}")
    return json.JSONDecoder().raw_decode(done.stdout.lstrip())[0], None


def functions(tree):
    """Every function with a body in the user's file, with the class it belongs to."""
    for node in tree.get("inner", []):
        if node["kind"] == "CXXRecordDecl":
            for name, function in functions(node):
                yield name or node.get("name"), function
        elif node["kind"] == "FunctionTemplateDecl":
            yield from list(functions(node))[:1]  # the rest are copies made for each type
        elif node["kind"] in ("FunctionDecl", "CXXMethodDecl") and not node.get("isImplicit"):
            if any(child["kind"] == "CompoundStmt" for child in node.get("inner", [])):
                yield None, node


def offset_of(location):
    return location.get("expansionLoc", location)["offset"]


def line_of(code, location):
    return code.count(b"\n", 0, offset_of(location)) + 1


def choose_function(tree, wanted):
    found = {}
    for owner, node in functions(tree):
        if node["name"] != "bugsplain_user_main":
            found[node["name"]] = {
                "name": node["name"], "owner": owner,
                "params": [p["type"]["qualType"] for p in node["inner"] if p["kind"] == "ParmVarDecl"],
                "returns": node["type"]["qualType"].split("(")[0].strip(),
            }
    names = ", ".join(found) or "none"
    if wanted and wanted not in found:
        raise BugsplainError(f"There is no function `{wanted}`. Found: {names}")
    if not wanted and len(found) != 1:
        raise BugsplainError(f"Say which function to test with --function. Found: {names}")
    return found[wanted or names]


def literal(value, type_):
    if value is None:
        return "nullptr"
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, list):
        return "{" + ", ".join(literal(v, type_) for v in value) + "}"
    if isinstance(value, str):
        text = json.dumps(value, ensure_ascii=False)
        if re.search(r"\bchar\b", type_) and len(value) == 1:
            return "'" + ("\\'" if value == "'" else '"' if value == '"' else text[1:-1]) + "'"
        return text
    return repr(value)


def call_code(function, args):
    """C++ that builds the arguments, calls the function and saves what came out."""
    params, name = function["params"], function["name"]
    if len(args) != len(params):
        raise BugsplainError(f"{name} takes {len(params)} argument{'s' * (len(params) != 1)}, --test has {len(args)}.")
    lines = []
    for i, (type_, value) in enumerate(zip(params, args)):
        if type_.endswith("*") and isinstance(value, list):
            node = type_[:-1].removeprefix("const ").strip()
            lines.append(f"{node}* a{i} = bugsplain::make_list<{node}>({literal(value, type_)});")
        else:
            lines.append(f"std::decay_t<{type_}> a{i} = {literal(value, type_)};")
    call = (f"{function['owner']}()." if function["owner"] else "") + f"{name}({', '.join(f'a{i}' for i in range(len(args)))})"
    if function["returns"] == "void":
        changed = next((i for i, p in enumerate(params) if p.endswith(("*", "&")) and not p.startswith("const ")), None)
        if changed is None:
            raise BugsplainError(f"{name} returns nothing and can't change its arguments, so there is no result to check.")
        lines += [f"{call};", f"bugsplain::save_result(path, a{changed});"]
    else:
        lines += [f"auto result = {call};", "bugsplain::save_result(path, result);"]
    body = "\n    ".join(lines)
    return f"""namespace bugsplain_user {{
void bugsplain_call(const char* path) {{
    {body}
}}
}}
int main(int, char** argv) {{
    if (argv[2]) bugsplain::state().trace = std::fopen(argv[2], "w");
    bugsplain_user::bugsplain_call(argv[1]);
}}"""


# --- running ---


def execute(source, code, function, args, expected, folder, timeout, trace=None):
    """Build `code`, run it and compare its result with `expected`."""
    harness(source, code, folder, call_code(function, args))
    built = clang(source, folder, "-o", "program")
    if built.returncode:
        raise BugsplainError(f"Couldn't build the test harness around {source.name}:\n{built.stderr[:2000]}")
    saved = folder / "result.json"
    command = [str((folder / "program").resolve()), str(saved.resolve())] + ([str(Path(trace).resolve())] if trace else [])
    process = subprocess.Popen(command, cwd=folder, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.PIPE, start_new_session=True)
    try:
        _, stderr = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        process.communicate()
        return {"outcome": "timeout", "seconds": timeout}
    if process.returncode < 0:
        return {"outcome": "crash", "signal": signal.Signals(-process.returncode).name,
                "message": stderr.decode(errors="replace").strip()[-500:]}
    if not saved.exists():
        return {"outcome": "crash", "signal": f"exit code {process.returncode}",
                "message": "The program ended before the function returned."}
    actual = json.loads(saved.read_text(errors="replace"))
    return {"outcome": "pass" if same(actual, expected) else "wrong", "actual": actual}


def same(a, b):
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(map(same, a, b))
    if isinstance(a, float) or isinstance(b, float):
        return all(isinstance(x, (int, float)) for x in (a, b)) and math.isclose(a, b, rel_tol=1e-6, abs_tol=1e-6)
    return a == b
