---
name: chat-to-blog
description: Turn one agent chat into a technical blog post in your voice, with a script that owns the steps and blind readers that judge the draft.
disable-model-invocation: true
argument-hint: <session ID, chat file or "this"> <article-name>
hooks:
  Stop:
    - hooks:
        - type: command
          command: 'python3 -I "$HOME/.claude/skills/chat-to-blog/check.py" hook'
          timeout: 30
  PreToolUse:
    - matcher: 'Write|Edit|NotebookEdit|Bash|Agent|Task'
      hooks:
        - type: command
          command: 'python3 -I "$HOME/.claude/skills/chat-to-blog/check.py" guard'
          timeout: 10
---

# Chat to blog

One chat goes in, and one article comes out that engineers can use on their own work. `check.py` in this folder owns the order, the limits and the judges. You
read, write and draw. The author picks the title and the ending, agrees to the headings and has the last word on everything.

## Run it

1. `python3 -I check.py start CHAT NAME`, from your project's folder and with the full path to `check.py`, with `this` as CHAT for the conversation you are in.
2. `python3 -I check.py next` says which step the article is on, what it still owes and how to do it. Do that and run `next` again.
3. When every gate is clean the page is open in front of the author. Wait for what they say.
4. When they ask for it on bishal.ai, `python3 -I check.py publish -h`. It writes into a checkout of the site and leaves the commit to them.

Give the judges a tool timeout of 10 minutes; they already run side by side. Articles live in the `writing` folder of the project
where you first ran `start`, one folder each. `~/.claude/chat-to-blog-folder` remembers it: change the path there to move them.

## What outranks everything

- **The author's word**, the latest first, over any judge, guide or file. A judge that is wrong gets an answer with a source.
- **[`voice.md`](voice.md)**, over the `unslop` rules, over [`sentry/blog-writing-guide.md`](sentry/blog-writing-guide.md), which is the standard for everything else.
- **[`look.md`](look.md)**, for figures, tables, color, layout and motion, over any design skill.
- **The chat.** What it answers is not asked again, and what it doesn't show is not claimed.

A gate that seems wrong is a bug in this skill: say so and fix the skill, never the record in `.run/`.

## When the author corrects you

Make the change, run `next` until it is clean, and show them the page. Then put the lesson where the next article will meet it:

| They tell you | It goes in |
|---|---|
| Something a script can count | a limit in `engine/rules.py`, and a fault in `tests/test_rules.py` that proves it is caught |
| How it should sound | `voice.md`, dated, in their words; and the line itself in `tests/lines.tsv` |
| How it should look or move | `look.md`, dated, in their words; then `engine/figures.css` or `engine/kit.js`, so that every figure has it |
| Something a judge should have caught | that brief in `briefs/`, then `python3 -I tests/replay.py` |
| How the work should go | the page in `steps/` |
