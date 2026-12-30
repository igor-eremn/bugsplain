"""Checks that this computer has what bugsplain needs, and says how to fix what is missing."""
import subprocess
import sys
from pathlib import Path

MAC = sys.platform == "darwin"
CACHE = Path.home() / ".cache" / "bugsplain"
MODEL_FILES = ("kokoro-v1.0.onnx", "voices-v1.0.bin")


def runs(command, option):
    try:
        return subprocess.run([command, option], capture_output=True).returncode == 0
    except OSError:
        return False


def checks():
    """(name, needed for, ok, how to fix) for everything bugsplain uses."""
    try:
        from . import fonts
    except ImportError as error:  # on Linux skia needs system libraries
        yield "drawing library", "video", False, f"sudo apt install libegl1 libgl1 libfontconfig1 ({error})"
    else:
        yield ("text font", "video", fonts.find("sans"),
               "brew install --cask font-inter" if MAC else "sudo apt install fonts-inter")
        yield ("code font", "video", fonts.find("mono"),
               "brew install --cask font-jetbrains-mono" if MAC else "sudo apt install fonts-jetbrains-mono")
    yield "Python 3.10+", "everything", sys.version_info >= (3, 10), "install Python 3.10 or newer"
    yield ("clang++", "C++", runs("clang++", "--version"),
           "xcode-select --install" if MAC else "sudo apt install clang")
    yield ("ffmpeg", "video", runs("ffmpeg", "-version") and runs("ffprobe", "-version"),
           "brew install ffmpeg" if MAC else "sudo apt install ffmpeg")
    yield ("voice model", "narration", all((CACHE / f).is_file() for f in MODEL_FILES),
           "nothing to do yet, setup.sh will download it when narration is added")


def report():
    """Print every check. Returns 1 if something is missing."""
    missing = 0
    for name, needed_for, ok, fix in checks():
        found = f"{name} ({ok})" if isinstance(ok, str) else name
        print(f"ok       {found}" if ok else f"missing  {name}, needed for {needed_for}\n         fix: {fix}")
        missing |= not ok
    return int(missing)
