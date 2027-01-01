# Where everything lives

One home for each kind of thing. All paths are in `resume/`.

| Store | Holds | One entry looks like |
|---|---|---|
| `content.md`, `## bullets` | The **bullet library**, every job | `### key`, a tag line, a blank line, the text. Tag: `for` (jobs, with scores), `shows` (topic), `one of` (rival versions), `status`, `audited <date>` |
| `content.md`, the rest | Contact, skills lines, jobs, projects, publications, awards, education, and one `## variant` for each resume | Follow the newest entry of the same kind |
| `skill-library.md` | The **skill repertoire** | One table row: Term, Group, Depth, Proof, For, Status, Opens with (columns below) |
| `profile.md` | The **evidence**: facts, sources, rulings, killed lines | Dated, in the candidate's words. One source row for each bullet key, unless the candidate cleared it: then `cleared <date>` in the bullet's tag is enough |
| `term-pool/` | **Market research**: counts of the terms real postings use. Optional, read only | `unified_counts.csv`, `roles/` |
| `runs/NAME/` | **One application**. You write `posting.txt`, `voice-card.md`, `picks.tsv`, `names-list.txt`, `rulings.txt`, `keywords.tsv`, `candidates.tsv`, `summaries.txt` and `answers.tsv` | The step says what goes in each |
| `runs/NAME/raw/` | The judges' answers as returned, one file per session. Written by `check.py judge` and never edited; `coverage.tsv` and `bar.md` are made from them | |
| `runs/open/` | Which session holds which run, one file for each. Written by `check.py start`, `finish` and `stop` | |
| `banned.tsv` | Banned wording, and why. Private: it lists what the candidate will not say. Start from the example in this folder, which is used until you have your own | `page`, a pattern, the ruling, tab-separated |
| `LENGTH.md`, `FORMAT.md` (this folder) | Length card, format card | |
| `NEW_BULLETS.md` | A reading copy of the library for the candidate. Never edit it as a source | |

`status` for a bullet is `ready`, `ask first`, `held <reason>`, `use <other key>` or `retired, <reason>`. For a skill it is `ready`, `ask: <question>` or
`never: <ruling>`.

`check.py library` tests every entry against this page. Run it after adding to either library.

## The skill repertoire's columns

| Column | Holds |
|---|---|
| Term | The wording for the page, as postings spell it. Acronym beside its long form when people search for both |
| Group | Agents, retrieval, evaluation, models, ML, audio, vision, data stores, backend, frontend, cloud, security, delivery |
| Depth | `daily`, `shipped` (in something that ran), `used` (a project or a test), or `unknown` while an `ask` waits |
| Proof | File or the candidate's dated words |
| For | Kinds of job where a hirer called it `must` or `helps`; must first, marked `(must)` |
| Status | `ready`, `ask: <question>`, or `never: <ruling>` |
| Opens with | The first question an interviewer asks, so the candidate can prepare |

## What the skill expects

A `resume/` folder in the project, holding `content.md`, `profile.md` and `skill-library.md` as above, and a `make.sh` that builds `NAME.html` and
`NAME.pdf` for each variant, then runs `check.py`. The HTML marks the summary `<p class="summary">`, job intros `<p class="job-scope">`, skills lines
`<p class="skill">` and bullets `<li>`; `check.py` reads those. `node audit.mjs NAME` measures the layout and
prints one graded row for each check, such as `  A  page count = 2`. The builder itself is not part of this skill.
