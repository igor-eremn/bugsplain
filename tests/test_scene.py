import math

import pytest

from bugsplain.errors import BugsplainError
from bugsplain.profiles import load as load_theme
from bugsplain.scene import layout, linked_list

THEME = load_theme("midnight")


def chain(links, vars, vals=None):
    heap = {f"n{a}": {"val": a, "next": b if b in (None, "invalid") else f"n{b}"} for a, b in links.items()}
    refs = {k: {"ref": v} if isinstance(v, str) else v for k, v in vars.items()}
    return {"step": 1, "line": 1, "vars": refs, "heap": heap, "arrays": {}}


START = chain({1: 2, 2: 3, 3: 4, 4: 5, 5: None}, {"head": "n1"})
CYCLE = chain({1: 5, 5: 4, 4: 3, 3: 2, 2: 1, 6: 1}, {"head": "n1", "prev": "n5", "dummy": "n6", "tail": "n5",
                                                     "up": None, "down": "n4", "count": 3})


def draw(step, start=START, **kw):
    return linked_list.diagram(step, linked_list.place(start, [step]), start, THEME, **kw)


def test_every_link_in_the_trace_is_one_arrow_and_nothing_else_is():
    scene = draw(CYCLE)
    arrows = {key: e for key, e in scene.items() if e["k"] == "arrow"}
    assert set(arrows) == {f"arrow n{i}" for i in range(1, 7)}
    for key, e in arrows.items():
        source, target = key.split()[1], CYCLE["heap"][key.split()[1]]["next"]
        end = (e["x"] + e["d"] * math.cos(e["th"]), e["y"] + e["d"] * math.sin(e["th"]))
        node = scene[f"node {target}"]
        assert (e["x"], e["y"]) == (scene[f"node {source}"]["x"], scene[f"node {source}"]["y"])
        assert math.dist(end, (node["x"], node["y"])) < 1


def test_nodes_keep_their_place_when_links_change():
    places = linked_list.place(START, [START, CYCLE])
    a = linked_list.diagram(START, places, START, THEME)
    b = linked_list.diagram(CYCLE, places, START, THEME)
    for i in range(1, 6):
        assert (a[f"node n{i}"]["x"], a[f"node n{i}"]["y"]) == (b[f"node n{i}"]["x"], b[f"node n{i}"]["y"])


def test_separate_lists_get_a_row_each_in_list_order():
    two = chain({1: 3, 3: 5, 5: None, 2: 4, 4: None}, {"a": "n1", "b": "n2"})  # ids in the order the tracer met them
    later = chain({1: 3, 3: 5, 5: None, 2: 4, 4: None, 6: 1}, {"a": "n1", "b": "n2", "dummy": "n6"})
    places = linked_list.place(two, [two, later])
    rows = {}
    for node in sorted(places, key=lambda n: (places[n]["y"], places[n]["x"])):
        rows.setdefault(places[node]["y"], []).append(node)
    assert list(rows.values()) == [["n1", "n3", "n5"], ["n2", "n4"], ["n6"]]
    assert places["n1"]["x"] == places["n2"]["x"] == places["n6"]["x"]
    assert layout.overlaps(linked_list.diagram(later, places, two, THEME)) == []


def test_an_arrow_bends_around_nodes_in_its_way():
    scene = draw(CYCLE)
    for i in range(2, 5):
        node = scene[f"node n{i}"]
        near = min(math.dist(p, (node["x"], node["y"])) for p in layout.curve(scene["arrow n1"]))
        assert near > node["r"] + 10
    assert scene["arrow n5"]["b"] == 0  # neighbours need no bend


def test_changed_links_marked_nodes_and_highlights_have_their_own_color():
    scene = draw(CYCLE, highlight=["head"], wrong=["n1", "down"])
    assert scene["arrow n1"]["c"] == THEME["group_b"]
    assert draw(START)["arrow n1"]["c"] != THEME["group_b"]
    assert scene["pointer head"]["c"] == THEME["current"]
    assert scene["pointer prev"]["c"] == THEME["group_a"]
    assert scene["node n1"]["c"] == scene["pointer down"]["c"] == THEME["bad"]


