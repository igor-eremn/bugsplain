<div align="center">

# bugsplain

**Your AI agent worked all night. Watch what it did in one minute.**

An agent skill that turns commits, notes and open questions into a short narrated video.<br>
Made on your own computer, in your own style.

<img src="docs/media/demo.gif" alt="A bugsplain video: the agent keeps notes, twenty commits become a fifty second video, and it ends with a question for you" width="800">

[Watch it with sound](docs/media/demo.mp4) · [Install](#install) · [Use it](#use-it) · [Your style](#your-style) · [Limits](#limits)

</div>

---

You leave an agent working on your roadmap. In the morning there are 20 commits and a ten page summary.

Ask for a video instead. It tells you **what got done, what it found, what broke, what isn't tested**, and ends with **the
questions only you can answer**.

## Install

You need Python 3.10 or newer, git and [ffmpeg](https://ffmpeg.org) (`brew install ffmpeg` on a Mac).

**Claude Code**

```bash
git clone https://github.com/igor-eremn/bugsplain.git ~/.claude/skills/bugsplain
bash ~/.claude/skills/bugsplain/setup.sh
```

**GitHub Copilot** (not tested yet, please [tell me](https://github.com/igor-eremn/bugsplain/issues) how it goes)

```bash
git clone https://github.com/igor-eremn/bugsplain.git ~/.copilot/skills/bugsplain
bash ~/.copilot/skills/bugsplain/setup.sh
```

Other agents that read `SKILL.md` files: clone it into their skills folder in the same way.

Setup downloads the voice, about 350 MB, once. Want captions only? Use `setup.sh --no-voice`.

## Use it

**In the evening**, add one sentence to your task:

> Work through ROADMAP.md, and use bugsplain to keep notes for a progress video.

**In the morning**, in a new session:

> Make a bugsplain progress video of last night.

The agent shows you the slides first. Once you approve them, you get the video, its subtitles, and the open questions as
text. Write your roadmap as `- [ ] task` and it also counts how far you are.

**It isn't only for nights.** Some other things to ask:

> Make a bugsplain video that explains this pull request to my team.

> Explain how our login works in a bugsplain video, from the code in `src/auth`.

> Make a one minute bugsplain video of this document.

## Why you can trust it

An AI that sums up its own work can get it wrong. In testing, one said "8 commits" when there were 20. So:

- **The tool counts, not the AI.** `bugsplain progress` lists every commit, note and roadmap item, with the totals.
- **Slides name their source**, such as a commit or a file, in the corner.
- **Problems have their own place.** The agent is told to say what broke and what wasn't tested.
- **You see the slides before the video**, and nothing is rendered until you agree.

The tool can't check whether every sentence is true. Read the commit when it matters.

## Your style

<img src="docs/media/styles.png" alt="The same slide in the dark midnight style, the light paper style and a company style with a logo">

`midnight` and `paper` are included. For your company, give the agent a brand guide, a slide deck or color codes:

> Make a bugsplain style for my company from this brand guide.

It writes a small file to `~/.config/bugsplain/profiles/`, which stays on your computer. You only set what differs:

```yaml
background: "#0B1F33"
panel: "#14304D"
current: "#FF9F40"   # the main brand color
group_a: "#FF9F40"
group_b: "#5CC8FF"
logo: acme.png
voice: am_michael
```

Colors that would be hard to read are refused.

## Options

Say these when you ask for a video:

| Option | What it does |
|---|---|
| `--short` | At most 4 sentences, only what matters most |
| `--no-voice` | Captions only |
| `--voice am_michael` | Another voice. `bugsplain voices` lets you hear six of the 28 English ones |
| `--profile paper` | Another style |
| `--to videos` | Where to save the video. It is remembered for the project |
| `--review-stills` | The AI checks every slide itself, which costs more tokens |
| `--yes` | Don't stop to show the slides first |

## What it costs

Voice and pictures are made on your computer, so they use no tokens. The AI only reads the facts and writes a short script.

In five test sessions with Claude Sonnet 5.5, a video added **5,000 to 9,000 tokens** to the chat, took **33 to 58 seconds**
and cost **$0.08 to $0.13** at API prices. Start in a new chat: a long one is reread at every step.

To see an estimate for your own AI, window and prices:

```bash
~/.claude/skills/bugsplain/.venv/bin/bugsplain estimate last-night --window 200000
```

## It started with bugs

Give it C++ code and a failing test. It runs the code, records every step, and draws the video from that recording. The
fix has to pass the same test before it may appear. This needs a compiler, on a Mac `xcode-select --install`.

<img src="docs/media/bug.gif" alt="A video of an undo history that loses an edit, drawn from the recorded run" width="800">

[Watch it with sound](docs/media/bug.mp4)

## How it works

1. The agent collects facts: commits, notes, test results, or the files you name.
2. It writes a short script, `story.yaml`, that picks a slide for every sentence.
3. bugsplain draws the slides and checks that every text fits.
4. You approve them.
5. [Kokoro](https://huggingface.co/hexgrad/Kokoro-82M) speaks the script, and ffmpeg puts it all together.

Change a sentence, and only that part is made again.

## Privacy

No API key, no upload and no telemetry. The internet is only used during setup. Your AI assistant still reads the notes and
code it works with, as it always does.

## Limits

- Tested on a Mac with Claude Code. Linux and other agents are not tested yet. Windows isn't supported.
- English voices only.
- Bug recordings work for C++ and draw linked lists. Anything else gets slides.
- The morning video only knows what the agent wrote down or committed.

## Development

```bash
.venv/bin/python -m pip install -e ".[dev]"
.venv/bin/pytest -n 6
```

## Credits

- Voice: [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) by hexgrad, Apache 2.0, through
  [kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx).
- Pronunciation: [phonemizer](https://github.com/bootphon/phonemizer) and [espeak-ng](https://github.com/espeak-ng/espeak-ng),
  both GPLv3. They are installed as dependencies and aren't part of this repo.
- Drawing: [skia-python](https://github.com/kyamagu/skia-python). Video: [ffmpeg](https://ffmpeg.org).

The code in this repo is [MIT](LICENSE).
