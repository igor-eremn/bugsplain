import argparse
import json
import re
import shutil
import sys
from pathlib import Path

from . import doctor, estimate, facts, runner
from .errors import BugsplainError
from .trace import schema
from .trace.cpp.instrument import trace
from .trace.summary import summary


def main(argv=None):
    parser = argparse.ArgumentParser(prog="bugsplain", description="Shows exactly where broken code goes wrong.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("doctor", help="check that everything needed is installed")
    for name, text in (("run", "run the failing test"), ("trace", "run it and record every step")):
        command = commands.add_parser(name, help=text)
        command.add_argument("file", type=Path)
        command.add_argument("--test", help='the arguments, for example "[1,2,3], 5"')
        command.add_argument("--expect", help='the right result, for example "[1,3,2]"')
        command.add_argument("--function", help="which function to call, if the file has several")
        command.add_argument("--name", help="folder name inside .bugsplain, by default the file name")
        if name == "trace":
            command.add_argument("--fixes", metavar="NAME", help="trace FILE as the fix for NAME, with the same test")
    command = commands.add_parser("progress", help="the commits, roadmap and notes, counted, for a progress video")
    command.add_argument("--since", default="24 hours ago", help='for example "yesterday 18:00"')
    command = commands.add_parser("voices", help="hear several voices say the same sentence")
    command.add_argument("names", nargs="*", help="for example am_michael bf_emma")
    command = commands.add_parser("steps", help="show the recorded steps, with only what changed")
    command.add_argument("name", help="folder name inside .bugsplain")
    command.add_argument("range", nargs="?", help="for example 31-60")
    command.add_argument("--run", choices=("broken", "fixed"), default="broken")
    command = commands.add_parser("estimate", help="how many tokens an AI needs to make the video, before it starts")
    command.add_argument("name", help="folder name inside .bugsplain")
    command.add_argument("--window", type=int, help="size of your AI's context window, in tokens")
    command.add_argument("--used", type=int, default=0, help="tokens already in the chat. A new Claude Code chat starts at about 29000")
    command.add_argument("--price", type=float, nargs=3, metavar=("READ", "WRITTEN", "REREAD"),
                         help="dollars per million tokens: input, output and cached input")
    for name, text in (("stills", "draw one picture per moment of story.yaml, to check before a video"),
                       ("voice", "speak story.yaml, one clip per beat"),
                       ("render", "make the video, once its stills have been drawn")):
        command = commands.add_parser(name, help=text)
        command.add_argument("name", help="folder name inside .bugsplain")
        command.add_argument("--profile", help="colors, font, logo and voice, by default the one named in story.yaml")
        if name != "stills":
            command.add_argument("--voice")
            command.add_argument("--speed", type=float)
        if name == "render":
            command.add_argument("--yes", action="store_true", help="don't stop to look at the stills first")
            command.add_argument("--no-voice", action="store_true", help="captions only")
            command.add_argument("--to", metavar="FOLDER", help="save the video here, now and next time in this project")
    options = parser.parse_args(argv)
    fixes = getattr(options, "fixes", None)
    if options.command in ("run", "trace") and not fixes and (options.test is None or options.expect is None):
        parser.error("--test and --expect are both needed")
    if options.command == "doctor":
        return doctor.report()
    if options.command == "progress":
        print(facts.progress(options.since))
        return 0
    try:
        if options.command == "voices":
            from . import voice

            path = Path(".bugsplain") / "voices.wav"
            print(*(f"{at:5.1f} s  {name}" for at, name in voice.samples(options.names, path)), path.resolve(), sep="\n")
            return 0
        name = fixes or options.name or options.file.stem
        if not re.fullmatch(r"\w[\w.-]*", name):
            raise BugsplainError(f"--name can only have letters, numbers, dots, dashes and underscores, not {name!r}.")
        out = Path(".bugsplain") / name
        if options.command == "steps":
            print(chosen_steps(out if options.run == "broken" else out / "fixed", options))
            return 0
        if options.command == "estimate":
            print(estimate.table(out, options.window, options.used, options.price))
            return 0
        if options.command in ("stills", "voice", "render"):
            return present(options, out)
        if fixes:
            return trace_fix(options.file, out)
        act = trace if options.command == "trace" else runner.run
        result = act(options.file, options.test, options.expect, out, options.function)
        print(describe(result))
        if (out / "trace.jsonl").exists():
            print_recorded(out / "trace.jsonl")
        else:
            print(f"Details in {out / 'run.json'}")
    except BugsplainError as error:
        print(f"bugsplain: {error}", file=sys.stderr)
        return 2
    return 0


def present(options, out):
    from . import render, voice  # not at the top: doctor has to run when skia can't load

    video = render.Video(out, options.profile)
    if options.command != "stills":
        speaker, speed = options.voice or video.theme["voice"], options.speed or video.theme["speed"]
    if options.command == "voice":
        timing = voice.make(video.told["beats"], out, speaker, speed)
        print(f"{len(timing['beats'])} beats, {timing['end']:.1f} s in {out / 'audio' / 'voice.wav'}")
        return 0
    if options.command == "stills" or not options.yes and render.stills_are_new(video):
        sheets, problems = render.stills(video)
        print(*(f"WARNING {problem}" for problem in problems), *sheets, sep="\n")
        if options.command == "render":
            print("Look at these stills first. Then run the same command again to make the video.")
        return 0
    folder = videos_folder(options.to, out.parent)
    path, picture, sound = render.render(video, None if options.no_voice else speaker, speed)
    if folder:
        path = shutil.copy(path, folder / f"bugsplain-{out.name}.mp4")
        shutil.copy(out / "out.srt", path.with_suffix(".srt"))
    print(f"{path.resolve()}, picture {picture:.2f} s, " + (f"sound {sound:.2f} s" if sound else "no sound"))
    return 0


def videos_folder(chosen, project):
    """The folder the user picked for videos, now or earlier in this project. None if they never did."""
    remembered = project / "videos-folder"
    if not chosen and not remembered.is_file():
        return None
    folder = Path(chosen or remembered.read_text()).expanduser().resolve()
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise BugsplainError(f"Can't save videos in {folder}: {error.strerror}. Pick another folder with --to.") from None
    remembered.write_text(str(folder))
    return folder


def trace_fix(file, out):
    """Trace a corrected version with the very same test as the bug."""
    if not (out / "trace.jsonl").is_file():
        raise BugsplainError(f"There is no trace in {out} to fix. Run `bugsplain trace` on the broken code first.")
    bug = json.loads((out / "run.json").read_text())
    trace(file, json.dumps(bug["test"])[1:-1], json.dumps(bug["expected"]), out / "fixed", bug["function"], fix=True)
    print("The fix passes the test.")
    print_recorded(out / "fixed" / "trace.jsonl")
    return 0


def chosen_steps(folder, options):
    if not (folder / "trace.jsonl").is_file():
        hint = f" FILE --fixes {options.name}" if options.run == "fixed" else ""
        raise BugsplainError(f"There is no trace in {folder}. Run `bugsplain trace{hint}` first.")
    steps, _ = schema.read(folder / "trace.jsonl")
    if not options.range:
        return summary(steps)
    match = re.fullmatch(r"(\d+)(?:-(\d+))?", options.range)
    first, last = (int(match[1]), int(match[2] or match[1])) if match else (0, 0)
    if not 1 <= first <= last <= len(steps):
        raise BugsplainError(f"Give steps from 1 to {len(steps)}, for example 1-{min(20, len(steps))}.")
    return summary(steps, first, last)


def print_recorded(path):
    steps, end = schema.read(path)
    print(f"Recorded {end['steps']} steps in {path}" + (", then hit the cap" if end["truncated"] else ""))
    if end["untraced"]:
        print(f"Not recorded, the type isn't supported yet: {', '.join(end['untraced'])}")
    print(summary(steps))


def describe(result):
    outcome = result["outcome"]
    if outcome == "pass":
        return "The test passes, so there is no bug to show."
    if outcome == "compile_error":
        return f"It doesn't compile. Line {result['line']}: {result['message']}"
    if outcome == "timeout":
        return f"It didn't finish in {result['seconds']} seconds."
    if outcome == "crash":
        return f"It crashed ({result['signal']}). {result['message']}".strip()
    return f"Wrong result: expected {json.dumps(result['expected'])}, got {json.dumps(result['actual'])}"
