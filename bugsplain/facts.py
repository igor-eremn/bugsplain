"""Collects what a progress video needs. The tool counts, so that the AI never has to count a list it has cut."""
import re
import subprocess
from pathlib import Path

MOST = 150  # commits listed, the count is always of all
NOTES = Path(".bugsplain") / "progress.md"
ROADMAPS = ("ROADMAP.md", "roadmap.md", "docs/ROADMAP.md", "TODO.md", "todo.md")


def progress(since):
    return "\n\n".join([commits(since), roadmap(), notes()])


def commits(since):
    done = subprocess.run(["git", "log", f"--since={since}", "--shortstat", "--date=format:%m-%d %H:%M",
                           "--format=%x00%h %ad %s"], capture_output=True, text=True)
    if done.returncode and "does not have any commits" not in done.stderr:
        return "Commits: this is not a git repository."
    entries = done.stdout.split("\0")[1:]
    added, removed = (sum(int(n) for e in entries for n in re.findall(rf"(\d+) {word}", e.partition("\n")[2]))
                      for word in ("insertion", "deletion"))
    names = subprocess.run(["git", "log", f"--since={since}", "--name-only", "--format="], capture_output=True, text=True)
    files = len(set(filter(None, names.stdout.split("\n"))))
    lines = [f"{len(entries)} commits since {since}, {files} files, {added} lines added, {removed} removed"]
    lines += [entry.partition("\n")[0] for entry in entries[:MOST]]
    if len(entries) > MOST:
        lines.append(f"{len(entries) - MOST} older ones are not listed, but they are in the count.")
    return "\n".join(lines)


def roadmap():
    path = next((Path(name) for name in ROADMAPS if Path(name).is_file()), None)
    if not path:
        return f"There is no roadmap here ({ROADMAPS[0]} or TODO.md). Ask the user if there is one somewhere else."
    items = re.findall(r"^\s*[-*] \[([ xX])\] (.+)$", path.read_text(errors="replace"), re.M)
    if not items:
        return f"{path} has no `- [ ]` items to count. Read it."
    done = sum(mark != " " for mark, _ in items)
    return "\n".join([f"{path}: {done} of {len(items)} done", *(f"[{mark.lower()}] {text}" for mark, text in items)])


def notes():
    if not NOTES.is_file():
        return f"There are no notes in {NOTES}."
    return f"{NOTES}:\n{NOTES.read_text(errors='replace').strip()}"
