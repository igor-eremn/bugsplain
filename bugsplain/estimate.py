"""Estimates the tokens an AI needs for one video. It counts what the AI reads and writes, so it works for any AI."""
import json
from pathlib import Path

from .errors import BugsplainError
from .trace import schema
from .trace.summary import summary

SKILL = Path(__file__).parent.parent / "SKILL.md"
# Each pair is a low and a high guess.
CHARS_PER_TOKEN = (4, 2.5)  # AIs split text differently
SHEET = (1568, 4784)  # one picture of stills: the smallest and largest limit of current Claude models
# From three real sessions, see test_estimate.py. The high ends leave room for AIs that think more.
# shortcut: only one AI was measured, measure others when someone reports a number outside the range
THINKING = (1.5, 4)  # tokens of thinking for each token of code, story and answers
REQUESTS = (8, 16)  # how often the AI is called, and rereads the whole chat
MESSAGES = 1500  # characters of commands, short answers and the diagnosis


def tokens(folder, short=False, review=False, used=0):
    """Low and high: what is `read` and `written` once, their sum `added` to the chat, and what is `reread`."""
    if not (folder / "trace.jsonl").is_file():
        raise BugsplainError(f"There is no trace in {folder}. Run `bugsplain trace` first, it uses no tokens.")
    file = json.loads((folder / "run.json").read_text())["file"]
    code = len((folder / "original" / Path(file).name).read_text(errors="replace"))
    steps = len(summary(schema.read(folder / "trace.jsonl")[0]))
    beats, sheets = (4, 1) if short else (8, 2)
    read = len(SKILL.read_text()) + code + steps * (1 if short else 2)  # the fix is traced too
    write = MESSAGES + beats * 190 + (0 if short else code)
    out = {"read": [], "written": [], "added": [], "reread": []}
    for size, sheet, thinking, requests in zip(CHARS_PER_TOKEN, SHEET, THINKING, REQUESTS):
        out["read"].append(round(read / size + sheets * sheet * review))
        out["written"].append(round(write / size * (1 + thinking)))
        out["added"].append(out["read"][-1] + out["written"][-1])
        out["reread"].append(requests * (used + out["added"][-1] // 2))  # the chat grows, so half on average
    return out


def table(folder, window=None, used=0, price=None):
    """`price` is dollars per million tokens: read, written, reread."""
    if window is not None and not 0 <= used < window or used < 0:
        raise BugsplainError("--used has to be smaller than --window, and neither can be below 0.")
    if price and min(price) < 0:
        raise BugsplainError("--price can't be below 0.")
    rows, full = [], tokens(folder, used=used)
    for name, t in (("full video", full), ("--short", tokens(folder, short=True, used=used)),
                    ("--review-stills", tokens(folder, review=True, used=used)), ("--no-voice", full)):
        low, high = t["added"]
        row = f"{name:<17}{f'{low / 1000:.0f}k-{high / 1000:.0f}k':<10}"
        if window:
            row += f"{f'{low / window:.0%}'[:-1] + f'-{high / window:.0%}':<9}"
        if price:
            cost = [sum(p * t[k][i] for p, k in zip(price, ("read", "written", "reread"))) / 1e6 for i in (0, 1)]
            row += f"${cost[0]:.2f}-{cost[1]:.2f}"
        rows.append(row.rstrip())
    rows[1] += "   only the bug, no fix"
    rows[2] += "   the AI checks the pictures itself"
    rows[3] += "   same: the voice is made on your computer"
    heads = "tokens added to the chat" + (", part of the window" if window else "") + (", cost" if price else "")
    if window and used + full["added"][1] > window:
        rows.append("This chat may be too full. Start a new chat for the video.")
    return "\n".join([heads, *rows])
