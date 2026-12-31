> **Changed on 2026-12-30.** bugsplain makes videos about anything, above all the progress of long agent work. A bug is one
> kind of video. This replaces "Not in v1: videos about general topics", milestone 4 (arrays and Python) is dropped, and
> profiles now hold a company's colors, font, logo and voice. `SKILL.md` describes how it works today.

# bugsplain: build brief

You are Claude Code, working in a new, empty repo called `bugsplain`. Build what this file describes, one milestone at a time. Save this file as `docs/BRIEF.md`. The public `README.md` comes last, in milestone 6.

## What it is

> Give it broken code and a failing test. Get a short narrated video that shows exactly where it breaks.

`bugsplain` is a Claude Code skill that runs on the user's machine. It runs the code, records what really happened, and turns that recording into a 1080p video with narration, animated diagrams and captions.

**What makes it different:** most explainer-video tools start from a topic and let the model imagine the visuals. Here every diagram comes from a recorded run. If the trace doesn't contain it, the video doesn't show it.

## Ground rules

1. **Never invent program state.** Node links, pointer positions and values come from the trace, not from the narration.
2. **Never change the user's code to make a point.** Work on a copy. The proposed fix must pass the failing test before it appears in a video.
3. **Everything runs locally.** No API keys, no uploads, no telemetry. Setup may download packages and the voice model.
4. **Stills before renders.** Show the user the still frames and wait for approval before a full render, unless they pass `--yes`.
5. **Small scope.** See "Not in v1" and don't add anything from it.

## How to work with me

- Stop at the end of each milestone. Show me what works and how to check it, then wait.
- If a decision here turns out to be wrong, say so and suggest an alternative before you change course.
- Make small commits with clear messages, and write tests along with the code.

## Pipeline

```
code + failing test
      │
      ▼
1. run        compile and run with a timeout, capture the failure
2. trace      record variables and memory at each step      → trace.jsonl
3. diagnose   find the first step where state goes wrong    → diagnosis.md
4. script     narration beats that point at trace steps     → story.yaml
5. voice      one audio clip per beat, measured             → audio/, timing.json
6. stills     one frame per visual state, for approval      → stills/
7. render     draw, encode, add audio                       → out.mp4
```

Each step reads files and writes files, so any step can be run again on its own. Everything for one video goes in `.bugsplain/<name>/`, which is ignored by git.

Claude does steps 3 and 4. Scripts do the rest.

## Repo layout

Users install it by cloning into `~/.claude/skills/bugsplain`, so `SKILL.md` sits at the root.

```
bugsplain/
├── SKILL.md               workflow and writing rules, under 150 lines
├── README.md              public page (milestone 6)
├── LICENSE
├── pyproject.toml
├── setup.sh               safe to run twice
├── bugsplain/
│   ├── cli.py             run, trace, voice, stills, render, doctor
│   ├── runner.py          compile, run, timeout
│   ├── trace/
│   │   ├── schema.py      trace format and validation
│   │   ├── cpp/trace.hpp  C++ tracing header
│   │   └── python.py      Python tracer
│   ├── story.py           loads and validates story.yaml
│   ├── voice.py           Kokoro narration
│   ├── profiles.py        profile loading and inheritance
│   ├── scene/
│   │   ├── engine.py      transitions between states
│   │   ├── layout.py      16:9 and 1:1 layouts
│   │   ├── linked_list.py
│   │   └── array.py
│   └── render.py          frames, ffmpeg, audio
├── profiles/              self.yaml, share.yaml
├── themes/                midnight.yaml, paper.yaml
├── tests/
│   └── fixtures/          broken programs with known failures
└── docs/BRIEF.md
```

## Trace format

One JSON object per line:

```json
{"step": 14, "line": 18, "vars": {"curr": {"ref": "n3"}, "l": 0}, "heap": {"n3": {"val": 3, "next": "n2"}}, "arrays": {"height": [0, 0, 5, 0, 3]}}
```

- `line` is the line number in the **user's original file**.
- Node ids (`n1`, `n2`) are given in the order nodes are first seen, and stay the same for the whole run.
- A null pointer is `null`. A pointer to memory the tracer doesn't know is `{"ref": "invalid"}`. Never follow it.
- Walking a list must handle cycles. Stop on a repeated node.
- Cap a trace at 2,000 steps. Record the cut in the final line instead of failing.

### C++ (first)

Make a copy of the user's file and add calls to macros from `trace.hpp`, for example `BUGSPLAIN_STEP(18, BUGSPLAIN_VAR(prev), BUGSPLAIN_VAR(curr))`. Then compile and run the copy.

- The header keeps a registry of known nodes, so uninitialized pointers show as `invalid` instead of crashing the tracer.
- **Safety check:** removing the trace calls from the copy must give back the original file exactly. If it doesn't, stop with an error.
- Before trusting a trace, confirm that the copy fails the test in the same way as the original.

