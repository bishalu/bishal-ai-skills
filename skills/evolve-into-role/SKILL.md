---
name: evolve-into-role
description: Turn a job link into a tailored resume from the candidate's bullet library, and grow the library with what the posting teaches.
disable-model-invocation: true
argument-hint: <job link> [resume to audit] [plan only] | grow [kind of job]
hooks:
  Stop:
    - hooks:
        - type: command
          command: 'python3 -I "$HOME/.claude/skills/evolve-into-role/check.py" hook'
          timeout: 20
  PreToolUse:
    - matcher: 'Write|Edit|NotebookEdit|Bash|Agent|Task'
      hooks:
        - type: command
          command: 'python3 -I "$HOME/.claude/skills/evolve-into-role/check.py" guard'
          timeout: 10
---

# Evolve into the role

Two things come out of every run: a resume that sounds like someone good at the job in the posting, and a **library** better stocked for the next one. The
question for every line: **would a good one, talking to the person hiring, choose to say this, at this depth?** Work earns a line by impressing that reader; being
in a repo earns nothing.

## Run it

`check.py` in this folder owns the order and the judges. You do the reading, the picking and the writing.

1. `python3 -I check.py start NAME BASE MODE`. NAME is the new resume's file name and BASE the best finished resume for this kind of job, both without
   `.html`.
2. `python3 -I check.py next`. It says what is still owed and how to do that step. Do it, and run `next` again, until every gate is clean.
3. `python3 -I check.py finish`, then write the report it asks for.

| Input | MODE |
|---|---|
| Job link | `resume` |
| Job link + `plan only` | `plan`: the picks and candidates, with nothing written outside the run folder |
| Job link + a resume | `fix`, with NAME that resume |
| `grow` + a kind of job, or nothing | `grow`: stock both libraries, no resume |

**Several at once.** Each Claude session holds its own run, so other jobs can run in other sessions at the same time; `check.py runs` lists them. The library and
`profile.md` are shared: change them with small edits to your own entries, never by writing a whole file back, and leave another run's page, variant and
candidates alone. To pick a run up in another session, `start` it there with the same NAME, BASE and MODE.

Everything about a run is in `resume/runs/NAME/`. [`FILES.md`](FILES.md) says where the rest lives. Independent work, such as fetching several pages, goes out in
parallel; the judges already do.

## What outranks everything

- **The candidate's word** beats any investigation, judge or file, and their latest dated words beat the earlier ones. What they have cleared needs no source.
  Anything they have answered is never asked again.
- **Never weaker.** A line on a finished resume stays as it is, gets stronger, or shifts sideways for the job. Only the candidate cuts it.
- **No invented facts.** Numbers come from a source or the candidate. When a stronger version fits what they already do, write it and ask.
- **Every judge sees every line, and none is told why it is there.** Judges run only through `check.py judge`. When one is wrong, answer it with a quote; when it is
  right, change the line.

A gate that seems wrong is a bug in the skill: say so and fix the skill, never the record.

## When the candidate corrects you

One correction usually holds for every later resume. Fix the page, then **evolve** the place it came from:

| They tell you | It goes in |
|---|---|
| A fact, or a tool they used | `profile.md`, dated, in their words; then the library line it changes |
| Wording that must never print | `profile.md`, dated, and `resume/banned.tsv` when a pattern can catch it |
| Better wording | The library, as a new key in the same "one of" group |
| A line a judge should have killed | That judge's brief in `judges/`, replayed on the line to prove it now fails |
| How to choose, order or phrase | The file in `steps/` it changes, replacing what it contradicts; a check in `engine/` when a script can hold it |

Search this folder and the library for anything that says the opposite, and fix it there too. Done when a fresh run on the same link would get it
right without being told.
