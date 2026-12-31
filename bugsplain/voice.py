"""Speaks the story with Kokoro. The length of the audio decides how long everything is on screen.
Without a voice, every sentence stays as long as it takes to read."""
import hashlib
import json
import math
import wave
from functools import lru_cache
from pathlib import Path

import numpy as np

from .errors import BugsplainError, check_known

CACHE = Path.home() / ".cache" / "bugsplain"
MODEL, VOICES = "kokoro-v1.0.onnx", "voices-v1.0.bin"
RATE, FPS = 24000, 30
FRAME = RATE // FPS  # samples in one video frame
START, PAUSE, SECTION_PAUSE, HOLD = 0.6, 0.35, 0.55, 1.6
SAMPLES = ("af_bella", "am_michael", "af_heart", "am_fenrir", "bf_emma", "bm_george")  # American and British
READING = 2.8  # words per second, about as fast as the voice


def make(beats, folder, voice, speed, speak=None):
    """One clip per beat in audio/, joined into audio/voice.wav. Writes timing.json and returns it.
    If `voice` is None there is only the timing."""
    audio = folder / "audio"
    if voice:
        audio.mkdir(parents=True, exist_ok=True)
    sound, times = [np.zeros(round(START * RATE), "<i2")], []
    at = len(sound[0])
    for i, beat in enumerate(beats):
        if voice:
            key = hashlib.sha256(json.dumps([beat["say"], voice, speed]).encode()).hexdigest()[:16]
            path = audio / f"{key}.wav"
            if not path.exists():
                speak = speak or speaker(voice, speed)
                save(path, trim(speak(beat["say"]), i + 1))
            clip = load(path)
        else:
            clip = np.zeros(round(max(1, len(beat["say"].split()) / READING) * RATE), "<i2")
        after = beats[i + 1] if i + 1 < len(beats) else None
        pause = HOLD if after is None else SECTION_PAUSE if after.get("section") else PAUSE
        # Every beat starts on a whole frame, so a beat looks the same wherever it moves to.
        length = math.ceil((len(clip) + pause * RATE) / FRAME) * FRAME
        times.append({"start": at / RATE, "length": len(clip) / RATE})
        sound += [clip, np.zeros(length - len(clip), "<i2")]
        at += length
    if voice:
        save(audio / "voice.wav", np.concatenate(sound))
    timing = {"beats": times, "end": at / RATE}
    (folder / "timing.json").write_text(json.dumps(timing, indent=2) + "\n")
    return timing


def samples(names, path):
    """The same sentence in several voices, in one file. Returns when each one starts."""
    sound, starts, at = [], [], 0
    for name in names or SAMPLES:
        text = f"This is {name[3:].capitalize()}. Here is what happened last night, and what needs your decision."
        clip = np.concatenate([trim(speaker(name, 0.97)(text), name), np.zeros(round(0.8 * RATE), "<i2")])
        starts.append((at / RATE, name))
        sound.append(clip)
        at += len(clip)
    path.parent.mkdir(exist_ok=True)
    save(path, np.concatenate(sound))
    return starts


@lru_cache(1)  # loading takes a second
def kokoro(folder):
    from kokoro_onnx import Kokoro

    return Kokoro(str(folder / MODEL), str(folder / VOICES))


def speaker(voice, speed):
    """A function that turns text into samples. Loading the model takes a moment, so it's only done when needed."""
    if not all((CACHE / name).is_file() for name in (MODEL, VOICES)):
        raise BugsplainError("The voice model isn't downloaded. Run setup.sh.")
    model = kokoro(CACHE)
    check_known([voice], model.get_voices(), "The voice")

    def speak(text):
        samples, rate = model.create(text, voice=voice, speed=speed, lang="en-gb" if voice[0] == "b" else "en-us")
        if rate != RATE:
            raise BugsplainError(f"The voice model gave {rate} samples per second, expected {RATE}.")
        return samples

    return speak


def trim(samples, beat):
    """Without the silence around the words, as 16 bit samples."""
    loud = np.flatnonzero(np.abs(samples) > 0.01)
    if not len(loud):
        raise BugsplainError(f"The voice for beat {beat} came out silent.")
    samples = samples[max(0, loud[0] - 600):loud[-1] + 2400]
    return (np.clip(samples, -1, 1) * 32767).astype("<i2")


def save(path, samples):
    partial = path.with_suffix(".tmp")
    with wave.open(str(partial), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(RATE)
        file.writeframes(samples.tobytes())
    partial.rename(path)


def load(path):
    with wave.open(str(path)) as file:
        return np.frombuffer(file.readframes(file.getnframes()), "<i2")
