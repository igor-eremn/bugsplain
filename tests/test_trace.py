from pathlib import Path

import pytest

from bugsplain.errors import BugsplainError
from bugsplain.trace import schema
from bugsplain.trace.cpp import instrument
from bugsplain.trace.cpp.instrument import strip, trace

FIXTURES = Path(__file__).parent / "fixtures"


def trace_fixture(name, test, expect, tmp_path, **kw):
    result = trace(FIXTURES / f"{name}.cpp", test, expect, tmp_path / "out", **kw)
    return result, *schema.read(tmp_path / "out" / "trace.jsonl")


def trace_code(code, test, expect, tmp_path, **kw):
    source = tmp_path / "solution.cpp"
    source.write_text(code)
    result = trace(source, test, expect, tmp_path / "out", **kw)
    return result, *schema.read(tmp_path / "out" / "trace.jsonl")


def follow(step, node):
    """Values from `node` on, stopping at the first repeat, and the node that came back."""
    seen = []
    while node and node not in seen:
        seen.append(node)
        node = step["heap"][node]["next"]
    return [step["heap"][n]["val"] for n in seen], node


def test_reorder_list_trace_records_the_cycle(tmp_path):
    result, steps, end = trace_fixture("reorder_list", "[1,2,3,4,5]", "[1,5,2,4,3]", tmp_path)
    assert follow(steps[0], "n1") == ([1, 2, 3, 4, 5], None)
    assert follow(steps[-1], "n1") == ([1, 5, 4, 3, 2], "n1")
    assert steps[-1]["vars"]["head"] == {"ref": "n1"}
    assert steps[-1]["vars"]["up"] is None
    assert end == {"end": "wrong", "steps": len(steps), "truncated": False, "untraced": []}


def test_a_step_is_the_state_just_before_its_line_runs(tmp_path):
    _, steps, _ = trace_fixture("reorder_list", "[1,2]", "[1,2]", tmp_path)
    flip = next(s for s in steps if s["line"] == 6)
    after = steps[flip["step"]]
    assert flip["heap"]["n1"]["next"] == "n2"
    assert (after["line"], after["heap"]["n1"]["next"]) == (7, None)


def test_trap_water_trace_has_the_array_and_both_pointers(tmp_path):
    _, steps, _ = trace_fixture("trap_water", "[0,0,5,0,3]", "3", tmp_path)
    assert steps[0]["arrays"] == {"h": [0, 0, 5, 0, 3]}
    checks = [(s["vars"]["l"], s["vars"]["r"]) for s in steps if s["line"] == 3]
    assert checks == [(0, 4), (1, 3), (2, 2), (3, 1)]


def test_uninitialized_pointer_is_invalid_and_not_followed(tmp_path):
    result, steps, end = trace_fixture("uninitialized", "[1,2]", "[2,1]", tmp_path)
    before = next(s for s in steps if s["line"] == 3)
    assert before["vars"]["prev"] == {"ref": "invalid"}
    assert steps[-1]["heap"]["n1"]["next"] == "invalid"
    assert (result["outcome"], end["end"], steps[-1]["line"]) == ("crash", "crash", 10)


def test_endless_loop_is_cut_at_the_cap(tmp_path):
    result, steps, end = trace_fixture("never_ends", "[1,2,3], 3", "2", tmp_path, timeout=1)
    assert result["outcome"] == "timeout"
    assert (len(steps), end["truncated"]) == (2000, True)


@pytest.mark.parametrize("name, test, expect", [
    ("correct", "[1,2,3,4,5]", "[1,5,2,4,3]"),
    ("does_not_compile", "[1]", "1"),
])
def test_no_trace_when_there_is_nothing_to_trace(name, test, expect, tmp_path):
    (tmp_path / "out").mkdir()
    stale = tmp_path / "out" / "trace.jsonl"
    stale.write_text("old")
    trace(FIXTURES / f"{name}.cpp", test, expect, tmp_path / "out")
    assert not stale.exists()


