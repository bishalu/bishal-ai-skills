# bishal-ai-skills

These are the Claude Code skills I wrote myself and trust in my own work. New ones start in
[rnd-skills](https://github.com/bishalu/rnd-skills) and move here once I'm confident in them. Pick one and follow its tutorial, which shows how I use it.

| Skill and tutorial | You give it | You get |
|---|---|---|
| [`/mc`](skills/mc/README.md) | A long conversation with decisions buried in it | Multiple-choice questions you answer by clicking |
| [`/evolve-into-role`](skills/evolve-into-role/README.md) | A link to a job posting | A resume tailored to it, and a better bullet library for the next one |
| [`/chat-to-blog`](skills/chat-to-blog/README.md) | One of your agent chats | A technical article in your voice, with figures that move |

## Install

```sh
git clone https://github.com/bishalu/bishal-ai-skills.git
cd bishal-ai-skills
./install.sh            # every skill, or name the ones you want: ./install.sh mc
```

This links each skill into `~/.claude/skills`, so a `git pull` updates it. It never replaces a skill you already have, and `./install.sh --remove`
takes away only its own links.

## How the two big ones stay on track

An agent that can read a whole list of steps will sometimes jump ahead, and it won't always tell you. So `/evolve-into-role` and `/chat-to-blog` never show it the
list. A script keeps the order and gives the agent one step at a time.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/steps-dark.svg">
  <img alt="The script gives the agent one step. The agent's work goes to a judge in a clean session, and the verdict goes back to the script." src="docs/images/steps-light.svg" width="860">
</picture>

- **The script reads the files to see what's done.** An agent that says "finished" still gets the next step until the files show it.
- **The judges start clean.** The script opens each one in a new session with fixed instructions, so the agent can't explain a weak line before it's read.
- **Hooks catch shortcuts.** One sends the agent back if it stops early. Another refuses commands that would edit a verdict.
- **You have the last word.** When you overrule a judge, your words go on record as the answer.

## What each one needs

`/mc` works anywhere in Claude Code.

`/evolve-into-role` works in a project with a `resume/` folder that holds your facts, your bullets and a script that builds the page.
[FILES.md](skills/evolve-into-role/FILES.md) describes each file. Keep that folder private. It includes `banned.tsv`, the list of things your resume must
never say.

`/chat-to-blog` needs a Mac with Google Chrome, and the `unslop` skill, which [curated-skills](https://github.com/bishalu/curated-skills) installs.
Its [voice](skills/chat-to-blog/voice.md) and [look](skills/chat-to-blog/look.md) files describe what I like, so put your own preferences there. The
`publish` command only knows how to add an article to my site, [bishal.ai](https://bishal.ai).

The judges in both run on your own Claude plan.

## Tests

The tests break the rules on purpose, such as leaving out a judge's verdict or drawing a label over a box, and check that each fault is caught. They use a
stand-in for Claude, so they cost nothing to run. [AGENTS.md](AGENTS.md) has the commands.

## The other two repos

- [curated-skills](https://github.com/bishalu/curated-skills) is my everyday setup, made from other people's skill collections.
- [rnd-skills](https://github.com/bishalu/rnd-skills) holds the skills I'm still trying out. The ones that prove themselves move here.

[MIT license](LICENSE), with other people's parts credited in [NOTICE.md](NOTICE.md).
