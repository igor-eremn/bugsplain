import json

import pytest

from bugsplain.errors import BugsplainError
from bugsplain.trace import schema

STEP = {"step": 1, "line": 3, "vars": {"a": {"ref": "n1"}, "i": 0}, "heap": {"n1": {"val": 1, "next": None}},
        "arrays": {"h": [1, 2]}}
END = {"end": "wrong", "steps": 1, "truncated": False, "untraced": []}


def write(tmp_path, *lines):
    path = tmp_path / "trace.jsonl"
    path.write_text("".join(json.dumps(line) + "\n" for line in lines))
    return path


def test_reads_a_valid_trace(tmp_path):
    assert schema.read(write(tmp_path, STEP, END)) == ([STEP], END)


@pytest.mark.parametrize("change, message", [
    ({"step": 2}, "step"),
    ({"line": 0}, "line"),
    ({"vars": {"a": {"ref": "n9"}}}, "n9"),
    ({"vars": {"a": [1]}}, "`a`"),
    ({"heap": {"n1": {"val": 1, "next": "n7"}}}, "n7"),
    ({"arrays": {"h": 5}}, "`h`"),
    ({"extra": 1}, "keys"),
])
def test_rejects_a_broken_step(change, message, tmp_path):
    with pytest.raises(BugsplainError, match=f"line 1.*{message}"):
        schema.read(write(tmp_path, {**STEP, **change}, END))


def test_rejects_a_trace_without_its_end(tmp_path):
    with pytest.raises(BugsplainError, match="final line"):
        schema.read(write(tmp_path, STEP))
