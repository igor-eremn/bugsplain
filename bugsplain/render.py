"""Turns a story and its traces into pictures."""
import difflib
import json
from pathlib import Path

import skia
import yaml

from . import fonts, story
from .errors import BugsplainError, check_known
from .scene import engine, layout, linked_list
from .trace import schema

THEMES = Path(__file__).parent.parent / "themes"
THEME_KEYS = ("background", "panel", "text", "code", "group_a", "group_b", "good", "bad", "current")
PER_SHEET = 6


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
    added = added_lines(runs)
    start, places = {}, {}
    for name, run in runs.items():
        shown = [run["steps"][show["step"] - 1] for _, show in shows if show["run"] == name]
        if any(step["arrays"] for step in shown):
            raise BugsplainError("This trace has an array, and arrays can't be drawn yet.")
        if shown:
            start[name] = next((step for step in run["steps"] if step["heap"]), run["steps"][0])
            places[name] = linked_list.place(start[name], shown)
    out, top, last_run = [], None, None
    for beat, show in shows:
        name, run = show["run"], runs[show["run"]]
        step = run["steps"][show["step"] - 1]
        function = next((f["lines"] for f in run["functions"] if f["lines"][0] <= step["line"] <= f["lines"][1]),
                        (1, len(run["lines"])))
        code, top = layout.code_panel(run["lines"], step["line"], function, theme, top if name == last_run else None,
                                      added.get(name, ()))
        last_run = name
        out.append({**layout.title(told["title"], theme), **code,
                    **linked_list.diagram(step, places[name], start[name], theme, show["highlight"], show["mark_wrong"]),
                    **layout.caption(beat["say"], theme)})
    return out


def added_lines(runs):
    """Line numbers in the fixed file that the broken one doesn't have."""
    if "fixed" not in runs:
        return {}
    match = difflib.SequenceMatcher(None, runs["broken"]["lines"], runs["fixed"]["lines"], autojunk=False)
    return {"fixed": {i + 1 for kind, _, _, a, b in match.get_opcodes() if kind != "equal" for i in range(a, b)}}


def stills(folder, theme_name):
    """Writes one picture per state and contact sheets. Returns the sheets and anything that overlaps."""
    theme, runs = load_theme(theme_name), load_runs(folder)
    told = story.load(folder / "story.yaml", {name: run["steps"] for name, run in runs.items()})
    names = [f"beat {b}, {show['run']} step {show['step']}" for b, beat in enumerate(told["beats"], 1) for show in beat["show"]]
    out = folder / "stills"
    out.mkdir(exist_ok=True)
    for old in out.glob("*.png"):
        old.unlink()
    pictures, problems = [], []
    for i, scene in enumerate(scenes(told, runs, theme), 1):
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
    return sheets, problems
