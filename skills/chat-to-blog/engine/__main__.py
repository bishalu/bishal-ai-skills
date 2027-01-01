"""One chat becomes one article, a step at a time. The script owns the order and the judges; Claude reads and writes; the author picks.

  check.py start CHAT NAME          CHAT is a session ID, a file, or `this`. NAME is the article's folder. Reopens it if it exists
  check.py next                     where the article stands: what is owed, and how to do that step
  check.py author titles "WORDS" N  the author picked title N, in their words
  check.py author headings "WORDS"  the author agreed to the headings, in their words
  check.py author endings "WORDS" N the author picked ending N, in their words
  check.py keep                     save the plain draft once it passes every rule and its story holds together
  check.py plain                    go back to it, after a panel preferred it
  check.py judge WHO                story, panel, ending, lines or look, in clean sessions
  check.py findings                 every open finding with its ID
  check.py answer ID "REASON"       why a finding is wrong: facts need [message number] or a file, private needs the author's words
  check.py compare A.md B.md ...    blind readers grade any versions side by side
  check.py show                     open the page for the author
  check.py publish DRAFT.md ...     put a finished article into a checkout of bishal.ai: publish --help. Needs no open article
  check.py close "WORDS"            the article is finished or dropped, in the author's words
  check.py hook | guard             Claude Code hooks
"""
import json
import re
import shutil
import subprocess
import sys

import author
import chat
import hooks
import judges
import publish
import render
import rules
import steps
from state import ACTIVE, FOLDER, SKILL, WRITING, Run, active, digest, say


def start(source, name):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name) or name == SKILL.parent.name:
        raise SystemExit("NAME is lower case words with hyphens")
    run = Run(name)
    if run.dir.exists() and not run.kept("source"):
        raise SystemExit(f"{run.dir} exists and is not one of these articles: pick another name")
    if not run.kept("source"):
        path = chat.locate(source)
        (run.dir / "images").mkdir(parents=True)
        try:
            chat.extract(run, str(path))
        except SystemExit:
            shutil.rmtree(run.dir)  # made two lines up, and still empty
            raise
        shutil.copy(SKILL / "engine" / "example.js", run.dir / "images" / "example.js")
    if not FOLDER.exists():
        FOLDER.parent.mkdir(exist_ok=True)
        FOLDER.write_text(f"{WRITING}\n", encoding="utf-8")
    ACTIVE.write_text(name + "\n", encoding="utf-8")
    say(f"open: {run.dir}\nNow: check.py next")


def show_next(run):
    step, owed = steps.where(run)
    if not step:
        say("Every gate is clean and the author has the page. Wait for what they say.\n\n" + steps.how("after"))
        return
    say(f"{run.name}: step {step}\n\nStill owed:\n" + "\n".join(f"- {o}" for o in owed) + "\n\n" + steps.how(step))


def approve(run, what, words, number=""):
    ready = {"titles": steps.titles, "headings": steps.headings, "endings": steps.ending}[what](run)
    if not steps.waiting(ready):
        raise SystemExit("\n".join(ready) or f"the author has already agreed to these {what}")
    offer = json.loads(run.kept(f"{what}-offer.json"))
    if not author.really(words, offer["at"]):
        raise SystemExit(f"the author has not said \"{words}\" since you offered the {what}. Show them, ask, and give their own words")
    record = {"of": offer["of"], "words": words}
    if what in ("titles", "endings"):
        options = [name for name, _ in steps.offered(run)] if what == "titles" else [text for _, text in rules.under(run.text("endings.md"))]
        if not number.isdigit() or not 1 <= int(number) <= len(options):
            raise SystemExit(f"which one? 1 to {len(options)}")
        record[what.removesuffix("s")] = options[int(number) - 1]
    run.keep(f"{what}.json", json.dumps(record, indent=1))
    say(f"agreed: {record.get('title') or record.get('ending', what)}")


