"""Turns a story and its traces into still pictures and a video."""
import difflib
import hashlib
import json
import os
import shutil
import subprocess
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

import skia
import yaml

from . import fonts, story, voice
from .errors import BugsplainError, check_known
from .scene import engine, layout, linked_list, slides
from .trace import schema

THEMES = Path(__file__).parent.parent / "themes"
THEME_KEYS = ("background", "panel", "text", "code", "group_a", "group_b", "good", "bad", "current")
PER_SHEET = 6
TRANSITION = 0.65  # seconds, or less if the next state comes sooner


def load_theme(name):
    path = THEMES / f"{name}.yaml"
    if not path.is_file():
        raise BugsplainError(f"There is no theme `{name}`. Known: {', '.join(sorted(p.stem for p in THEMES.glob('*.yaml')))}")
    theme = yaml.safe_load(path.read_text())
    check_known(theme, THEME_KEYS, f"In the theme {name},")
    missing = [key for key in THEME_KEYS if key not in theme]
    if missing:
        raise BugsplainError(f"The theme {name} has no {', '.join(missing)}.")
    return theme


def load_runs(folder):
    """The traced runs in a video folder: `broken`, and `fixed` if the fix was traced."""
    runs = {}
    for name, place in (("broken", folder), ("fixed", folder / "fixed")):
        if not (place / "trace.jsonl").is_file():
            continue
        result = json.loads((place / "run.json").read_text())
        steps, _ = schema.read(place / "trace.jsonl")
        # The copy that was traced: the user's own file may have changed since.
        lines = (place / "original" / Path(result["file"]).name).read_text(errors="replace").splitlines()
        runs[name] = {"steps": steps, "lines": lines, "functions": result["functions"]}
    if "broken" not in runs:
        raise BugsplainError(f"There is no trace in {folder}. Run `bugsplain trace` first.")
    return runs


def scenes(told, runs, theme):
    """One scene for every `show` in the story."""
    shows = [(beat, show) for beat in told["beats"] for show in beat["show"]]
    number = {id(beat): i for i, beat in enumerate(told["beats"], 1)}
    added = added_lines(runs)
    start, places = {}, {}
    for name, run in runs.items():
        shown = [run["steps"][show["step"] - 1] for _, show in shows if show.get("run") == name]
        if any(step["arrays"] for step in shown):
            raise BugsplainError("This trace has an array, and arrays can't be drawn yet.")
        if shown:
            start[name] = next((step for step in run["steps"] if step["heap"]), run["steps"][0])
            places[name] = linked_list.place(start[name], shown)
    out, top, last_run, heading = [], None, None, told["title"]
    for beat, show in shows:
        heading = beat.get("section") or heading
        if "step" not in show:
            top = layout.title(heading, theme) if show["kind"] != "title" else {}
            try:
                out.append({**top, **slides.slide(show, theme), **layout.caption(beat["say"], theme)})
            except BugsplainError as error:
                raise BugsplainError(f"In beat {number[id(beat)]}: {error}") from None
            last_run = None
            continue
        name, run = show["run"], runs[show["run"]]
        step = run["steps"][show["step"] - 1]
        function = next((f["lines"] for f in run["functions"] if f["lines"][0] <= step["line"] <= f["lines"][1]),
                        (1, len(run["lines"])))
        code, top = layout.code_panel(run["lines"], step["line"], function, theme, top if name == last_run else None,
                                      added.get(name, ()))
        last_run = name
        diagram = linked_list.diagram(step, places[name], start[name], theme, show["highlight"], show["mark_wrong"])
        if name != "broken":  # another run: its links and pointers fade in, they didn't move there
            diagram = {key if key.startswith("node") else f"{name} {key}": e for key, e in diagram.items()}
        out.append({**layout.title(heading, theme), **code, **diagram,
                    **layout.caption(beat["say"], theme)})
    return out


def added_lines(runs):
    """Line numbers in the fixed file that the broken one doesn't have."""
    if "fixed" not in runs:
        return {}
    match = difflib.SequenceMatcher(None, runs["broken"]["lines"], runs["fixed"]["lines"], autojunk=False)
    return {"fixed": {i + 1 for kind, _, _, a, b in match.get_opcodes() if kind != "equal" for i in range(a, b)}}


