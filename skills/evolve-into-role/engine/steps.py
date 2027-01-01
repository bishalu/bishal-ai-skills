"""The order of a run. Each step has a gate; the first gate that is not clean is where the run stands."""
import datetime
import re

from checks import build_problems, card, library, library_problems, shape_problems, variant
from findings import (
    answers,
    base_summary,
    candidates,
    cold_findings,
    junior_phrases,
    killed,
    last_findings,
    lookups,
    lost_facts,
    open_problems,
    page_findings,
    replaced,
    summary_votes,
    verdicts,
    votes,
    work_lines,
)
from judges import master_key, page_key
from page import base_body, body, bullets, changed_lines, judged_lines, parts, roles_for, words
from state import RESUME, SKILL, flat, read


def topics(run):
    values = re.search(r"^## Values\n(.*?)(?=^## |\Z)", run.text("voice-card.md"), re.S | re.M)
    return [[c.strip() for c in m.split("|")] for m in re.findall(r"^\d+\. (.+)$", values[1], re.M)] if values else []


def gather(run):
    job = run.posting()
    problems = [f"posting.txt: no `{f}:` line at the top" for f in ("title", "url", "fetched", "status", "candidate", "card") if f not in job]
    if len(job["text"].split()) < 80:
        problems.append("posting.txt: after a blank line, the posting word for word")
    elif flat(job.get("title", "?")).lower() not in flat(job["text"]).lower():
        problems.append("posting.txt: the title is not in the posting's own text")
    limits = card(job.get("card", ""))
    if not limits:
        problems.append(f"LENGTH.md has no row for the card \"{job.get('card', '')}\"")
    elif datetime.date.fromisoformat(limits["looked up"]) < datetime.date.today() - datetime.timedelta(days=365):
        problems.append(f"LENGTH.md: the {job['card']} card is over a year old, look it up again")
    return problems + [f"{f} is empty" for f in ("names-list.txt", "rulings.txt") if not run.text(f).strip()]


def voice(run):
    text = run.text("voice-card.md")
    problems = [f"voice-card.md: no `## {h}` section" for h in ("Reader", "Values", "Language", "Depth", "Junior tells", "Level")
                if not re.search(rf"^## {h}\n+\S", text, re.M)]
    ranked, posting = topics(run), flat(run.posting()["text"]).lower()
    if not 5 <= len(ranked) <= 7:
        problems.append(f"voice-card.md: {len(ranked)} values, want five to seven as `1. topic | \"words from the posting\"`")
    for topic, *why in ranked:
        quote = flat(why[0].strip('"\u201c\u201d')).lower() if why else ""
        if not quote.startswith("judgment:") and (len(quote) < 8 or quote not in posting):
            problems.append(f'voice-card.md: "{topic}" is not tied to words in the posting (or `judgment: why`)')
    return problems + ([] if run.raw("bar") else ["No bar yet: `check.py judge bar`"])


def curate(run):
    rows, stock = run.rows("picks.tsv"), library()
    problems = [f'picks.tsv: no row for "{t[0]}"' for t in topics(run) if t[0] not in {r[0] for r in rows}]
    groups = {}
    for topic, match, keys, *_ in (r + ["", ""] for r in rows):
        chosen = [k.strip() for k in keys.split(",") if k.strip() and k.strip() != "none"]
        if match not in ("strong", "thin", "none") or (match == "strong" and not chosen):
            problems.append(f'picks.tsv: "{topic}" needs strong, thin or none, and strong needs a key')
        for key in chosen:
            tag = stock.get(key)
            if not tag or not tag.get("status", "").startswith("ready"):
                problems.append(f"picks.tsv: {key} is {'not in the library' if not tag else tag.get('status')}, so it cannot be picked")
            elif group := tag.get("one of"):
                groups.setdefault(group, set()).add(key)
    problems += [f"picks.tsv: {', '.join(sorted(k))} tell the same story ({g}): pick one" for g, k in groups.items() if len(k) > 1]
    keywords = run.rows("keywords.tsv")
    if len(keywords) < 2 or keywords[0][0] != "keyword" or keywords[0][-2:] != ["library", "page"]:
        problems.append("keywords.tsv: header `keyword, posting, ..., library, page`, then a row for each keyword")
    problems += [f'keywords.tsv: "{r[0]}" has no answer under library' for r in keywords[1:]
                 if len(r) != len(keywords[0]) or not re.match(r"ready|ask|never|missing", r[-2])]
    return problems + ([] if run.raw("skills") else ["No skills section from the hirer yet: `check.py judge skills`"])


def generate(run):
    offered = {row[1] for row in run.rows("candidates.tsv") if len(row) > 2}
    if run.mode == "grow":
        return [] if run.rows("candidates.tsv") else ["candidates.tsv: key, topic, line for each new bullet"]
    return [f'"{r[0]}" is {r[1]}: a candidate in candidates.tsv, or the gap in the fourth column of picks.tsv'
            for r in run.rows("picks.tsv") if r[1] in ("thin", "none") and r[0] not in offered and not (r + [""] * 4)[3]]


def audit(run):
    stock, problems = library(), []
    for key, _, line, waiting, found in candidates(run):
        if killed(found):
            if stock.get(key, {}).get("status", "").startswith("ready"):
                problems.append(f"{key} was killed by the hirer: delete it, or `status: retired, <reason>` if a finished resume still uses it")
            continue
        if waiting:
            problems.append(f"{key}: not judged by the {waiting} yet (`check.py judge candidates`)")
            continue
        problems += open_problems(run, found)
        if run.mode != "plan" and key not in stock:
            problems.append(f'{key} passed and is not in the library: "{line[:60]}"')
    return problems + ([] if run.mode == "plan" else library_problems(run))


