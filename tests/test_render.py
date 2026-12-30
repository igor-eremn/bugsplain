import json
import shutil
import subprocess

import pytest

from bugsplain import render, voice
from bugsplain.cli import main
from test_voice import Speaker

STORY = """
title: Reorder a list
beats:
  - say: "One two three."
    show: [{ at: 0, step: 3 }, { at: 0.5, step: 6 }]
  - say: "Four five."
    section: What goes wrong
    show: [{ at: 0, step: 38, mark_wrong: [n1] }]
"""


@pytest.fixture
def folder(traced, monkeypatch):
    monkeypatch.setattr(voice, "speaker", lambda name, speed: Speaker())
    folder = traced("reorder_list")
    (folder / "story.yaml").write_text(STORY)
    return folder


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path)], capture_output=True, check=True)
    return {s["codec_type"]: s for s in json.loads(out.stdout)["streams"]}


def test_stills_come_before_the_render_unless_yes(folder, capsys):
    assert main(["render", "reorder_list"]) == 0
    assert "sheet-1.png" in capsys.readouterr().out
    assert not (folder / "out.mp4").exists()
    (folder / "story.yaml").write_text(STORY.replace("step: 6", "step: 7"))
    main(["render", "reorder_list"])
    assert not (folder / "out.mp4").exists()  # these stills are new again
    main(["render", "reorder_list"])
    assert (folder / "out.mp4").exists()


def test_video_then_a_change_to_one_beat(folder, capsys):
    assert main(["render", "reorder_list", "--yes"]) == 0
    streams = probe(folder / "out.mp4")
    picture, sound = streams["video"], streams["audio"]
    assert (picture["width"], picture["height"], picture["r_frame_rate"]) == (1920, 1080, "30/1")
    assert (picture["codec_name"], picture["pix_fmt"], sound["codec_name"]) == ("h264", "yuv420p", "aac")
    end = json.loads((folder / "timing.json").read_text())["end"]
    assert abs(float(picture["duration"]) - float(sound["duration"])) < 0.03
    assert abs(float(picture["duration"]) - end) < 0.05

    subtitles = (folder / "out.srt").read_text()
    assert subtitles.startswith("1\n00:00:00,600 --> 00:00:01,") and "\nFour five.\n" in subtitles
    assert [f.name for f in folder.glob("*tmp*")] == []

    parts = {f.name: f.stat().st_mtime_ns for f in (folder / "parts").glob("*.mp4")}
    assert len(parts) == 2
    (folder / "story.yaml").write_text(STORY.replace("One two three.", "One two three four."))
    main(["render", "reorder_list", "--yes"])
    after = {f.name: f.stat().st_mtime_ns for f in (folder / "parts").glob("*.mp4")}
    assert len(after) == 2 and len(parts.items() & after.items()) == 1  # the second beat moved but wasn't drawn again


def test_no_voice_makes_a_silent_video(folder, monkeypatch, capsys):
    def no_speaker(*args):
        raise AssertionError("the voice was loaded")

    monkeypatch.setattr(voice, "speaker", no_speaker)
    assert main(["render", "reorder_list", "--yes", "--no-voice"]) == 0
    assert "no sound" in capsys.readouterr().out
    streams = probe(folder / "out.mp4")
    assert list(streams) == ["video"]
    end = json.loads((folder / "timing.json").read_text())["end"]
    assert abs(float(streams["video"]["duration"]) - end) < 0.05
    assert "\nFour five.\n" in (folder / "out.srt").read_text()


def test_the_video_goes_to_a_chosen_folder_and_it_is_remembered(folder, tmp_path, capsys):
    render_it = ["render", "reorder_list", "--yes", "--no-voice"]
    (tmp_path / "taken").write_text("a file")
    assert main([*render_it, "--to", "taken"]) == 2
    assert "taken" in capsys.readouterr().err
    assert main([*render_it, "--to", "my videos"]) == 0
    video = tmp_path / "my videos" / "bugsplain-reorder_list.mp4"
    assert str(video) in capsys.readouterr().out
    assert video.read_bytes() == (folder / "out.mp4").read_bytes()
    assert video.with_suffix(".srt").exists()
    video.unlink()
    main(render_it)
    assert video.exists()


def test_a_failed_render_keeps_the_last_video(folder, monkeypatch, capsys):
    (folder / "out.mp4").write_text("the last good video")
    real = render.ffmpeg
    monkeypatch.setattr(render, "ffmpeg", lambda *args: real("-i", "missing.wav", "none.mp4") if "loudnorm" in str(args) else real(*args))
    assert main(["render", "reorder_list", "--yes"]) == 2
    assert "ffmpeg" in capsys.readouterr().err
    assert (folder / "out.mp4").read_text() == "the last good video"


def test_missing_ffmpeg_points_at_doctor(folder, monkeypatch, capsys):
    monkeypatch.setattr(shutil, "which", lambda name: None)
    assert main(["render", "reorder_list", "--yes"]) == 2
    assert "bugsplain doctor" in capsys.readouterr().err
