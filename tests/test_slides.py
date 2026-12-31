import pytest

from bugsplain import profiles, render, story, voice
from bugsplain.cli import main
from bugsplain.errors import BugsplainError
from bugsplain.scene import layout, slides
from test_voice import Speaker

THEME = profiles.load("midnight")
STORY = """
title: Last night
beats:
  - say: "Here is what happened last night."
    show: [{ at: 0, title: Last night, sub: Three things to know }]
  - say: "Login works, search is faster, and one test is still red."
    section: What got done
    show: [{ at: 0, points: [Login works, Search is faster, One test is red], source: commit f4ab82d }]
  - say: "Seventeen commits, and all tests pass."
    show: [{ at: 0, numbers: [[17, commits], [123, tests pass]] }]
  - say: "A request goes through the cache first."
    show: [{ at: 0, flow: [Request, Cache, Database] }]
  - say: "This is the line that changed."
    show: [{ at: 0, code: "- added->next = history->next;\\n+ added->next = history;" }]
  - say: "Should we ship it today?"
    section: Your call
    show: [{ at: 0, question: "Ship it today?", options: ["Yes", Wait for the red test] }]
"""


def load(text, tmp_path):
    (tmp_path / "story.yaml").write_text(text)
    return story.load(tmp_path / "story.yaml", {})


def words(scene):
    return " ".join(e["t"] for e in scene.values() if e["k"] == "text")


def test_every_slide_is_readable_and_shows_its_words(tmp_path):
    told = load(STORY, tmp_path)
    scenes = render.scenes(told, {}, THEME)
    assert [layout.overlaps(scene) for scene in scenes] == [[]] * len(scenes)
    everything = " ".join(map(words, scenes))
    for text in ("Three things to know", "One test is red", "commit f4ab82d", "123", "tests pass", "Database",
                 "+ added->next = history;", "Wait for the red test", "Your call"):
        assert text in everything


def test_items_appear_one_after_another_without_moving(tmp_path):
    beat = load(STORY, tmp_path)["beats"][1]
    assert [show["at"] for show in beat["show"]] == pytest.approx([0, 1 / 3, 2 / 3])
    first, second, last = (slides.slide(show, THEME) for show in beat["show"])
    assert "Search is faster" not in words(first) and "Search is faster" in words(second)
    assert all(last[key] == e for key, e in second.items())


def test_items_share_the_time_until_the_next_show(tmp_path):
    text = STORY.replace("[{ at: 0, flow: [Request, Cache, Database] }]",
                         "[{ at: 0, flow: [Request, Cache] }, { at: 0.5, title: Done }]")
    assert [show["at"] for show in load(text, tmp_path)["beats"][3]["show"]] == [0, 0.25, 0.5]


@pytest.mark.parametrize("old, new, message", [
    ("points: [Login works, Search is faster, One test is red]", "points: []", "beat 2.*points"),
    ("points:", "pionts:", "beat 2.*pionts.*points"),
    ("flow: [Request, Cache, Database]", "flow: [Request], title: Both", "beat 4.*one of"),
    ("flow: [Request, Cache, Database]", "source: nothing", "beat 4.*one of"),
    ("numbers: [[17, commits], [123, tests pass]]", "numbers: [17]", "beat 3.*numbers"),
    ('options: ["Yes", Wait for the red test]', "options: Later", "beat 6.*options"),
    ('"Yes"', "Yes", "beat 6.*quotes"),
    ("flow: [Request, Cache, Database]", "step: 3", "beat 4.*no trace"),
])
def test_rejects_a_slide_that_makes_no_sense(old, new, message, tmp_path):
    with pytest.raises(BugsplainError, match=message):
        load(STORY.replace(old, new, 1), tmp_path)


def test_too_much_text_is_refused(tmp_path):
    for old, new in (("Login works,", "word " * 60 + ","), ("[Login works,", "[" + "one more, " * 7),
                     ("[Request,", "[" + "Requestrequestrequestrequest" * 3 + ",")):
        with pytest.raises(BugsplainError, match="beat [24].*too"):
            render.scenes(load(STORY.replace(old, new, 1), tmp_path), {}, THEME)


def test_wide_numbers_get_smaller_together(tmp_path):
    text = STORY.replace("[[17, commits], [123, tests pass]]", '[["$0.11-0.13", per video], ["17", commits], ["5-7k", tokens]]')
    scene = render.scenes(load(text, tmp_path), {}, THEME)[6]
    sizes = {e["size"] for key, e in scene.items() if key.startswith("slide value")}
    assert len(sizes) == 1 and sizes.pop() < 100


def test_a_video_without_any_code_run(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(voice, "speaker", lambda name, speed: Speaker())
    folder = tmp_path / ".bugsplain" / "night"
    folder.mkdir(parents=True)
    (folder / "story.yaml").write_text(STORY)
    assert main(["stills", "night"]) == 0
    assert "WARNING" not in capsys.readouterr().out
    assert len(list((folder / "stills").glob("[0-9]*.png"))) == 6  # finished slides only
    assert main(["render", "night"]) == 0
    assert (folder / "out.mp4").exists()