def build(run):
    if not variant(run.name) or not body(run):
        return [f"No `## variant {run.name}` in content.md, or no page: write it, then ./make.sh"]
    problems = build_problems(run) + shape_problems(run)
    if f"{run.name}.html" not in read(RESUME / "audit.mjs"):
        problems.append(f"{run.name}.html is not in the list in audit.mjs")
    count = summary_votes(run)
    summary = (parts(body(run))["Summary"] or [""])[0]
    if summary != base_summary(run) and (summary not in count or count[summary] < max(count.values())):
        problems.append("The summary was not the readers' choice: three versions or more in summaries.txt, then `check.py judge summary`")
    return problems


def judge(run):
    page, given = body(run), verdicts(run, "page")
    owed = [f'Not judged by {role}: "{line[:70]}"' for kind, line in judged_lines(page) for role in roles_for(kind) if (role, line) not in given]
    owed += [f'Not judged for significance: "{x[:70]}"' for x in bullets(page) if x not in votes(run, "significance")]
    owed += [f'Not compared with the line it replaced: "{new[:70]}"' for old, new in changed_lines(run)[0] if (old, new) not in votes(run, "compare")]
    owed += [f'Not checked for lost facts: "{pair[1][:70]}"' for pair in replaced(run) if pair not in lost_facts(run)]
    owed += [f'Not checked for routine steps: "{line[:70]}"' for line in work_lines(run) if line not in junior_phrases(run)]
    found = page_findings(run)
    owed += [f"Not looked up in the notes: {f}" for f in found if f.asks and f.id not in lookups(run)]
    return ([f"{len(owed)} verdicts owed: `check.py judge page`", *owed[:5]] if owed else []) + open_problems(run, found)


def cold(run):
    done, problems = len(run.raw("cold")), open_problems(run, cold_findings(run))
    return problems or ([] if done >= 2 else [f"{done} of 2 cold reviews: `check.py judge cold`"])


def last(run, name, key, about):
    found = last_findings(run, name, key)
    return [f"The {name} auditor has not seen {about}: `check.py judge {name}`"] if found is None else open_problems(run, found)


def master(run):
    return last(run, "master", master_key(run), "the words now on the page and the answers to findings")


def form(run):
    return last(run, "variety", words(run), "the words now on the page") + last(run, "format", page_key(run), "the page as it looks now")


STEPS = {"01-gather": gather, "02-voice-card": voice, "03-curate": curate, "04-generate": generate, "05-audit": audit, "06-build": build,
         "07-judge": judge, "08-cold-review": cold, "09-master": master, "10-format": form}
ORDER = {
    "resume": list(STEPS),
    "plan": ["01-gather", "02-voice-card", "03-curate", "04-generate", "05-audit"],
    "grow": ["01-gather", "02-voice-card", "04-generate", "05-audit"],
    "fix": ["01-gather", "02-voice-card", "06-build", "07-judge", "08-cold-review", "09-master", "10-format"],
}
# The step a judge belongs to: every step before it has to be clean first.
NEEDS = {"bar": "02-voice-card", "skills": "03-curate", "candidates": "05-audit", "summary": "06-build", "page": "07-judge",
         "cold": "08-cold-review", "master": "09-master", "variety": "10-format", "format": "10-format"}


def where(run, before=None):
    """(step, its problems) for the first step that is not clean, or (None, [])."""
    for step in ORDER[run.mode]:
        if step == before:
            break
        if problems := STEPS[step](run):
            return step, problems
    return None, []


def instructions(step):
    return read(SKILL / "steps" / f"{step}.md").strip()


def closing_facts(run):
    """What the last message to the candidate is written from."""
    page = body(run)
    found = page_findings(run) + cold_findings(run) if page else []
    given = answers(run)
    questions = [given[f.id][1] for f in found if given.get(f.id, [""])[0] == "asked"]
    gaps = [f"{r[0]}: {r[3]}" for r in run.rows("picks.tsv") if len(r) > 3 and r[3]]
    kept = [f"{f.who}: {f.line[:80]}" for f in found if f.standing and f.who in ("hirer", "significance")]
    asked = lookups(run)
    wishes = [f"{f.line[:60]}... {asked[f.id]['answer']}" for f in found if f.asks and asked.get(f.id, {}).get("status") == "unknown"]
    gone = [f"{f.line[:80]}: {given[f.id][1]}" for f in found if f.who == "dropped" and f.id in given]
    said_no = [f"{f.who}: {f.why[:90]}: {given[f.id][1]}" for f in found if given.get(f.id, [""])[0] in ("declined", "kept") and f.who != "dropped"]
    new = [f"{key}: {line}" for key, _, line, _, dead in candidates(run) if not killed(dead)]
    rough = last_findings(run, "variety", words(run)) or [] if page else []
    left = [f"{f.why}: {given[f.id][1]}" for f in rough if f.rewrite and f.id in given]
    lists = {"Questions for the candidate": questions, "Facts that would make a line stronger (ask for the best three)": wishes, "Gaps": gaps, "New in the library": new, "Left off from the base resume": gone, "Repeated words and choppy lines still on the page": left, "Findings declined": said_no,
             "Kept by the candidate's rule although readers would cut it": kept}
    dead = sum(killed(x[4]) for x in candidates(run))
    same = [x for x in bullets(page) if x in bullets(base_body(run))]
    return "\n".join([f"{len(bullets(page))} bullets, {len(same)} as on the base resume; {dead} new candidates killed",
                      *(f"\n{title}:\n" + "\n".join(f"- {x}" for x in rows) for title, rows in lists.items() if rows)])