class Video:
    """A story with its scenes, ready to draw."""

    def __init__(self, folder, theme_name):
        self.folder, self.theme, runs = folder, load_theme(theme_name), {}
        if (folder / "trace.jsonl").is_file():
            runs = load_runs(folder)
        self.told = story.load(folder / "story.yaml", {name: run["steps"] for name, run in runs.items()})
        self.scenes = scenes(self.told, runs, self.theme)
        self.key = digest(self.scenes, self.theme)


def digest(*what):
    """Changes when the picture would. That includes changes to the drawing code."""
    code = "".join(p.read_text() for p in [Path(__file__), *sorted((Path(__file__).parent / "scene").glob("*.py"))])
    return hashlib.sha256(json.dumps([what, code]).encode()).hexdigest()[:16]


# --- stills ---


def stills_are_new(video):
    """Whether these exact stills were never drawn, so nobody can have looked at them."""
    seen = video.folder / "stills" / ".key"
    return not seen.is_file() or seen.read_text() != video.key


def stills(video):
    """Writes one picture per state and contact sheets. Returns the sheets and anything that overlaps."""
    told, theme = video.told, video.theme
    shows = [(b, show) for b, beat in enumerate(told["beats"], 1) for show in beat["show"]]
    whole = [(b, show, scene) for (b, show), scene in zip(shows, video.scenes) if show.get("whole", True)]
    names = [f"beat {b}, " + (f"{show['run']} step {show['step']}" if "step" in show else show["kind"]) for b, show, _ in whole]
    out = video.folder / "stills"
    out.mkdir(exist_ok=True)
    for old in out.glob("*.png"):
        old.unlink()
    pictures, problems = [], []
    for i, (_, _, scene) in enumerate(whole, 1):
        problems += [f"still {i}: {a} overlaps {b}" for a, b in layout.overlaps(scene)]
        pictures.append(engine.picture(scene, theme))
        pictures[-1].save(str(out / f"{i:02}.png"))
    sheets = []
    for first in range(0, len(pictures), PER_SHEET):
        page = skia.Surface(1920, (min(PER_SHEET, len(pictures) - first) + 1) // 2 * 580)
        canvas = page.getCanvas()
        canvas.clear(skia.ColorBLACK)
        for q, (image, name) in enumerate(zip(pictures[first:first + PER_SHEET], names[first:])):
            x, y = q % 2 * 964, q // 2 * 580
            canvas.drawString(f"{first + q + 1}  {name}", x + 8, y + 28, fonts.font("sans", 22), skia.Paint(Color=skia.ColorWHITE))
            canvas.drawImageRect(image, skia.Rect.MakeXYWH(x, y + 38, 956, 538),
                                 skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear))
        sheets.append(out / f"sheet-{first // PER_SHEET + 1}.png")
        page.makeImageSnapshot().save(str(sheets[-1]))
    (out / ".key").write_text(video.key)
    return sheets, problems


# --- video ---


