import math

import pytest

from bugsplain.scene.engine import between


def text(x, words, color="#000000"):
    return dict(k="text", x=x, y=0, t=words, size=20, c=color, font="sans", weight=400, align=0)


def arrow(angle, length):
    return dict(k="arrow", x=0, y=0, d=length, th=angle, b=0, r=10, g=10, c="#000000")


def by_text(elements):
    return {e["t"]: e for e in elements}


def test_the_same_element_moves_and_changes_color():
    [e] = between({"a": text(0, "hi")}, {"a": text(100, "hi", "#ffffff")}, 0.5)
    assert (e["x"], e["alpha"]) == (50, 1)
    assert e["c"].lower() in ("#7f7f7f", "#808080")


def test_new_elements_fade_in_and_missing_ones_fade_out():
    dot = dict(k="node", x=0, y=0, r=5, t="1", size=10, c="#000000")
    [new] = between({}, {"node n1": dot}, 0.25)
    [old] = between({"node n1": dot}, {}, 0.25)
    assert (new["alpha"], old["alpha"]) == (0.25, 0.5)


def test_changed_text_waits_until_the_old_text_is_gone():
    before, after = {"title": text(0, "old")}, {"title": text(0, "new")}
    early, late = by_text(between(before, after, 0.3)), by_text(between(before, after, 0.8))
    assert "new" not in early and early["old"]["alpha"] > 0
    assert "old" not in late and late["new"]["alpha"] > 0


@pytest.mark.parametrize("start, end", [(0, math.pi), (math.pi, 0), (math.pi, 2 * math.pi)])
def test_a_flipped_arrow_swings_over_the_top_and_keeps_its_length(start, end):
    [e] = between({"a": arrow(start, 100)}, {"a": arrow(end, 100)}, 0.5)
    assert e["d"] == 100
    assert math.sin(e["th"]) == pytest.approx(-1)  # up


def test_an_arrow_that_turns_and_grows_turns_first():
    [growing] = between({"a": arrow(math.pi, 80)}, {"a": arrow(0, 720)}, 0.5)
    [shrinking] = between({"a": arrow(0, 720)}, {"a": arrow(math.pi, 80)}, 0.5)
    assert growing["d"] < 260 and shrinking["d"] < 260  # upright, a longer one would leave the frame


def test_the_end_is_exactly_the_new_state():
    after = {"a": text(100, "hi", "#ffffff"), "b": arrow(math.pi, 50)}
    done = between({"a": text(0, "hi"), "b": arrow(0, 90), "c": text(0, "bye")}, after, 1)
    assert done == [{**e, "alpha": 1} for e in after.values()]
