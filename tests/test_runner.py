import json
from pathlib import Path

import pytest

from bugsplain.errors import BugsplainError
from bugsplain.runner import run

FIXTURES = Path(__file__).parent / "fixtures"


def run_fixture(name, test, expect, tmp_path, **kw):
    return run(FIXTURES / f"{name}.cpp", test, expect, tmp_path / "out", **kw)


def run_code(code, test, expect, tmp_path, **kw):
    source = tmp_path / "solution.cpp"
    source.write_text(code)
    return run(source, test, expect, tmp_path / "out", **kw)


def test_reorder_list_ends_in_a_cycle(tmp_path):
    result = run_fixture("reorder_list", "[1,2,3,4,5]", "[1,5,2,4,3]", tmp_path)
    assert result["outcome"] == "wrong"
    assert result["actual"] == {"cycle": [1, 5, 4, 3, 2], "back_to": 0}
    assert json.loads((tmp_path / "out" / "run.json").read_text()) == result


def test_trap_water_returns_zero(tmp_path):
    result = run_fixture("trap_water", "[0,0,5,0,3]", "3", tmp_path)
    assert (result["outcome"], result["actual"]) == ("wrong", 0)


def test_correct_code_passes(tmp_path):
    result = run_fixture("correct", "[1,2,3,4,5]", "[1,5,2,4,3]", tmp_path)
    assert result["outcome"] == "pass"


def test_compile_error_names_the_users_line(tmp_path):
    result = run_fixture("does_not_compile", "[1]", "1", tmp_path)
    assert (result["outcome"], result["line"]) == ("compile_error", 4)
    assert "expected ';'" in result["message"]


def test_endless_loop_times_out(tmp_path):
    result = run_fixture("never_ends", "[1,2,3], 3", "2", tmp_path, timeout=1)
    assert result["outcome"] == "timeout"


def test_uninitialized_pointer_crashes_every_time(tmp_path):
    result = run_fixture("uninitialized", "[1,2]", "[2,1]", tmp_path)
    assert result["outcome"] == "crash"
    assert result["signal"].startswith("SIG")


def test_use_after_free_crashes_every_time(tmp_path):
    result = run_fixture("use_after_free", "[1,2,3]", "3", tmp_path, function="countAndClear")
    assert result["outcome"] == "crash"


def test_leetcode_class_with_own_includes_and_node(tmp_path):
    code = """#include <bits/stdc++.h>
#include <vector>
using namespace std;
struct ListNode { string val; ListNode* next; };
class Solution {
public:
    ListNode* removeFirst(ListNode* head, const vector<int>& unused) { return head->next; }
};
int main() { return 7; }
"""
    result = run_code(code, '["a","b"], []', '["b"]', tmp_path)
    assert result["outcome"] == "pass"


def test_float_rounding_is_not_a_bug(tmp_path):
    result = run_code("double f(double a) { return a + 0.2; }", "0.1", "0.3", tmp_path)
    assert result["outcome"] == "pass"


def test_ambiguous_function_must_be_named(tmp_path):
    code = "int one(int x) { return 1; }\nint two(int x) { return 2; }"
    with pytest.raises(BugsplainError, match="--function.*one.*two"):
        run_code(code, "0", "2", tmp_path)
    assert run_code(code, "0", "2", tmp_path, function="two")["outcome"] == "pass"


@pytest.mark.parametrize("test, expect, message", [
    ("[1,2", "1", "--test"),
    ("[1]", "oops", "--expect"),
    ("[1], 2", "1", "takes 1 argument"),
])
def test_bad_input_is_explained(test, expect, message, tmp_path):
    with pytest.raises(BugsplainError, match=message):
        run_fixture("trap_water", test, expect, tmp_path)


def test_unsupported_argument_is_not_blamed_on_the_user(tmp_path):
    code = "struct Tree { int v; };\nint f(Tree* t) { return 1; }"
    with pytest.raises(BugsplainError, match="harness"):
        run_code(code, "[1]", "1", tmp_path)
