---
name: bugsplain
description: Runs broken C++ code with a failing test, records every step of the real run, and makes a short narrated video that shows exactly where it goes wrong, drawn from that recording. Use when asked for a video or a visual explanation of why a piece of code fails a test.
---

# bugsplain

Makes a short narrated video of a bug. Every diagram in it comes from a recorded run.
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
5. **Prove the fix.** Write the smallest fix in a new file and record it with the same test:
   `SKILL/.venv/bin/bugsplain trace fixed.cpp --fixes <name>`. It is refused if the test still fails.
6. **Write `.bugsplain/<name>/story.yaml`**, like `SKILL/tests/fixtures/reorder_list.yaml`. Each beat is what is said and
   which recorded steps are shown. `highlight` and `mark_wrong` take variable names or node ids from that step.
   Use `run: fixed` for steps of the fix, and `section: The fix` on a beat to change the heading there.
7. **Draw the stills**: `SKILL/.venv/bin/bugsplain stills <name>`. Look at every sheet, fix any warning, then show them
   to the user and wait for approval, unless they passed `--yes`.
8. **Make the video**: `SKILL/.venv/bin/bugsplain render <name>`. It writes `out.mp4` and `out.srt` in
   `.bugsplain/<name>/`. If the stills changed since they were last drawn, it draws them and stops: show them again.
   `--yes` skips that stop. Other options: `--voice am_michael`, `--speed 1.0`.
9. **Check a few frames of the video** before saying it's done. Say that you can't listen to the voice.

To change a video, edit `story.yaml` and repeat from step 7. Only the changed beats are spoken and drawn again.

## Narration

- Write for the ear. Short sentences, no symbols: "one, then five", not `1->5`.
- One idea per beat, at most two sentences.
- Say what is right first, then where it breaks, then the smallest fix.
- Point at the screen: "look at head, it's still on node one".
- No intro filler, no jokes about the mistake, no praise that isn't true.

## Rules

- Every claim about a value, a link or a pointer comes from the trace. If the trace doesn't have it, don't say it.
- Never change the user's file. Try a fix on a copy, and call it a fix only after it passes the failing test.
- If the test passes, say so and stop. Don't invent a bug.
- Doesn't compile: there is no trace. Explain the error and its line from `run.json`.
- Doesn't finish: that is the finding. Use the steps recorded before the timeout.
- Crashes: the last step is the key moment. A step shows the state just before its line runs.
