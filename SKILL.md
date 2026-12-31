---
name: bugsplain
description: Makes a short narrated video that explains something, so nobody has to read pages about it. Use when the user asks for a video of the progress, of last night's or an agent's work, of findings, problems and open questions, of a change or a pull request, of a bug and its fix, or of any topic they give. Also use when they ask an agent to keep notes for such a video.
---

# bugsplain

Turns facts into a short video with a voice, slides and captions, made on the user's computer.
`SKILL` below is the folder of this file, and `BUGSPLAIN` is `SKILL/.venv/bin/bugsplain`. Run it from the user's project
folder. The commands print all you need: don't open the stills, the video or other files of this skill.

Once per computer: `bash SKILL/setup.sh`, and `BUGSPLAIN doctor` if something is missing. `setup.sh --no-voice` skips the
350 MB voice model.

## 1. Collect the facts

- **Progress**: `BUGSPLAIN progress`, with `--since "yesterday 18:00"` if the user names a time. It prints every commit, the
  roadmap and the agent's notes, with the counts. Look into a commit with `git show --stat` only if its message isn't
  enough. Run the project's tests if that is quick. If you didn't, say so in the video.
- **A bug in C++ code with a failing test**: follow `SKILL/docs/bugs.md`.
- **Anything else**: use what the user gives you, and the files or pages they name. Ask if the goal isn't clear.

Every number, result and claim needs a source you have read. Use a number only if a command printed it: never count a list
yourself, least of all one you cut with `head` or `-8`. Leave out what you can't back up. Never make problems sound
smaller than they are. Don't put passwords, keys or customer data in a video.

## 2. Write `.bugsplain/<name>/story.yaml`

```yaml
title: Last night
profile: midnight          # or paper, which is light, or a company style
beats:
  - say: "Search is twice as fast, and all tests pass."
    section: What got done # optional, a new heading
    show:                  # `at` is a fraction of the sentence, the first is 0
      - { at: 0, numbers: [["2x", faster search], ["214", tests pass]], source: "commit 3f2a91c" }
  - say: "Login still fails on Safari. I need a decision from you."
    section: Your call
    show:
      - { at: 0, question: "Drop Safari 15?", options: ["Yes, drop it", "No, fix it first"] }
```

One slide per `show`, with quotes around text that has `:`, `?`, `,` or is just yes or no:

- `title: Big words`, with `sub: a line below`
- `points: [one, two]`, at most 6
- `numbers: [["17", commits]]`, at most 4 pairs
- `flow: [first, then, last]`, at most 5 boxes with arrows
- `code: |` with lines that start with `+ ` or `- ` for a change, at most 20
- `question: "What to ask?"`, with `options: [a, b]`, at most 4

`source` goes in the corner of any slide: a commit, a file or a page. Items of a list appear one by one while you speak.

For progress, use this order and skip what is empty: the result in one sentence, what got done, findings, problems, what
isn't done or tested, what comes next, and last the questions only the user can answer, one beat each.

Write for the ear: short sentences, one idea per beat, at most two sentences, no symbols or file paths. Aim for 6 to 10
beats, about a minute. No filler and no praise that isn't true.

## 3. Draw, then render

1. `BUGSPLAIN stills <name>` checks that everything fits. Fix any error or WARNING. Give the user the sheets and wait for
   approval, unless they passed `--yes`.
2. `BUGSPLAIN render <name>`, with `--yes` if they passed it. If you have no tool that shows files in the chat, ask once
   which folder to save videos in, and add `--to FOLDER`.
3. Show the video in the chat if you can, and always give its full path. List the open questions as text too, so the user
   can answer them. Say that you didn't watch the video or listen to it.

To change a video, edit `story.yaml` and do this again. Only the changed beats are made again.

## Options

- `--short`: at most 4 beats, only what matters most.
- `--no-voice`: captions only. `--voice am_michael` (the default is `af_bella`), `--speed 1.0`. `BUGSPLAIN voices` lets the user hear some.
- `--review-stills`: open every sheet yourself, and fix what is confusing before the user sees it.
- `--to FOLDER`: where to save the video. It is remembered for this project.
- `--profile NAME`: a style. `--yes`: don't wait for approval of the stills.

If the user asks what a video costs, run `BUGSPLAIN estimate <name>` with `--window`, `--used` and `--price` if you know
them. Show the table and let them pick options. A new chat is often the biggest saving.

## Notes for a later video

When the user starts long work and wants a video of it later, add a line to `.bugsplain/progress.md` whenever something is
finished, found, broken or needs a decision, while you still know it: the time, `done`, `found`, `problem` or `question`,
what, and the commit or file. A new session knows nothing except these notes and the commits.

## A company style

Write `~/.config/bugsplain/profiles/<company>.yaml`. Keep it out of public repos. Take the colors from what the user gives
you: a brand guide, a slide deck, a picture or hex codes. You may look on the company's public website, but never guess
colors and call them official. Set only what differs:

```yaml
background: "#141720"  # behind everything
panel: "#1D222E"       # cards
text: "#F2F4F8"
code: "#C9D0DE"        # quieter text
group_a: "#7FB2FF"     # dots and subtitles
group_b: "#FFB866"     # arrows
current: "#FFE08A"     # numbers and options: the main brand color
good: "#7EDDA0"
bad: "#FF7A7A"
font: Arial            # has to be installed
logo: logo.png         # PNG or JPEG next to this file
voice: am_michael
speed: 1.0
```

It refuses colors that are hard to read. Then set `profile: <company>` in the story, and show the user one sheet of stills.