def keep(run):
    owed = steps.draft(run) or [o for o in steps.story(run) if o != steps.KEEP]
    if owed:
        raise SystemExit("NOT READY\n- " + "\n- ".join(owed))
    if run.kept("plain.md"):
        raise SystemExit("the plain draft is already saved")
    run.keep("plain.md", run.text("draft.md"))
    say("saved. Now: check.py next")


def back(run):
    done = [v for v in run.verdicts("panel") if v.get("gate")]
    if not done or done[-1]["won"] * 2 > done[-1]["of"]:
        raise SystemExit("only when the last panel preferred the plain draft")
    (run.dir / "voiced.md").write_text(run.text("draft.md"), encoding="utf-8")
    (run.dir / "draft.md").write_text(run.kept("plain.md"), encoding="utf-8")
    run.keep("plain-stays", "yes\n")
    say("draft.md is the plain draft again, and the voiced one is in voiced.md")


def answer(run, name, reason):
    found = {n: role for n, role, _ in judges.findings(run)}
    if name not in found:
        raise SystemExit(f"no open finding {name}: check.py findings")
    if len(reason.split()) < 4:
        raise SystemExit("say why, in a sentence")
    if found[name] == "facts":
        numbers, files = re.findall(r"\[(\d+)\]", reason), re.findall(r"[\w./-]+\.\w{2,4}\b", reason)
        if not any(f"\n[{n}] " in "\n" + run.text("chat.txt") for n in numbers) and not any((run.dir / f).is_file() for f in files):
            raise SystemExit("a fact is defended with its source: [message number] in chat.txt, or a file in the article's folder")
    if found[name] == "private":
        quote = re.search(r'"([^"]+)"', reason)
        if not quote or not author.really(quote[1]):
            raise SystemExit("only the author can clear this: ask, and give their words in double quotes")
    run.keep("answers.tsv", run.kept("answers.tsv") + f"{name}\t{' '.join(reason.split())}\n")
    say(f"answered {name}")


def judge(run, who):
    step, owed = steps.where(run, before={"story": "6-story", "panel": "7-voice", "ending": "8-ending", "lines": "9-lines", "look": "10-look"}[who])
    if step:
        raise SystemExit(f"step {step} comes first:\n- " + "\n- ".join(owed))
    judges.JUDGES[who](run)


def show(run):
    step, owed = steps.where(run, before="11-show")
    subprocess.run(["open", str(render.preview(run))], check=False)
    if step:
        say(f"opened, but step {step} still owes:\n- " + "\n- ".join(owed))
        return
    run.keep("shown", digest(run.text("draft.md")))
    say("opened. Links with no address yet: " + (", ".join(re.findall(r"\[([^\]]+)\]\((?!https?:|images/|#)[^)]*\)", run.text("draft.md"))) or "none"))


def close(run, words):
    if not author.really(words):
        raise SystemExit("the author has not said that")
    run.keep("closed", words + "\n")
    ACTIVE.unlink()
    say(f"closed: {run.name}")


def main(args):
    command, rest = (args[0], args[1:]) if args else ("", [])
    run = active()
    if command == "start" and len(rest) == 2:
        start(*rest)
    elif command in ("hook", "guard"):
        (hooks.stop if command == "hook" else hooks.guard)(run)
    elif command == "publish":
        publish.main(rest)
    elif not run:
        raise SystemExit(f"no article is open in {WRITING}\n\n{__doc__}")
    elif command == "next":
        show_next(run)
    elif command == "author" and len(rest) in (2, 3) and rest[0] in ("titles", "headings", "endings"):
        approve(run, *rest)
    elif command == "judge" and len(rest) == 1 and rest[0] in judges.JUDGES:
        judge(run, rest[0])
    elif command == "findings":
        say("\n".join(judges.owed(run)) or "none open")
    elif command == "answer" and len(rest) == 2:
        answer(run, *rest)
    elif command == "compare" and len(rest) > 1:
        judges.compare(run, rest)
    elif command in ("keep", "plain", "show") and not rest:
        {"keep": keep, "plain": back, "show": show}[command](run)
    elif command == "close" and len(rest) == 1:
        close(run, rest[0])
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