def test_null_pointers_numbers_and_invalid_pointers_are_written_out():
    scene = draw(chain({1: "invalid"}, {"a": None, "i": 7, "bad": "invalid"}), chain({1: None}, {}))
    texts = {e["t"] for e in scene.values() if "t" in e}
    assert {"a = null", "i = 7", "bad = invalid"} <= texts
    assert "invalid" in texts  # at the end of n1's arrow


def test_a_node_that_points_at_itself_gets_a_loop():
    scene = draw(chain({1: 1}, {"head": "n1"}), chain({1: None}, {}))
    assert scene["arrow n1"]["k"] == "loop"
    assert layout.overlaps(scene) == []


def test_many_labels_and_crossing_arrows_do_not_overlap():
    assert layout.overlaps(draw(CYCLE)) == []
    zigzag = chain({1: 5, 5: 2, 2: 4, 4: 3, 3: None, 6: 1},
                   {n: f"n{i}" for n, i in dict(a=1, b=2, c=3, d=4, e=5, head=3, tail=3, slow=3, dummy=6).items()})
    assert layout.overlaps(draw(zigzag)) == []


def test_the_line_to_a_label_does_not_cross_a_word():
    scene = draw(chain({1: 5, 5: 2, 2: 4, 4: None, 3: None}, {"slow": "n3", "up": "n3"}))
    assert layout.overlaps(scene) == []
    scene["pointer up"] |= {"x": scene["node n3"]["x"], "y": scene["node n3"]["y"] + 184}
    assert ("end n3", "pointer up") in layout.overlaps(scene)


def test_overlaps_finds_real_ones():
    scene = draw(START)
    scene["pointer copy"] = dict(scene["pointer head"], x=scene["pointer head"]["x"] + 10)
    assert layout.overlaps(scene) == [("pointer copy", "pointer head")]


def test_too_many_nodes_asks_for_a_smaller_input():
    long = chain({i: i + 1 for i in range(1, 20)} | {20: None}, {})
    with pytest.raises(BugsplainError, match="smaller"):
        linked_list.place(long, [long])


CODE = ["int f() {", "    " + "a_long_call(one, two); " * 5, "}"] + [f"line {i};" for i in range(4, 60)]


def test_code_panel_shows_only_the_function_and_wraps_long_lines():
    scene, _ = layout.code_panel(CODE, 2, (1, 3), THEME)
    texts = [e["t"] for key, e in scene.items() if key.startswith("code")]
    assert "line 4;" not in texts and len(texts) > 3
    assert "".join("".join(texts).split()) == "".join("".join(CODE[:3]).split())  # nothing is lost
    for e in scene.values():
        if e["k"] == "text":
            assert e["size"] >= 23 and layout.box(e)[2] <= layout.PANEL[0] + layout.PANEL[2]


def test_a_line_that_just_fits_is_not_wrapped():
    line = "Edit* record(Edit* history, string text, int limit) {"
    scene, _ = layout.code_panel([line], 1, (1, 1), THEME)
    assert [e["t"] for e in scene.values() if e["k"] == "text"] == [line]


def test_long_function_shows_the_part_around_the_current_line():
    scene, top = layout.code_panel(CODE, 40, (4, 59), THEME)
    texts = [e["t"] for key, e in scene.items() if key.startswith("code")]
    assert "line 40;" in texts and "line 4;" not in texts
    assert max(layout.box(e)[3] for e in scene.values()) <= layout.BOTTOM
    again, same_top = layout.code_panel(CODE, 41, (4, 59), THEME, top)
    assert same_top == top  # the code only scrolls when it has to


def test_caption_is_at_most_two_lines():
    lines = [e for e in layout.caption("word " * 30, THEME).values()]
    assert len(lines) == 2
    with pytest.raises(BugsplainError, match="too long"):
        layout.caption("word " * 90, THEME)
