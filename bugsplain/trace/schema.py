"""The trace format: one JSON object per line.

A step holds the state just BEFORE its line runs, the way a debugger stops on a line:
  {"step": 14, "line": 18, "vars": {"curr": {"ref": "n3"}, "l": 0},
   "heap": {"n3": {"val": 3, "next": "n2"}}, "arrays": {"height": [0, 0, 5]}}

- `line` is a line of the user's original file. `step` counts from 1.
- A pointer is null, {"ref": "n3"}, or {"ref": "invalid"} for memory the tracer doesn't know. `next` is the same
  without the wrapper: null, "n3" or "invalid".
- `heap` has every node seen so far that is still alive, also when nothing points at it any more.

The final line says how the run ended and what is missing from the trace:
  {"end": "wrong", "steps": 212, "truncated": false, "untraced": ["counts"]}
"""
import json

from ..errors import BugsplainError

ENDS = ("wrong", "crash", "timeout", "pass")  # pass: the trace of a fix


def read(path):
    """Returns (steps, end). Raises if any line breaks the format."""
    lines = [json.loads(line) for line in path.read_text().splitlines()]
    if not lines or set(lines[-1]) != {"end", "steps", "truncated", "untraced"} or lines[-1]["end"] not in ENDS:
        raise BugsplainError(f"{path.name} has no final line. Run `bugsplain trace` again.")
    *steps, end = lines
    for number, step in enumerate(steps, 1):
        problem = check(step, number)
        if problem:
            raise BugsplainError(f"{path.name} line {number}: {problem}")
    if end["steps"] != len(steps):
        raise BugsplainError(f"{path.name} final line says {end['steps']} steps, found {len(steps)}")
    return steps, end


def is_plain(value):
    return isinstance(value, (int, float, str))


def check(step, number):
    """What is wrong with this step, or None."""
    if set(step) != {"step", "line", "vars", "heap", "arrays"}:
        return f"wrong keys {sorted(step)}"
    if step["step"] != number:
        return f"step is {step['step']}, expected {number}"
    if not isinstance(step["line"], int) or step["line"] < 1:
        return f"line is {step['line']}"
    known = {None, "invalid", *step["heap"]}
    for name, value in step["vars"].items():
        if isinstance(value, dict):
            if set(value) != {"ref"} or value["ref"] not in known - {None}:
                return f"`{name}` points at {value.get('ref')}, which is not in the heap"
        elif value is not None and not is_plain(value):
            return f"`{name}` has an unexpected value"
    for name, node in step["heap"].items():
        if set(node) != {"val", "next"} or not is_plain(node["val"]):
            return f"node {name} needs a plain `val` and a `next`"
        if node["next"] not in known:
            return f"node {name} points at {node['next']}, which is not in the heap"
    for name, values in step["arrays"].items():
        if not isinstance(values, list) or not all(map(is_plain, values)):
            return f"`{name}` is not a list of plain values"