def test_deleted_and_new_nodes(tmp_path):
    code = """ListNode* f(ListNode* head) {
    ListNode* rest = head->next;
    delete head;
    ListNode* fresh = new ListNode(9);
    fresh->next = rest;
    return fresh;
}"""
    _, steps, _ = trace_code(code, "[1,2]", "[2]", tmp_path)
    assert steps[2]["vars"]["head"] == {"ref": "invalid"} and "n1" not in steps[2]["heap"]
    # The allocator may reuse the address. It is still a different node.
    assert steps[-1]["vars"]["fresh"] == {"ref": "n3"}


TRICKY = """#define BIGGER(a, b) ((a) > (b) ? (a) : (b))
int helper(int x) { return x + 1; } // unicode before code: é
int tricky(vector<int>& v, int n) {
    int total = 0; char c = '}';
    if (n > 0) total++; else if (n < 0) total--; else total = 5;
    for (int i = 0; i < 3; i++) for (int x : v) if (x > 1) total += x /* ; */ ;
    do total--; while (total > 100);
    for (;;) { if (total++ > 3) break; }
    while (int left = n) { n--; if (left == 2) continue; }
    switch (total) { case 1: total = 2; break; case 2: default: total = BIGGER(total, 7); }
    if (total > 0) total = BIGGER(total, 7);
    try { if (v.empty()) throw 1; } catch (int e) { total = e; }
    auto twice = [](int y) { int z = y; return z * 2; };
    map<int, int> counts; int grid[2] = {1, 2};
    {
        int total = 1;
        total++;
    }
    while (total < 0) ;
    return helper(twice(total)) + grid[0];
}
"""


def test_every_kind_of_statement_survives_tracing(tmp_path):
    result, steps, end = trace_code(TRICKY, "[1,2,3], 3", "-1", tmp_path, function="tricky")
    assert result["outcome"] == "wrong"  # trace() has already checked that the copy gives the same answer
    assert {s["line"] for s in steps} == {2, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 20}
    assert end["untraced"] == ["counts", "twice"]
    assert steps[-1]["vars"] == {"x": result["actual"] - 2}  # inside helper


def test_strip_gives_back_the_original():
    code = b"void f() { if (a) b(); }"
    traced = (b"void f() { BUGSPLAIN_STEP(1, BUGSPLAIN_VAR(a)); if (a) BUGSPLAIN_BEGIN BUGSPLAIN_STEP(1); b(); "
              b"BUGSPLAIN_END }")
    assert strip(traced) == code


@pytest.mark.parametrize("old, new", [
    (b"curr->next = prev;", b"curr->next = head;"),                      # a changed line
    (b"curr = next;", b""),                                               # a removed line
    (b"BUGSPLAIN_STEP(3", b"BUGSPLAIN_STEP(head = nullptr, 3"),           # a trace call that does more than trace
    (b"BUGSPLAIN_VAR(curr)", b"BUGSPLAIN_VAR(curr = curr->next)"),
])
def test_safety_check_catches_a_changed_line(old, new, tmp_path, monkeypatch):
    real = instrument.instrument

    def tampered(*args):
        traced = real(*args)
        assert old in traced
        return traced.replace(old, new, 1)

    monkeypatch.setattr(instrument, "instrument", tampered)
    with pytest.raises(BugsplainError, match="Safety check.*line"):
        trace_fixture("reorder_list", "[1,2,3]", "[1,3,2]", tmp_path)
    assert not (tmp_path / "out" / "trace.jsonl").exists()


def test_a_copy_that_behaves_differently_is_rejected(tmp_path, monkeypatch):
    real = instrument.execute

    def different(*args, **kw):
        result = real(*args, **kw)
        return {**result, "actual": 99}

    monkeypatch.setattr(instrument, "execute", different)
    with pytest.raises(BugsplainError, match="didn't behave the same way"):
        trace_fixture("trap_water", "[0,0,5,0,3]", "3", tmp_path)
    assert not (tmp_path / "out" / "trace.jsonl").exists()


def test_malloc_nodes_are_refused_instead_of_shown_as_invalid(tmp_path):
    code = """int f(int x) {
    ListNode* n = (ListNode*)malloc(sizeof(ListNode));
    n->val = x;
    return n->val;
}"""
    with pytest.raises(BugsplainError, match="malloc"):
        trace_code(code, "1", "2", tmp_path)