### Python (second)

Use `sys.settrace` limited to the user's file. No edits to the code are needed.

### When there is no trace

- **Doesn't compile:** make a short video about the compiler error and the line it's on. No diagrams.
- **Infinite loop:** the timeout is the finding. Use the steps recorded before it.
- **Crash:** the last recorded step is the key moment.
- **The test passes:** say so and stop. Don't invent a bug.

Run user code with a 5 second timeout, and tell the user before running anything that touches files or the network.

## Story format

```yaml
title: Reorder a list
profile: self
beats:
  - say: "Your reverse walks the whole list and flips every arrow."
    show:
      - { at: 0.0, step: 3 }
      - { at: 0.5, step: 9, highlight: [prev] }
  - say: "But look at head. It's still on node one, and node one is now the end."
    show:
      - { at: 0.0, step: 11, highlight: [head], mark_wrong: [n1] }
```

`at` is a fraction of the beat's audio length. `step` points at the trace. A story can choose which steps to show and what to highlight, but it can't set values or links. Reject any story that points at a missing step or an unknown name.

To show the fix, trace the fixed version too, and use `run: fixed` with its steps.

## Profiles

A profile sets the purpose, and purpose changes what the video says, not only how it looks.

| | `self` | `share` |
|---|---|---|
| For | reviewing my own mistakes | people who haven't seen the code |
| Length | 60 to 90 s | 30 to 45 s |
| Opens with | the mistake | the broken result |
| Assumes | the viewer wrote the code | nothing |
| Extra | stops before the bug and asks what happens next | none |
| Ends with | a question to answer from memory | the fix |
| Ratio | 16:9 | 1:1, large captions |

```yaml
name: self
purpose: self
length: [60, 90]
voice: { id: af_heart, speed: 0.97, lang: en-us }
theme: midnight
format: { ratio: "16:9", captions: normal }
pause_and_predict: true
pronounce: { nullptr: "null pointer", curr: "current", "O(n)": "O of n" }
```

- `extends: <profile>` inherits everything not set.
- Lookup order: command-line options, `./.bugsplain/profiles/`, `~/.config/bugsplain/profiles/`, then the built-in ones.
- Check profiles before doing any work. Report unknown keys and suggest the closest valid one.
- `pronounce` changes only what is spoken. Captions keep the original text.

## Voice

Kokoro through `kokoro-onnx`. Download the model once to `~/.cache/bugsplain/`:

```bash
BASE=https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0
curl -L -o kokoro-v1.0.onnx "$BASE/kokoro-v1.0.onnx"    # about 325 MB
curl -L -o voices-v1.0.bin "$BASE/voices-v1.0.bin"      # about 28 MB
```

- Make one clip per beat, trim the silence, and measure it. **Audio length drives the visuals**, never the other way round.
- Pause 0.35 s between beats and 0.5 to 0.6 s before a new section. Leave 0.6 s at the start and 1.6 s at the end.
- Even out the volume with ffmpeg `loudnorm=I=-16:TP=-1.5`.
- Cache clips by a hash of text, voice and speed, so changing one sentence remakes one clip.

## Narration rules (put these in SKILL.md)

- Write for the ear. Use short sentences and no symbols: "one, then five", not `1->5`.
- One idea per beat, at most two sentences.
- Say what is right first, then where it breaks, then the smallest fix.
- Point at the screen: "look at head, it's still on node one".
- No intro filler, no jokes about the mistake, no praise that isn't true.

## Visuals

Draw with `skia-python` at 30 fps: 1920x1080 for 16:9 and 1080x1080 for 1:1.

- 16:9: title at the top left, code on the left, diagram on the right, captions at the bottom.
- 1:1: diagram on top, only the relevant code lines below it, large captions at the bottom.
- Code text is at least 23 px. If the function doesn't fit, show the part around the current line.
- Flat colors, no gradients or shadows. Each color keeps one meaning for the whole video.

`midnight` theme:

```yaml
background: "#141720"
panel: "#1D222E"
text: "#F2F4F8"
code: "#C9D0DE"
group_a: "#7FB2FF"
group_b: "#FFB866"
good: "#7EDDA0"
bad: "#FF7A7A"
current: "#FFE08A"
```

`paper` is a light theme with the same keys. Check that text is easy to read in both.

**How animation works:** a state is a dictionary of elements, each with an id, position, color and text. Compare two neighboring states: same id means move and recolor, new id means fade in, missing id means fade out. Transitions take up to 0.65 s with ease in and out, `u*u*(3-2*u)`.

- Store arrows as an angle and a length from their source, so a flipped arrow swings around the node instead of shrinking through it.
- Bend an arrow that would pass through another node.
- Pointer labels must not cover arrows or each other. Try above, then below, then stacked.
- Reuse the previous frame when nothing changed.

