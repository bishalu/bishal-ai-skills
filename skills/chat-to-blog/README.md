# /chat-to-blog

You solved something with an agent, and the chat holds the whole story: what you tried, what failed and the number that changed your mind. This turns that chat
into an article other engineers can use, in your voice, with figures that move.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../docs/images/blog-dark.svg">
  <img alt="Notes, title, headings, draft, voice, ending and page, in order. You decide the title, the headings and the ending, and read the page at the end." src="../../docs/images/blog-light.svg" width="860">
</picture>

## Try it

1. Install it with `./install.sh chat-to-blog` from the top of this repo. It needs a Mac with Google Chrome, and the `unslop` skill from
   [curated-skills](https://github.com/bishalu/curated-skills).
2. Put your own taste in [voice.md](voice.md) and [look.md](look.md). Mine are in there now, and they're useful as examples.
3. In the chat you want to write about, type this, with a short name for the article:

   ```text
   /chat-to-blog this slow-test-suite
   ```

   For an older chat, use its session ID in place of `this`.
4. Pick a title from the three to five it offers, then agree to the headings. It can't go on until you've answered.
5. Pick one of three endings, and read the page when it opens.

## How I use it

I built this while writing my first article, and that one took 16 drafts. Most of what the skill checks is something I said about one of them. I called a draft
choppy, so now a script counts the words in a sentence. I said there were too many tables, so now there's room for one.

The ending is why you pick and the judges only advise. Blind readers gave one of my endings 8 out of 10, and to me it was flat. So the skill writes three
that differ in kind, throws out any that don't do their job, and leaves the choice to you.

When a page still isn't right, I say what bothers me in plain words. The agent fixes the page, then saves the lesson in `voice.md`, `look.md` or a check, so the
next article starts with it.

## Good to know

- **It only claims what the chat shows.** Every number needs a source, and a judge looks for the ones without it.
- **Private names stay out.** You list them in the notes, and a script searches every draft for them.
- **You're quoted well.** What you typed in the chat is told in clean sentences, never pasted in with its typos.
- **`publish` is for my site.** For yours, take the finished draft and its figures, or change [engine/publish.py](engine/publish.py).

The [sample article](tests/golden/draft.md) shows the shape of a finished one. It's made up, and the tests use it.
