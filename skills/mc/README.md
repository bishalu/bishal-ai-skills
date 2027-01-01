# /mc

Long agent sessions leave decisions scattered behind them. There's a "pending your call" an hour back, a deploy the agent offered to run, and a question it
asked while you were reading something else. Type `/mc` and they come back as multiple-choice questions, with the agent's recommendation first.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../docs/images/mc-dark.svg">
  <img alt="A question about what to do with old data from a retired page. Four answers are offered, and the recommended one, export then delete, is picked." src="../../docs/images/mc-light.svg" width="720">
</picture>

## Try it

1. Install it with `./install.sh mc` from the top of this repo.
2. Work with Claude Code as usual, until it's waiting on you for more than one thing.
3. Type `/mc`. You can add what's on your mind, such as `/mc are we good?`
4. Click an answer, or type your own.

## How I use it

I was fixing the contact form on [my site](https://bishal.ai), and the session had piled up four open decisions. I typed `/mc`, and two of the questions were these:

| It asked | I answered |
|---|---|
| Send one real test message through the preview? | Send one test (Recommended) |
| Merge the fix, which also deploys it? | *Typed:* merge it with the rest of the changes, we want to limit netlify pushes |

The second answer wasn't one of the options, and that's the part I rely on most. What you type overrules the choices, so the agent held the merge.

Permissions get a middle option too. When I retired a page that still had old data behind it, the choices weren't only "delete" and "keep". The first one was
to export the data and then delete it, which is what I picked.

## Good to know

- **It asks for permission by name.** You see which branch, which data and whether it can be undone, and your yes covers only that.
- **It doesn't ask what it can look up.** Anything the code or a sensible default can settle, it settles, and tells you in a line.
- **Four questions at a time.** If there are more, the rest come after you answer.

The whole skill is [one short file](SKILL.md), so it's easy to change.
