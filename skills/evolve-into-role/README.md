# /evolve-into-role

Give it a link to a job posting, and it builds a resume for that job out of bullets you've already written and can defend. Each run also adds to your bullet
library, so the next resume starts from a better place.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../docs/images/evolve-dark.svg">
  <img alt="A job posting and your bullet library go in. Six judges read every line. A tailored resume comes out, and new bullets go back into the library." src="../../docs/images/evolve-light.svg" width="860">
</picture>

## Try it

1. Install it with `./install.sh evolve-into-role` from the top of this repo.
2. Make a private project with a `resume/` folder. [FILES.md](FILES.md) lists what goes in it: your bullets, your facts, your skills, and a `make.sh` that builds
   the page. The page builder isn't included, so bring your own.
3. Start with a plan, which changes nothing outside its own folder:

   ```text
   /evolve-into-role https://example.com/jobs/123 plan only
   ```

4. Read which bullets it picked and where it found a gap. Then run it again without `plan only`.

| You type | You get |
|---|---|
| `/evolve-into-role LINK` | A new resume for that posting |
| `/evolve-into-role LINK plan only` | The picks and the gaps, with no resume |
| `/evolve-into-role LINK RESUME` | That resume, checked and improved for the posting |
| `/evolve-into-role grow` | A better library, with no posting |

## How I use it

I start from the last resume I was happy with, so most of the page is already settled. In one run, 9 of its 13 bullets stayed word for word, and the work went
into the summary, the skills and the few lines that this employer would care about.

Then the judges read it. Six of them see every line, each in a clean session with one question, such as whether the person hiring would care or whether a fact
has a source. That run started 180 judge sessions over 33 minutes, so I let it work and come back for the questions.

The judges don't get the last word. One finding in that run went against something I'd already settled, that product names stay out of the
summary. The agent turned it down and quoted my own words as the reason.

## Good to know

- **It won't make up a number.** A stronger line that needs a fact you haven't given comes back to you as a question.
- **Correct it once.** When you say "never call it that", the rule goes into your files, and a script checks it on every later resume.
- **Run several at once.** Open a session for each posting. They share the library and keep everything else apart.
- **Keep the folder private.** It holds your whole work history, and the list of things your resume must never say.

[SKILL.md](SKILL.md) has the rules it works by, and [steps/](steps/) has the eleven steps.
