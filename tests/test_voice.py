import json
import wave

import numpy as np
import pytest

from bugsplain import voice
from bugsplain.cli import main
from bugsplain.errors import BugsplainError


class Speaker:
    """Stands in for Kokoro: a tone of 0.2 s per word, with silence around it."""

    def __init__(self):
        self.said = []

    def __call__(self, text):
        self.said.append(text)
        tone = 0.5 * np.sin(np.arange(int(0.2 * len(text.split()) * voice.RATE)) / 10)
        return np.concatenate([np.zeros(9000), tone, np.zeros(15000)]).astype("f4")


BEATS = [{"say": "One two three."}, {"say": "Four five."}, {"say": "The fix.", "section": "The fix"}]


def test_timing_matches_the_audio_and_sits_on_whole_frames(tmp_path):
    timing = voice.make(BEATS, tmp_path, "af_heart", 1, Speaker())
    assert json.loads((tmp_path / "timing.json").read_text()) == timing
    with wave.open(str(tmp_path / "audio" / "voice.wav")) as sound:
        assert sound.getnframes() / sound.getframerate() == pytest.approx(timing["end"])
    for value in [timing["end"], *(b["start"] for b in timing["beats"])]:
        assert value * voice.FPS == pytest.approx(round(value * voice.FPS))
    assert 0.6 <= timing["beats"][0]["length"] < 0.75  # silence around the words is trimmed


def test_pauses(tmp_path):
    timing = voice.make(BEATS, tmp_path, "af_heart", 1, Speaker())
    one, two, three = timing["beats"]
    frame = 1 / voice.FPS
    assert one["start"] == 0.6
    assert 0.35 <= two["start"] - one["start"] - one["length"] <= 0.35 + frame
    assert 0.5 <= three["start"] - two["start"] - two["length"] <= 0.6 + frame  # a new section
    assert 1.6 <= timing["end"] - three["start"] - three["length"] <= 1.6 + frame


def test_changing_one_sentence_speaks_one_clip(tmp_path):
    speaker = Speaker()
    voice.make(BEATS, tmp_path, "af_heart", 1, speaker)
    voice.make([BEATS[0], {"say": "Changed."}, BEATS[2]], tmp_path, "af_heart", 1, speaker)
    assert speaker.said == ["One two three.", "Four five.", "The fix.", "Changed."]
    voice.make(BEATS, tmp_path, "am_michael", 1, speaker)
    assert len(speaker.said) == 7  # another voice speaks everything again


def test_without_a_voice_there_is_time_to_read(tmp_path, monkeypatch):
    monkeypatch.setattr(voice, "CACHE", tmp_path / "no model here")
    timing = voice.make([{"say": "Short."}, {"say": "word " * 20}], tmp_path, None, 1)
    short, long = (b["length"] for b in timing["beats"])
    assert short >= 1 and 6 < long < 8
    assert timing["end"] * voice.FPS == pytest.approx(round(timing["end"] * voice.FPS))
    assert not list(tmp_path.rglob("*.wav"))


def test_silence_is_an_error(tmp_path):
    with pytest.raises(BugsplainError, match="beat 1.*silent"):
        voice.make(BEATS, tmp_path, "af_heart", 1, lambda text: np.zeros(1000, "f4"))
    assert not list((tmp_path / "audio").glob("*.wav"))


def test_missing_model_points_at_setup(tmp_path, monkeypatch):
    monkeypatch.setattr(voice, "CACHE", tmp_path)
    with pytest.raises(BugsplainError, match="setup.sh"):
        voice.make(BEATS, tmp_path, "af_heart", 1)


def test_samples_of_several_voices(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    used = []
    monkeypatch.setattr(voice, "speaker", lambda name, speed: used.append(name) or Speaker())
    assert main(["voices"]) == 0
    assert len(used) >= 5 and "af_heart" in used and "am_michael" in used
    out = capsys.readouterr().out
    assert all(name in out for name in used) and "voices.wav" in out
    main(["voices", "bm_lewis", "af_sky"])
    assert used[-2:] == ["bm_lewis", "af_sky"]
    with wave.open(str(tmp_path / ".bugsplain" / "voices.wav")) as sound:
        assert 3 < sound.getnframes() / voice.RATE < 12


@pytest.mark.skipif(not (voice.CACHE / "kokoro-v1.0.onnx").exists(), reason="the voice model isn't downloaded")
def test_the_real_voice(tmp_path):
    timing = voice.make([{"say": "Look at head."}], tmp_path, "af_heart", 0.97)
    assert 0.5 < timing["beats"][0]["length"] < 2
    with pytest.raises(BugsplainError, match="af_hart.*af_heart"):
        voice.make([{"say": "Hello."}], tmp_path, "af_hart", 1)
