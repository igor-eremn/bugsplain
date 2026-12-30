import argparse
import json
import re
import sys
from pathlib import Path

from . import doctor, runner
from .errors import BugsplainError
from .trace.cpp.instrument import trace


def main(argv=None):
    parser = argparse.ArgumentParser(prog="bugsplain", description="Shows exactly where broken code goes wrong.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("doctor", help="check that everything needed is installed")
    for name, text in (("run", "run the failing test"), ("trace", "run it and record every step")):
        command = commands.add_parser(name, help=text)
        command.add_argument("file", type=Path)
        command.add_argument("--test", required=True, help='the arguments, for example "[1,2,3], 5"')
        command.add_argument("--expect", required=True, help='the right result, for example "[1,3,2]"')
        command.add_argument("--function", help="which function to call, if the file has several")
        command.add_argument("--name", help="folder name inside .bugsplain, by default the file name")
    options = parser.parse_args(argv)
    if options.command == "doctor":
        return doctor.report()
    try:
        name = options.name or options.file.stem
        if not re.fullmatch(r"\w[\w.-]*", name):
            raise BugsplainError(f"--name can only have letters, numbers, dots, dashes and underscores, not {name!r}.")
        out = Path(".bugsplain") / name
        act = trace if options.command == "trace" else runner.run
        result = act(options.file, options.test, options.expect, out, options.function)
        print(describe(result))
        recorded = out / "trace.jsonl"
        if recorded.exists():
            end = json.loads(recorded.read_text().splitlines()[-1])
            print(f"Recorded {end['steps']} steps in {recorded}" + (", then hit the cap" if end["truncated"] else ""))
            if end["untraced"]:
                print(f"Not recorded, the type isn't supported yet: {', '.join(end['untraced'])}")
        else:
            print(f"Details in {out / 'run.json'}")
    except BugsplainError as error:
        print(f"bugsplain: {error}", file=sys.stderr)
        return 2
    return 0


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
