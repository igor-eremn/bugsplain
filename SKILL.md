---
name: bugsplain
description: Runs broken C++ code with a failing test, records every step of the real run, and explains exactly where it goes wrong. Use when asked to show, trace or explain why a piece of code fails a test.
---

# bugsplain

Video isn't built yet. For now this records a run and explains the bug from the recording.
`SKILL` below is the folder of this file.

## Setup, once per computer

Run `bash SKILL/setup.sh`, then `SKILL/.venv/bin/bugsplain doctor` if something is missing.

## Workflow

1. **Ask for what is missing.** You need the file, a failing input and the expected output. If the expected output isn't
   given, ask. Never guess what the code was meant to do.
2. **Read the code before running it.** If it touches files or the network, tell the user and wait for a yes.
3. **Record it**, from the user's project folder:
   `SKILL/.venv/bin/bugsplain trace solution.cpp --test "[1,2,3,4,5]" --expect "[1,5,2,4,3]"`
   Several arguments are separated by commas. Use `--function` if the file has more than one.
4. **Diagnose.** Read `.bugsplain/<name>/trace.jsonl`; the format is at the top of `SKILL/bugsplain/trace/schema.py`.
   Find the first step where the state goes wrong and write `.bugsplain/<name>/diagnosis.md`: the step, the line, what
   the state is and what it should be.

## Rules

- Every claim about a value, a link or a pointer comes from the trace. If the trace doesn't have it, don't say it.
- Never change the user's file. Try a fix on a copy, and call it a fix only after it passes the failing test.
- If the test passes, say so and stop. Don't invent a bug.
- Doesn't compile: there is no trace. Explain the error and its line from `run.json`.
- Doesn't finish: that is the finding. Use the steps recorded before the timeout.
- Crashes: the last step is the key moment. A step shows the state just before its line runs.
