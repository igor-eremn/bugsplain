import json
from pathlib import Path

import pytest

from bugsplain.cli import main
from bugsplain.render import load_runs, load_theme, scenes
from bugsplain.scene import layout
from bugsplain.trace.cpp.instrument import trace

FIXTURES = Path(__file__).parent / "fixtures"
TEST = ["--test", "[1,2,3,4,5]", "--expect", "[1,5,2,4,3]"]

def test_stills_for_the_bug_and_its_fix(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    folder = tmp_path / ".bugsplain" / "reorder_list"
    assert main(["trace", str(FIXTURES / "reorder_list.cpp"), *TEST]) == 0
    assert main(["trace", str(FIXTURES / "reorder_list_fixed.cpp"), "--fixes", "reorder_list"]) == 0
    (folder / "story.yaml").write_text((FIXTURES / "reorder_list.yaml").read_text())
    assert main(["stills", "reorder_list"]) == 0
    assert sorted(f.name for f in (folder / "stills").glob("*.png")) == [
        *(f"{i:02}.png" for i in range(1, 18)), "sheet-1.png", "sheet-2.png", "sheet-3.png"]
    out = capsys.readouterr().out
    assert "sheet-3.png" in out and "WARNING" not in out

    runs = load_runs(folder)
    # The fix is another run. Its links never moved from where the bug left them, so they are other elements.
    def keys(name):
        show = {"at": 0, "step": 1, "run": name, "highlight": [], "mark_wrong": []}
        return set(scenes({"title": "x", "beats": [{"say": "x", "show": [show]}]}, runs, load_theme("midnight"))[0])
    shared = keys("broken") & keys("fixed")
    assert "node n1" in shared and not any("arrow" in key or "pointer" in key for key in shared)

    # Lines that the fix adds are green, and only in the fixed code.
    fixed = scenes({"title": "", "beats": [{"say": "x", "show": [
        {"at": 0, "step": 1, "run": "fixed", "highlight": [], "mark_wrong": []}]}]}, runs, load_theme("midnight"))[0]
    green = {e["t"].strip() for e in fixed.values() if e["k"] == "text" and e["c"] == load_theme("midnight")["good"]}
    assert "slow = slow->next;" in green and "prev = curr;" not in green


@pytest.mark.parametrize("file, test, expect, name", [
    ("reorder_list", TEST[1], TEST[3], "broken"),
    ("reorder_list", TEST[1], TEST[3], "fixed"),
    ("undo_history", '["bold","type","open"], "paste", 4', '["paste","bold","type","open"]', "broken"),
    ("merge_sorted", "[1,3,5,7], [2,4]", "[1,2,3,4,5,7]", "broken"),
])
def test_no_text_overlaps_at_any_step(file, test, expect, name, tmp_path):
    folder = tmp_path / "out"
    trace(FIXTURES / f"{file}.cpp", test, expect, folder)
    if name == "fixed":
        trace(FIXTURES / f"{file}_fixed.cpp", test, expect, folder / "fixed", fix=True)
    runs = load_runs(folder)
    steps = runs[name]["steps"]
    every = {"title": "All", "beats": [{"say": "Every step.", "show": [
        {"at": 0, "step": s["step"], "run": name, "highlight": [], "mark_wrong": []} for s in steps]}]}
    drawn = scenes(every, runs, load_theme("midnight"))
    assert len(drawn) == len(steps) > 10
    for step, scene in zip(steps, drawn):
        assert layout.overlaps(scene) == [], f"step {step['step']}"


def test_a_fix_that_fails_the_test_is_refused(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    source = str(FIXTURES / "reorder_list.cpp")
    main(["trace", source, *TEST])
    assert main(["trace", source, "--fixes", "reorder_list"]) == 2
    assert "doesn't pass" in capsys.readouterr().err
    assert not (tmp_path / ".bugsplain" / "reorder_list" / "fixed" / "trace.jsonl").exists()


def test_tracing_the_bug_again_drops_the_old_fix(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    old = tmp_path / ".bugsplain" / "trap_water" / "fixed"
    old.mkdir(parents=True)
    main(["trace", str(FIXTURES / "trap_water.cpp"), "--test", "[0,0,5,0,3]", "--expect", "3"])
    assert not old.exists()


def test_arrays_are_refused_until_they_can_be_drawn(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    main(["trace", str(FIXTURES / "trap_water.cpp"), "--test", "[0,0,5,0,3]", "--expect", "3"])
    (tmp_path / ".bugsplain" / "trap_water" / "story.yaml").write_text(
        'title: Water\nbeats: [{ say: "Look.", show: [{ at: 0, step: 3 }] }]')
    assert main(["stills", "trap_water"]) == 2
    assert "array" in capsys.readouterr().err


def test_stills_without_a_trace(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(["stills", "nothing"]) == 2
    assert "bugsplain trace" in capsys.readouterr().err


def test_theme_reports_unknown_and_missing_keys(tmp_path, monkeypatch):
    from bugsplain import render
    from bugsplain.errors import BugsplainError
    monkeypatch.setattr(render, "THEMES", tmp_path)
    (tmp_path / "odd.yaml").write_text('backgroud: "#000000"')
    with pytest.raises(BugsplainError, match="backgroud.*background"):
        render.load_theme("odd")
    with pytest.raises(BugsplainError, match="no theme"):
        render.load_theme("nope")