def render(video, voice_name, speed):
    """Speaks the story, draws every beat and joins it all into out.mp4 and out.srt. No sound if `voice_name` is None."""
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise BugsplainError("ffmpeg is missing. Run `bugsplain doctor` to see how to install it.")
    folder, beats = video.folder, video.told["beats"]
    timing = voice.make(beats, folder, voice_name, speed)
    parts = folder / "parts"
    parts.mkdir(exist_ok=True)
    jobs = [(part, parts / f"{digest(part, video.theme)}.mp4") for part in split(video, timing)]
    missing = [(part, str(path), video.theme) for path, part in {path: part for part, path in jobs}.items() if not path.exists()]
    if missing:
        workers = min(len(missing), max(1, (os.cpu_count() or 2) // 2))  # x264 uses threads of its own
        with ProcessPoolExecutor(workers, mp_context=get_context("spawn")) as pool:
            list(pool.map(draw_part, *zip(*missing)))
    for old in set(parts.glob("*.mp4")) - {path for _, path in jobs}:
        old.unlink()

    listing, silent, partial = parts / "list.txt", folder / "silent.tmp.mp4", folder / "out.tmp.mp4"
    listing.write_text("".join(f"file '{path.name}'\n" for _, path in jobs))
    try:
        ffmpeg("-f", "concat", "-i", listing, "-c", "copy", silent)
        audio = ["-i", folder / "audio" / "voice.wav", "-map", "0:v", "-map", "1:a",
                 "-af", f"loudnorm=I=-16:TP=-1.5,atrim=end={timing['end']}", "-ar", "48000", "-c:a", "aac", "-b:a", "160k"]
        ffmpeg("-i", silent, *(audio if voice_name else []), "-c:v", "copy", "-movflags", "+faststart", partial)
        picture, sound = length(partial, "v"), length(partial, "a") if voice_name else None
        if voice_name and abs(picture - sound) > 0.1:
            raise BugsplainError(f"The picture is {picture:.2f} s and the sound {sound:.2f} s, so the video was dropped.")
        (folder / "out.srt").write_text(subtitles(beats, timing))
        partial.rename(folder / "out.mp4")
    finally:
        silent.unlink(missing_ok=True)
        partial.unlink(missing_ok=True)
    return folder / "out.mp4", picture, sound


def split(video, timing):
    """One part per beat: how many frames, and which scene starts when. Times count from the start of the part, so a
    beat that only moved in time stays the same part and isn't drawn again."""
    parts, before, scene = [], {}, iter(video.scenes)
    ends = [b["start"] for b in timing["beats"][1:]] + [timing["end"]]
    begin = 0
    for beat, time, end in zip(video.told["beats"], timing["beats"], ends):
        lead = time["start"] - begin
        states = [[lead + show["at"] * time["length"], next(scene)] for show in beat["show"]]
        if begin == 0:
            states[0][0] = 0  # the first picture is there before the voice
        parts.append({"frames": round((end - begin) * voice.FPS), "before": before,
                      "states": [[round(at, 4), state] for at, state in states]})
        # A caption ends with its beat. Otherwise changing one would mean drawing the next beat again.
        before = {key: e for key, e in states[-1][1].items() if not key.startswith("caption")}
        begin = end
    return parts


def draw_part(part, path, theme):
    """Draws one part and encodes it. Runs in a process of its own."""
    partial = path.replace(".mp4", ".tmp.mp4")
    encoder = subprocess.Popen(
        ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{layout.W}x{layout.H}",
         "-r", str(voice.FPS), "-i", "-", "-c:v", "libx264", "-crf", "18", "-preset", "veryfast", "-pix_fmt", "yuv420p",
         partial], stdin=subprocess.PIPE)
    surface = skia.Surface(layout.W, layout.H)
    drawn = data = None
    for frame in range(part["frames"]):
        index, u = moment(part, frame / voice.FPS)
        if (index, u) != drawn:  # nothing moved: the last picture is still right
            before = part["states"][index - 1][1] if index else part["before"]
            engine.draw(surface.getCanvas(), engine.between(before, part["states"][index][1], u), theme)
            data, drawn = surface.toarray(colorType=skia.kBGRA_8888_ColorType).tobytes(), (index, u)
        encoder.stdin.write(data)
    encoder.stdin.close()
    if encoder.wait():
        raise BugsplainError("ffmpeg couldn't encode a part of the video.")
    os.rename(partial, path)


def moment(part, t):
    """Which state is on screen at `t`, and how far the change to it has come."""
    states = part["states"]
    index = max(i for i, (start, _) in enumerate(states) if i == 0 or start <= t)
    start = states[index][0]
    end = states[index + 1][0] if index + 1 < len(states) else part["frames"] / voice.FPS
    u = min(1, max(0, (t - start) / min(TRANSITION, (end - start) * 0.95)))
    return index, u * u * (3 - 2 * u)


def ffmpeg(*options):
    done = subprocess.run(["ffmpeg", "-y", "-v", "error", *map(str, options)], capture_output=True, text=True)
    if done.returncode:
        raise BugsplainError(f"ffmpeg failed: {done.stderr.strip()[-500:]}")


def length(path, kind):
    done = subprocess.run(["ffprobe", "-v", "error", "-select_streams", kind, "-show_entries", "stream=duration",
                           "-of", "csv=p=0", str(path)], capture_output=True, text=True, check=True)
    return float(done.stdout)


def subtitles(beats, timing):
    def clock(seconds):
        ms = round(seconds * 1000)
        return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"

    return "\n".join(f"{i}\n{clock(t['start'])} --> {clock(t['start'] + t['length'])}\n{' '.join(beat['say'].split())}\n"
                     for i, (beat, t) in enumerate(zip(beats, timing["beats"]), 1))
