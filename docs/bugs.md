# A video of a bug

For broken C++ code with a failing test. Every diagram comes from a recorded run. Linked lists can be drawn, arrays not
yet: use slides for those. This replaces step 1 in `SKILL.md`, then go on with step 2 there.

1. **Ask for what is missing**: the file, a failing input and the expected output. Never guess what the code was meant
   to do. Read the code before running it. If it touches files or the network, tell the user and wait for a yes.
2. **Record it**: `BUGSPLAIN trace solution.cpp --test "[1,2,3], 5" --expect "[1,3,2]"`. Commas separate arguments. Use
   `--function` if the file has several. It prints every step with only what changed. Each step is the state just before
   its line runs. For the hidden middle of a long run: `BUGSPLAIN steps <name> 31-60`. Don't open `trace.jsonl`.
3. **Diagnose**: find the first step where the state goes wrong. Write the step, the line, what the state is and what it
   should be to `.bugsplain/<name>/diagnosis.md`, in a few lines.
4. **Prove the fix**, not with `--short`: write the smallest fix in a new file, then
   `BUGSPLAIN trace fixed.cpp --fixes <name>`. It uses the same test, and is refused if that still fails.

In the story, `show` can then point at steps, also mixed with slides:

```yaml
show:
  - { at: 0, step: 3, highlight: [added] }
  - { at: 0.35, step: 4, highlight: [added], mark_wrong: [n1] }
  - { at: 0.7, step: 3, run: fixed }
```

`highlight` and `mark_wrong` take variable names or node ids of that step. Say what is right first, then where it
breaks, then the smallest fix. With `--short`: only the bug, at most 4 beats, no fix.

- Every claim about a value, a link or a pointer comes from the trace. If the trace doesn't have it, don't say it.
- Never change the user's file. Call it a fix only after it passes the failing test.
- If the test passes, say so and stop. Don't invent a bug.
- Doesn't compile: there is no trace. Explain the error and its line with slides.
- Doesn't finish: that is the finding. Use the steps recorded before the timeout.
- Crashes: the last step is the key moment.
