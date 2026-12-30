---
name: bugsplain
description: Runs broken C++ code with a failing test, records every step of the real run, and makes a short narrated video that shows exactly where it goes wrong, drawn from that recording. Use when asked for a video or a visual explanation of why a piece of code fails a test.
---

# bugsplain

Makes a short narrated video of a bug. Every diagram in it comes from a recorded run.
`SKILL` below is the folder of this file.

## Setup, once per computer

Run `bash SKILL/setup.sh`, then `SKILL/.venv/bin/bugsplain doctor` if something is missing. `setup.sh --no-voice` skips
the 350 MB voice model.

## Options the user can pass

- `--short`: only the bug. Never write or trace a fix, so there is no step 5. At most 4 beats, no fix section.
- `--no-voice`: captions and no narration. Pass it to `render`.
- `--review-stills`: open every sheet yourself in step 7, and fix what is confusing before the user sees it.
- `--to FOLDER`: where to save the video. It is remembered for this project.
- `--yes`: don't wait for approval of the stills.

If the user asks what a video costs, run `BUGSPLAIN estimate <name>` after step 3, with `--window`, `--used` and `--price`
if you know them. Show the table and let them pick the options. A new chat is often the biggest saving.

## Workflow

`BUGSPLAIN` below is `SKILL/.venv/bin/bugsplain`. Run it from the user's project folder. The commands print all you
need. To save the user's tokens, don't open `trace.jsonl`, the stills, the video or the files of this skill.

1. **Ask for what is missing**: the file, a failing input and the expected output. Never guess what the code was meant
   to do.
2. **Read the code before running it.** If it touches files or the network, tell the user and wait for a yes.
3. **Record it**: `BUGSPLAIN trace solution.cpp --test "[1,2,3], 5" --expect "[1,3,2]"`. Commas separate arguments. Use
   `--function` if the file has several. It prints every step with only what changed. Each step is the state just before
   its line runs. For the hidden middle of a long run: `BUGSPLAIN steps <name> 31-60`.
4. **Diagnose**: find the first step where the state goes wrong. Write the step, the line, what the state is and what it
   should be to `.bugsplain/<name>/diagnosis.md`, in a few lines.
5. **Prove the fix**, not with `--short`: write the smallest fix in a new file, then `BUGSPLAIN trace fixed.cpp --fixes <name>`. It uses the
   same test, and is refused if that still fails.
6. **Write `.bugsplain/<name>/story.yaml`**:

   ```yaml
   title: Undo history
   beats:
     - say: "But look where paste points. It skips bold, and goes straight to type."
       section: What goes wrong   # optional, a new heading
       show:                      # `at` is a fraction of the sentence, the first is 0
         - { at: 0, step: 3, highlight: [added] }
         - { at: 0.35, step: 4, highlight: [added], mark_wrong: [n1] }
     - say: "The fix is one line. Point at history itself."
       section: The fix
       show:
         - { at: 0, step: 3, run: fixed }
   ```

   `highlight` and `mark_wrong` take variable names or node ids of that step.
7. **Draw the stills**: `BUGSPLAIN stills <name>`. It checks that no text overlaps. Fix any WARNING. Give the user the
   sheets and wait for approval, unless they passed `--yes`. Without `--review-stills`, look at a sheet yourself only if
   the user reports a problem.
8. **Make the video**: `BUGSPLAIN render <name>`, with `--yes` if the user passed it. If you have no tool that shows
   files in the chat, ask the user once which folder to save videos in, and add `--to FOLDER`. It checks that picture and
   sound match, and prints where the video is. Other options: `--voice am_michael`, `--speed 1.0`.
9. **Hand it over**: show the video in the chat if you can, and always give its full path. Say that you didn't watch it
   or listen to it.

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
- Doesn't compile: there is no trace and no video yet. Explain the error and its line.
- Doesn't finish: that is the finding. Use the steps recorded before the timeout.
- Crashes: the last step is the key moment.
