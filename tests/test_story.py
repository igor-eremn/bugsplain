import pytest

from bugsplain import story
from bugsplain.errors import BugsplainError


def step(number, line=1, **vars):
    return {"step": number, "line": line, "vars": vars, "heap": {"n1": {"val": 1, "next": None}}, "arrays": {}}


RUNS = {"broken": [step(1, head={"ref": "n1"}), step(2, head={"ref": "n1"}, curr=None)]}
GOOD = """
title: Reorder a list
profile: self
beats:
  - say: "It starts well."
    show:
      - { at: 0.0, step: 1 }
      - { at: 0.5, step: 2, highlight: [curr], mark_wrong: [n1] }
"""


def load(text, tmp_path, runs=RUNS):
    path = tmp_path / "story.yaml"
    path.write_text(text)
    return story.load(path, runs)


def test_loads_a_story_and_fills_in_defaults(tmp_path):
    loaded = load(GOOD, tmp_path)
    assert loaded["title"] == "Reorder a list"
    assert loaded["beats"][0]["show"][0] == {"at": 0.0, "step": 1, "run": "broken", "highlight": [], "mark_wrong": []}


@pytest.mark.parametrize("old, new, message", [
    ("step: 2", "step: 9", "beat 1.*step 9.*1 to 2"),
    ("[curr]", "[cur]", "beat 1.*`cur`.*`curr`"),
    ("[n1]", "[n7]", "beat 1.*`n7`"),
    ("step: 2", "step: 2, run: fixed", "beat 1.*fixed"),
    ("highlight", "highlite", "beat 1.*highlite.*highlight"),
    ("step: 2", "step: 2, value: 5", "beat 1.*value"),
    ("at: 0.0", "at: 0.2", "beat 1.*start at 0"),
    ("at: 0.5", "at: 0.0", "beat 1.*go up"),
    ("at: 0.5", "at: 1.5", "beat 1.*below 1"),
    ("title:", "titel:", "titel.*title"),
    ('"It starts well."', '""', "beat 1.*say"),
    ("beats:", "beats: [", "YAML"),
])
def test_rejects_a_story_the_trace_does_not_support(old, new, message, tmp_path):
    with pytest.raises(BugsplainError, match=message):
        load(GOOD.replace(old, new, 1), tmp_path)


def test_a_beat_can_start_a_section(tmp_path):
    text = GOOD.replace('  - say: "It starts well."', '  - say: "It starts well."\n    section: The fix')
    assert load(text, tmp_path)["beats"][0]["section"] == "The fix"
    with pytest.raises(BugsplainError, match="beat 1.*section"):
        load(text.replace("section: The fix", "section: 5"), tmp_path)


def test_missing_story_is_explained(tmp_path):
    with pytest.raises(BugsplainError, match="story.yaml"):
        story.load(tmp_path / "story.yaml", RUNS)
