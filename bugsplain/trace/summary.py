"""A trace as short text for Claude to read: one line per step, with only what changed."""
import json

HEAD = "step, line about to run, what changed (n1(5)>n2: node n1 holds 5 and links to n2, -x: x is gone)"
EDGE = 30  # steps shown at each end of a long trace
WIDTH = 300


def summary(steps, first=None, last=None):
    """All steps, or the start and end of a long trace, or the steps from `first` to `last`."""
    if first is None and len(steps) > 2 * EDGE + 1:
        hidden = f"... steps {EDGE + 1} to {len(steps) - EDGE} hidden, see them with: bugsplain steps NAME FROM-TO"
        return "\n".join([HEAD, *lines(steps[:EDGE]), hidden, *lines(steps[-EDGE:])])
    return "\n".join([HEAD, *lines(steps[(first or 1) - 1:last])])


def lines(steps):
    before = {"vars": {}, "heap": {}, "arrays": {}}
    for step in steps:
        line = " ".join([str(step["step"]), f"L{step['line']}", *changes(before, step)])
        yield line if len(line) <= WIDTH else line[:WIDTH] + "…"
        before = step


def changes(before, step):
    for name, value in step["vars"].items():
        if name not in before["vars"] or before["vars"][name] != value:
            yield f"{name}={value['ref'] if isinstance(value, dict) else json.dumps(value, ensure_ascii=False)}"
    yield from (f"-{name}" for name in before["vars"] if name not in step["vars"])
    for name, node in step["heap"].items():
        old = before["heap"].get(name)
        if old != node:
            value = "" if old and old["val"] == node["val"] else f"({json.dumps(node['val'], ensure_ascii=False)})"
            yield f"{name}{value}>{node['next'] or 'null'}"
    yield from (f"-{name}" for name in before["heap"] if name not in step["heap"])
    for name, values in step["arrays"].items():
        old = before["arrays"].get(name)
        if old is None or len(old) != len(values):
            yield f"{name}={json.dumps(values, separators=(',', ':'), ensure_ascii=False)}"
        else:
            yield from (f"{name}[{i}]={json.dumps(b, ensure_ascii=False)}" for i, (a, b) in enumerate(zip(old, values)) if a != b)
    yield from (f"-{name}" for name in before["arrays"] if name not in step["arrays"])
