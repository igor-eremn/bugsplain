"""Loads story.yaml. A story picks steps of the trace and says what to look at. It can't set values or links."""
import yaml

from .errors import BugsplainError, check_known

SHOW = {"at": None, "step": None, "run": "broken", "highlight": [], "mark_wrong": []}


def load(path, runs):
    """`runs` maps a run's name to its steps. Raises if the story asks for anything they don't have."""
    try:
        story = yaml.safe_load(path.read_text())
    except FileNotFoundError:
        raise BugsplainError(f"There is no {path}. Write the story first.") from None
    except yaml.YAMLError as error:
        raise BugsplainError(f"{path.name} isn't valid YAML: {error}") from None
    if not isinstance(story, dict):
        raise BugsplainError(f"{path.name} needs a title and beats.")
    check_known(story, ("title", "beats", "profile"), "In the story,")
    if not isinstance(story.get("title"), str) or not isinstance(story.get("beats"), list) or not story["beats"]:
        raise BugsplainError(f"{path.name} needs a title and at least one beat.")
    beats = [load_beat(beat, f"In beat {i},", runs) for i, beat in enumerate(story["beats"], 1)]
    return {**story, "beats": beats}


def load_beat(beat, where, runs):
    if not isinstance(beat, dict):
        raise BugsplainError(f"{where} there is no `say` and `show`.")
    check_known(beat, ("say", "show", "section"), where)
    if not isinstance(beat.get("say"), str) or not beat["say"].strip():
        raise BugsplainError(f"{where} `say` is empty.")
    if not isinstance(beat.get("section", ""), str):
        raise BugsplainError(f"{where} `section` has to be a title.")
    if not isinstance(beat.get("show"), list) or not beat["show"]:
        raise BugsplainError(f"{where} `show` is empty.")
    shows = [load_show(show, where, runs) for show in beat["show"]]
    starts = [show["at"] for show in shows]
    if starts[0] != 0:
        raise BugsplainError(f"{where} the first `at` has to start at 0.")
    if starts != sorted(set(starts)):
        raise BugsplainError(f"{where} every `at` has to go up.")
    if starts[-1] >= 1:
        raise BugsplainError(f"{where} `at` is a fraction of the beat, so it has to be below 1.")
    return {**beat, "show": shows}


def load_show(show, where, runs):
    if not isinstance(show, dict):
        raise BugsplainError(f"{where} each `show` needs `at` and `step`.")
    check_known(show, SHOW, where)
    show = {**SHOW, **show}
    if type(show["at"]) not in (int, float) or type(show["step"]) is not int:
        raise BugsplainError(f"{where} each `show` needs `at` and `step` as numbers.")
    if show["run"] not in runs:
        hint = " Trace the fix with `bugsplain trace FILE --fixes NAME`." if show["run"] == "fixed" else ""
        raise BugsplainError(f"{where} run `{show['run']}` has no trace.{hint}")
    steps = runs[show["run"]]
    if not 1 <= show["step"] <= len(steps):
        raise BugsplainError(f"{where} step {show['step']} isn't in the {show['run']} trace, which has 1 to {len(steps)}.")
    step = steps[show["step"] - 1]
    for key in ("highlight", "mark_wrong"):
        if not isinstance(show[key], list):
            raise BugsplainError(f"{where} `{key}` has to be a list of names.")
        check_known(show[key], [*step["vars"], *step["arrays"], *step["heap"]], f"{where} at step {show['step']},")
    return show
