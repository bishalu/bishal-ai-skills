"""A resume run, one step at a time. The script owns the order and the judges; Claude does the reading and the writing.

  check.py start NAME BASE [MODE]   begin or reopen a run on NAME.html. BASE is the best finished resume for this kind of job: no line may
                                    end up weaker than it was there. MODE: resume (default), plan, grow, or fix (NAME already exists)
  check.py next                     where the run stands: what is still owed, and how to do that step
  check.py judge WHO                bar, skills, candidates, summary, page, cold, master, variety or format, in clean sessions
  check.py findings                 every open finding with its ID, to answer in answers.tsv
  check.py finish                   every gate is clean: open the PDF, print the facts for the report, close the run
  check.py stop "WORDS"             the candidate paused or dropped it, in their words
  check.py library                  both libraries follow FILES.md
  check.py runs                     every open run; each Claude session has its own
  check.py name                     this session's run, for make.sh
  check.py                          the build check that make.sh runs
  check.py hook | guard             Claude Code hooks
"""
import datetime
import json
import subprocess
import sys

import hooks
from checks import accept_page, build_problems, library_problems, shape_notes, snapshot
from findings import cold_findings, open_problems, page_findings
from judges import JUDGES, write_views
from state import ACTIVE, MODES, RESUME, Run, active, marker, open_runs, read, release, say
from steps import NEEDS, closing_facts, instructions, where


def report(problems, good):
    if problems:
        raise SystemExit("\n".join(["NOT READY", *(f"- {p}" for p in problems)]))
    say(good)


def start(name, base, mode="resume"):
    if mode not in MODES:
        raise SystemExit(f"mode is one of {', '.join(MODES)}")
    page = RESUME / f"{base}.html"
    if not page.exists():
        raise SystemExit(f"no finished resume named {base}")
    run, before = Run(name), active()
    held = name in {r.name for r in open_runs()}
    run.dir.mkdir(parents=True, exist_ok=True)
    if run.base != base or not run.text("base.html"):
        (run.dir / "base.html").write_text(read(page), encoding="utf-8")
    # Reopening an unfinished run keeps its first baseline, so a change it made to another resume is not forgotten.
    going = held and run.base == base and run.baseline()
    for file, text in (("base", base), ("mode", mode), ("baseline.json", json.dumps(going or snapshot(name), indent=1))):
        (run.dir / file).write_text(text + "\n", encoding="utf-8")
    if before and before.name != name:
        let_go(before)
    if held and not (before and before.name == name):
        say(f"{name} was open in another session, which no longer holds it.")
    release(name)
    ACTIVE.mkdir(exist_ok=True)
    marker().write_text(name + "\n", encoding="utf-8")
    say(f"run started: {name} ({mode}), measured against {base}. Now: check.py next")


def let_go(run):
    """Close a run. Its page may have changed since the other open runs began, and that is not theirs to restore."""
    release(run.name)
    for other in open_runs():
        accept_page(other, run.name)


def show_next(run):
    step, problems = where(run)
    if not step:
        say("Every gate is clean.\n\n" + instructions("11-finish"))
        return
    notes = shape_notes(run) if step in ("06-build", "10-format") and (RESUME / f"{run.name}.html").exists() else []
    say(f"{run.name}: step {step}\n\nStill owed:\n" + "\n".join(f"- {p}" for p in problems)
        + "".join(f"\n- worth a look: {n}" for n in notes) + "\n\n" + instructions(step))


def judge(run, who):
    step, problems = where(run, before=NEEDS[who])
    if step:
        raise SystemExit(f"Step {step} comes first:\n" + "\n".join(f"- {p}" for p in problems))
    JUDGES[who](run)
    write_views(run)


def finish(run):
    step, problems = where(run)
    report(problems, f"READY: {run.name}")
    if run.mode in ("resume", "fix"):
        subprocess.run(["open", str(RESUME / f"{run.name}.pdf")], check=False)
    let_go(run)
    say(closing_facts(run))


def close(run, why):
    with (run.dir / "stopped.txt").open("a", encoding="utf-8") as log:
        log.write(f"{datetime.date.today()}: {why}\n")
    let_go(run)
    say(f"run stopped: {run.name}")


def main(args):
    command, rest = (args[0], args[1:]) if args else ("build", [])
    if command in ("hook", "guard"):
        (hooks.stop if command == "hook" else hooks.guard)()
        return
    run = active()
    if command == "start" and len(rest) in (2, 3):
        start(*rest)
    elif command == "library":
        report(library_problems(), "both libraries follow FILES.md")
    elif command == "runs":
        say("\n".join(f"{r.name}{' (this session)' if run and r.name == run.name else ''}" for r in open_runs()) or "no run open")
    elif command == "name":
        say(run.name if run else "")
    elif not run:
        say("no resume run open in this session, nothing to check")
    elif command == "build":
        report(build_problems(run), f"build check passed: {run.name}")
    elif command == "next":
        show_next(run)
    elif command == "judge" and len(rest) == 1 and rest[0] in JUDGES:
        judge(run, rest[0])
    elif command == "findings":
        say("\n".join(open_problems(run, page_findings(run) + cold_findings(run))) or "none open")
    elif command == "finish":
        finish(run)
    elif command == "stop" and rest:
        close(run, " ".join(rest))
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
