"""The order of an article, and what each step still owes. Nothing stores which step you are on: the files show it."""
import difflib
import json
import re
import time

import judges
import rules
from author import said
from state import SKILL, digest, read

WAITING = "waiting for the author"
KEEP = "the plain draft passes every rule and holds together: save it with check.py keep"


def sections(text):
    parts = re.split(r"^## (.+)$", text, flags=re.M)
    return {parts[i].strip().lower(): parts[i + 1].strip() for i in range(1, len(parts), 2)}


def private(run):
    return re.findall(r"`([^`]+)`", sections(run.text("notes.md")).get("keep out", ""))


def notes(run):
    have, found = sections(run.text("notes.md")), []
    for name, why in (("Who it is for", "one line on the reader and what they are trying to do"), ("The change", "what was true before and after, which is where the article ends"),
                      ("Proof", "a table of claim, number and source"), ("Already published", "what others have written, with links, and what this adds"),
                      ("Keep out", "what must not be printed, with each name in `backticks`")):
        if len(have.get(name.lower(), "").split()) < 4:
            found.append(f"notes.md has no \"## {name}\": {why}")
    rows = [r for r in have.get("proof", "").splitlines() if r.startswith("|") and not rules.RULE_ROW.match(r)][1:]
    if "proof" in have and len(rows) < 4:
        found.append(f"notes.md has {len(rows)} rows of proof, 4 at least")
    found += [f"no source for: {r[:70]}" for r in rows if len(r.strip().strip("|").split("|")) < 3 or not r.strip().strip("|").split("|")[-1].strip()]
    if "already published" in have and "http" not in have["already published"]:
        found.append("notes.md links to nothing already published: search, and say what this article adds")
    return found


def offered(run):
    """[(title, everything under it)] from titles.md."""
    return rules.under(run.text("titles.md"))


def approval(run, what, now):
    """The author's yes to exactly this text. The offer is dated the first time it is ready, and only a later message counts."""
    if json.loads(run.kept(f"{what}.json") or "{}").get("of") == digest(now):
        return []
    if json.loads(run.kept(f"{what}-offer.json") or "{}").get("of") != digest(now):
        run.keep(f"{what}-offer.json", json.dumps({"of": digest(now), "at": time.time()}))
    return [f"{WAITING}: show them {what}.md and end with the question. Then: check.py author {what} \"their words\"" + (" NUMBER" if what in ("titles", "endings") else "")]


def titles(run):
    found, all_of = [], offered(run)
    if not 3 <= len(all_of) <= 5:
        found.append(f"titles.md offers {len(all_of)} titles: three to five, the best first, each under ##")
    for name, under in all_of:
        found += rules.title_problems(name)
        found += [f"\"{name}\" has no {line} line" for line in ("Reader gets:", "Proof:") if line not in under]
    return found or approval(run, "titles", "\n".join(n for n, _ in all_of))


def chosen(run):
    return json.loads(run.kept("titles.json") or "{}").get("title", "")


def agreed(run):
    return rules.headings(run.text("headings.md"))


def headings(run):
    heads, found = agreed(run), []
    if not 5 <= len(heads) <= 9:
        found.append(f"headings.md has {len(heads)} headings under ##: five to nine")
    found += [f"\"{h}\" tells the reader nothing: make it a claim they can use" for h in heads if rules.WEAK_HEADING.match(h) or len(h.split()) < 3]
    if rules.title(run.text("headings.md")) != chosen(run):
        found.append("headings.md should start with the title the author picked, under #")
    return found or approval(run, "headings", "\n".join(heads))


def proof(run):
    found, have = [], sections(run.text("headings.md"))
    for head in agreed(run):
        under = have.get(head.lower(), "")
        for line in ("Proof:", "Doesn't show:"):
            got = re.search(rf"^{line}\s*(.+)$", under, re.M)
            if not got or len(got[1].split()) < 4 or re.search(r"(?i)\b(todo|tbd)\b", got[1]):
                found.append(f"\"{head}\" has no \"{line}\" line in headings.md")
    return found


def draft(run):
    if not run.text("draft.md").strip():
        return ["draft.md is not written"]
    return rules.problems(run.text("draft.md"), run.dir, chosen(run), agreed(run), run.kept("author.txt"), private(run))


def story(run):
    """Settled on the plain draft, before the voice. What is written later is judged with the other lines."""
    if run.kept("plain.md"):
        return []
    return judges.owed(run, "story") or [KEEP]


def voice(run):
    """The voiced version has to beat the plain one in front of readers who don't know which is which."""
    now = run.text("draft.md")
    if digest(now) == digest(run.kept("plain.md")):
        return [] if run.kept("plain-stays") else ["draft.md is still the plain draft: give it a voice, or, after a panel turned the voice down, check.py plain"]
    done = [v for v in run.verdicts("panel") if v.get("gate")]
    if not done:
        return ["no panel has compared the voiced draft with the plain one: check.py judge panel"]
    last = done[-1]
    if difflib.SequenceMatcher(None, last["text"].split(), now.split(), autojunk=False).ratio() < 0.85:
        return ["the draft has changed a lot since the last panel: check.py judge panel"]
    if last["won"] * 2 <= last["of"]:
        return [f"the plain draft beat the voiced one ({last['of'] - last['won']} of {last['of']} readers). Undo what they marked and run check.py judge panel again, or "
                "go back to the plain one with check.py plain:\n    " + "\n    ".join(last["marked"][:10])]
    return []


def ending(run):
    """Three that do the job, one the author picked, and that one at the end of the article."""
    options = rules.under(run.text("endings.md"))
    if found := rules.ending_problems(options):
        return found
    ruled = {v["of"]: v for v in run.verdicts("ending")}
    if any(digest(e) not in ruled for _, e in options):
        return ["nobody has judged these endings: check.py judge ending"]
    if found := [f"\"{name}\": {'; '.join(ruled[digest(e)]['missing'])}. {ruled[digest(e)]['why']}" for name, e in options if ruled[digest(e)]["missing"]]:
        return found
    if found := approval(run, "endings", "\n".join(e for _, e in options)):
        return found
    picked = json.loads(run.kept("endings.json"))["ending"]
    return [] if run.text("draft.md").strip().endswith(picked) else ["draft.md should close with the ending the author picked, word for word"]


def lines(run):
    return judges.owed(run)


def look(run):
    last = [v for v in run.verdicts("look") if v["of"] == judges.page(run)]
    if not last:
        return ["nobody has looked at this version of the page: check.py judge look"]
    return [f"the page, {p['width']}: {p['what']}" for p in last[-1]["problems"]]


def shown(run):
    return [] if run.kept("shown").strip() == digest(run.text("draft.md")) else ["the author has not seen this version: check.py show"]


ORDER = {"1-notes": notes, "2-titles": titles, "3-headings": headings, "4-proof": proof, "5-draft": draft, "6-story": story, "7-voice": voice, "8-ending": ending,
         "9-lines": lines, "10-look": look, "11-show": shown}


def where(run, before=""):
    """(step, what it owes) for the first step that isn't done."""
    for name, step in ORDER.items():
        if name == before:
            break
        if owed := step(run):
            return name, owed
    return "", []


def waiting(owed):
    return bool(owed) and owed[0].startswith(WAITING)


def how(step):
    return read(SKILL / "steps" / f"{step}.md").strip()


def replied(run, what):
    """What the author has said since this was offered."""
    return said(json.loads(run.kept(f"{what}-offer.json") or "{}").get("at", time.time()))