**Fonts:** look for Inter, then Helvetica Neue, then Arial for text, and JetBrains Mono, then Menlo, then DejaVu Sans Mono for code. If none is found, fail with a message that says what to install.

## Rendering

- Pipe raw frames to ffmpeg: `libx264 -crf 18 -preset veryfast -pix_fmt yuv420p`.
- Render one file per section, join them with the concat demuxer and `-c copy`, then add the audio with `-c:v copy -c:a aac -movflags +faststart`.
- Write to a temporary name and rename it on success.
- Render only the sections that changed.
- Also write an `.srt` file from the beat timings.

## Commands

```
/bugsplain solution.cpp --test "[1,2,3,4,5]" --expect "[1,5,2,4,3]"
/bugsplain solution.cpp --profile share
/bugsplain solution.cpp --voice am_michael --theme paper
/bugsplain "make the second part slower"      changes the last video
```

`bugsplain doctor` checks Python, ffmpeg, the compiler, the fonts and the voice model, and says how to fix whatever is missing.

If the expected output isn't given, ask for it. Don't guess what the code was meant to do.

## Test fixtures

Both failures were confirmed by running the code.

| Fixture | Bug | Input | Expected | Actual |
|---|---|---|---|---|
| `reorder_list.cpp` | reverses the whole list, then merges it with itself | `1,2,3,4,5` | `1,5,2,4,3` | cycle: `1,5,4,3,2,1,5,4,...` |
| `trap_water.cpp` | moves both pointers on every step | `0,0,5,0,3` | `3` | `0` |

Also add one that doesn't compile, one that never ends, one that reads an uninitialized pointer, and one that is correct.

`reorder_list.cpp`:

```cpp
void reorderList(ListNode* head) {
    ListNode* prev = nullptr;
    ListNode* curr = head;
    while (curr) {
        ListNode* next = curr->next;
        curr->next = prev;
        prev = curr;
        curr = next;
    }
    ListNode dummy;
    ListNode* tail = &dummy;
    ListNode* up = head;
    ListNode* down = prev;
    while (up && down && up != down) {
        tail->next = up;   up = up->next;     tail = tail->next;
        tail->next = down; down = down->next; tail = tail->next;
    }
}
```

`trap_water.cpp`:

```cpp
int trap(vector<int> h) {
    int maxL = 0, maxR = 0, l = 0, r = h.size() - 1, res = 0;
    while (l <= r) {
        maxL = max(maxL, h[l]);
        maxR = max(maxR, h[r]);
        int level = min(maxL, maxR);
        res += max(0, level - h[l]);
        if (l != r) res += max(0, level - h[r]);
        l++;
        r--;
    }
    return res;
}
```

## Milestones

**1. Skeleton and trace.** Layout, `doctor`, the trace format, C++ tracing.
Done when `bugsplain trace` on `reorder_list.cpp` records the cycle, and the safety check catches a changed line.

**2. Stills.** Linked list scene, code panel, `midnight` theme, contact sheets.
Done when I can follow the bug from the stills alone, with no text overlapping.

**3. First video.** Voice, timing, transitions, captions, render.
Done when one command makes a complete video of `reorder_list.cpp`, and audio and video lengths match to within 0.1 s.

**4. Arrays and Python.** Array scene with index pointers, Python tracing.
Done when `trap_water.cpp` and a Python version of it both produce correct videos.

**5. Profiles.** `self` and `share`, inheritance, the 1:1 layout, the `paper` theme, pause and predict.
Done when the same bug gives two clearly different videos.

**6. Ready to publish.** Public README, three example videos, a clean install test, CI for the tests.
Done when a fresh clone works on macOS and Linux by following the README only.

If time runs short, ship after milestone 3 and cut the rest. A small tool that works is better than a large one that almost works.

## Public README (milestone 6)

Keep it to one screen before the details:

1. One sentence saying what it does
2. A GIF of a real video, under 10 MB
3. Install and first command
4. How it works in five lines, stressing that the visuals come from a recorded run
5. Profiles, supported languages, limits
6. Credits and license

Use an ordinary bug for the main demo, such as an undo history that loses entries, so that it makes sense to any developer. No claims about being first or best, and no badges that say nothing.

## Licensing

- Code in this repo: MIT.
- Kokoro's model is Apache 2.0. Credit it.
- The phonemizer behind Kokoro uses espeak-ng, which is GPLv3. Install it as a dependency and don't copy it into this repo. List it in the credits.
- Don't commit the voice model or any font files. Setup downloads the model.

## Not in v1

Music, voice cloning, a web UI, a profile editor, cloud rendering, trees and graphs, other languages, and videos about general topics with no code. Put ideas in GitHub issues instead.

## Start here

Read this file, then reply with:

1. Anything unclear, or that you think is a mistake
2. Your plan for milestone 1 as a short list
3. What you need me to install

Wait for my answer before you write code.
