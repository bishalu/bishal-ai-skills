"""What the judges found, and whether each finding has been dealt with.

A finding goes away in one of two ways: its line changes (and the new line is judged), or answers.tsv settles it with
    ID<TAB>declined|asked|kept<TAB>reason<TAB>"words quoted from a source"
An optional finding also takes `noted` and a reason, without a quote. Nothing a judge says is dropped unseen.
No quote argues away a repeated word or a choppy line: that takes a better line, or `tried` once two rewrites have failed their judges.
A quote has to exist where it is said to: `kept` in profile.md (the candidate's words), `declined` in any evidence, ruling, card or posting.
"""
from collections import Counter
from dataclasses import dataclass

from page import LINE_ROLES, base_body, body, bullets, changed_lines, judged_lines, parts, words
from state import RESUME, SKILL, digest, flat, read

PASS = {"hirer": "wins", "interrogator": "stands", "vagueness": "clear", "clarity": "plain", "brevity": "fits", "facts": "backed", "cold": "keep"}
READERS = 3
REWRITES = 2
# A line that stood on the base resume stays unless the candidate cuts it, so these judges cannot take it off by taste. A `trim` is no matter
# of taste: it keeps every fact, so it is used or answered.
TASTE = ("hirer", "brevity", "significance", "cold")


@dataclass
class Finding:
    who: str
    line: str
    verdict: str
    why: str
    fix: str = ""
    hard: bool = False  # only the candidate's own words can settle it
    standing: bool = False
    asks: bool = False  # it wants a fact: waived only once the notes have been searched for it
    optional: bool = False  # `noted` and a reason settle it
    rewrite: str = ""  # the line to write better: only `tried`, or the candidate's approval of its words, settles it

    @property
    def id(self):
        return digest(f"{self.who}|{self.line}|{self.verdict}|{self.why}")[:6]

    def __str__(self):
        fix = f" -> {self.fix}" if self.fix else ""
        return f'{self.id} {self.who}: {self.verdict}: {self.why}{fix}' + (f'  ["{self.line[:70]}"]' if self.line else "")


def evidence_key():
    """Changes when the candidate or a source has said something new."""
    return digest("".join(read(p) for p in (RESUME / "profile.md", *sorted((RESUME / "evidence").glob("*.md")))))


def brief_key(role):
    return digest(read(SKILL / "judges" / f"{role}.md"))


def verdicts(run, scope):
    """{(role, line): verdict} from the saved sessions; the latest ruling on the same words stands. A line that came through the gates as a
    candidate, or as a version of the summary, keeps those verdicts on the page."""
    if scope == "page":
        return {**verdicts(run, "candidates"), **verdicts(run, "summary"), **verdicts(run, "saved page")}
    found, evidence = {}, evidence_key()
    for role in LINE_ROLES:
        for session in run.raw(role, scope.removeprefix("saved ")):
            if session.get("brief") != brief_key(role):
                continue  # its brief has changed since: ask again
            for v in session["result"]["verdicts"]:
                if role == "facts" and v["verdict"] != PASS[role] and session.get("key") != evidence:
                    continue  # it lacked evidence, and there is new evidence: ask again
                found[role, session["lines"][v["line"] - 1]] = v
    return found


def replaced(run):
    """The changed lines, without the summary: that one is written anew for each job and readers choose it."""
    summaries = parts(body(run))["Summary"]
    return [(old, new) for old, new in changed_lines(run)[0] if new not in summaries] if run.base else []


def lost_facts(run):
    """{(old, new): the facts the new line dropped}. The first answer stands."""
    found = {}
    for session in run.raw("lost"):
        for n, pair in enumerate(session["pairs"], 1):
            found.setdefault(tuple(pair), [x["fact"] for x in session["result"]["lost"] if x["pair"] == n])
    return found


def work_lines(run):
    return [line for kind, line in judged_lines(body(run)) if kind != "skill"]


def junior_phrases(run):
    """{line: the routine steps it tells as achievements}. The first answer stands."""
    found = {}
    for session in run.raw("junior"):
        if session["brief"] == brief_key("junior"):
            for n, line in enumerate(session["lines"], 1):
                found.setdefault(line, [x for x in session["result"]["phrases"] if x["line"] == n and x["who"] == "anyone"])
    return found


def lookups(run):
    """{finding ID: what the notes say}. known, ruled or unknown."""
    return {q: a for session in run.raw("lookup") for q, a in zip(session["questions"], session["result"]["answers"], strict=True)}


def looked_up(run, found):
    """A question the notes can answer is no longer waived: the answer goes on the page, or the finding gets one."""
    given = lookups(run)
    for f in found:
        if f.asks and given.get(f.id, {}).get("status") == "known":
            f.standing, f.fix = False, f"{given[f.id]['answer']} ({given[f.id]['source']})"
    return found


def votes(run, judge):
    """{line, or (old, new): how many of the three readers voted for it}. The first count stands: no rerolls."""
    found = {}
    for session in run.raw(judge):
        for *line, count in session["result"]["votes"]:
            found.setdefault(line[0] if len(line) == 1 else tuple(line), count)
    return found


def summary_options(run):
    return [x for x in dict.fromkeys([*(r[0] for r in run.rows("summaries.txt")), base_summary(run)]) if x]


def unclear_summaries(run):
    """The new versions a first reader had to read twice: readers never choose between those, because they reward detail over plainness."""
    given = verdicts(run, "summary")
    found = [(x, given["clarity", x]) for x in summary_options(run) if x != base_summary(run) and ("clarity", x) in given]
    return [Finding("clarity", x, v["verdict"], v["reason"], v["fix"]) for x, v in found if v["verdict"] != PASS["clarity"]]


def summary_votes(run):
    """{summary: votes} over every session that chose among the versions now in summaries.txt: running it again adds readers and drops none."""
    found, options = {}, set(summary_options(run))
    for session in run.raw("summary"):
        if {line for line, _ in session["result"]["votes"]} != options:
            continue
        for line, count in session["result"]["votes"]:
            found[line] = found.get(line, 0) + count
    return found


def standing(run):
    """Lines kept word for word from the base resume, and rewordings that readers did not find weaker."""
    if not run.base:
        return set()
    better = {pair[1] for pair, n in votes(run, "compare").items() if n * 2 > READERS and pair in changed_lines(run)[0]}
    return {line for _, line in judged_lines(base_body(run))} | better


def page_findings(run):
    page, stands = body(run), standing(run)
    base = {line for _, line in judged_lines(base_body(run))}
    given, found = verdicts(run, "page"), []
    for kind, line in judged_lines(page):
        for role in LINE_ROLES:
            v = given.get((role, line))
            if v and v["verdict"] != PASS[role]:
                # Whether a new wording beats the old one says nothing about whether the hirer wants it, so there only base lines stand.
                kept = line in (base if role == "hirer" else stands)
                hard = role == "facts" or (role == "hirer" and kind != "skill")
                # On a line that already stood, a judge who wants a fact nobody has written down is asking the candidate, not Claude.
                wish = role in ("interrogator", "vagueness") and "[" in v["fix"]
                found.append(Finding(role, line, v["verdict"], v["reason"], v["fix"], hard, (role in TASTE or wish) and kept and v["verdict"] != "trim",
                                     asks=wish and kept))
    for line, n in votes(run, "significance").items():
        if n * 2 > READERS and line in bullets(page):
            found.append(Finding("significance", line, "too small", f"{n} of {READERS} readers would delete it", hard=True, standing=line in base))
    pairs, dropped = changed_lines(run) if run.base else ([], [])
    for (old, new), n in votes(run, "compare").items():
        if (old, new) in pairs and n * 2 < READERS:
            found.append(Finding("compare", new, "weaker", f'{n} of {READERS} readers liked it as well as "{old}"', "put the old line back, or beat it",
                                 hard=True))
    facts = lost_facts(run)
    found += [Finding("lost", pair[1], "weaker", f"the line it replaced also said: {fact}", "put the fact back", hard=True)
              for pair in replaced(run) for fact in facts.get(pair, [])]
    routine = junior_phrases(run)
    found += [Finding("junior", line, "routine step", f'"{x["phrase"]}" makes the candidate look junior', x["fix"], hard=line not in base)
              for line in work_lines(run) for x in routine.get(line, [])]
    return looked_up(run, found) + [Finding("dropped", line, "gone", "it stood on the base resume and nothing replaced it") for line in dropped]


def cold_findings(run):
    page, stands, found = body(run), standing(run), []
    present = {line for _, line in judged_lines(page)}
    for number, session in enumerate(run.raw("cold"), 1):
        for f in session["result"]["findings"]:
            line = session["lines"][f["line"] - 1] if f["line"] else ""
            if f["verdict"] != PASS["cold"] and (not line or line in present):
                found.append(Finding(f"cold-{number}", line, f["verdict"], f["reason"], f["fix"],
                                     standing=line in stands and ("[" in f["fix"] or f["verdict"] in ("cut or shrink", "table stakes")),
                                     asks=line in stands and "[" in f["fix"]))
    return looked_up(run, found)


def last_findings(run, judge, key):
    """What every master, variety or format session on the page as it is now has asked for: judging again never clears a finding."""
    sessions = [s for s in run.raw(judge) if s["key"] == key]
    if not sessions:
        return None
    lines = [line for _, line in judged_lines(body(run))] if judge == "variety" else []
    return [Finding(judge, "", "owed" if f["required"] else "optional", f["what"], f["fix"], optional=not f["required"],
                    rewrite=lines[f["line"] - 1] if f["required"] and 1 <= f.get("line", 0) <= len(lines) else "")
            for s in sessions for f in s["result"]["findings"]]


def alike(a, b):
    """Two wordings of one line: at least half the words are shared, in any order, because a rewrite often moves the result to the front."""
    one, two = Counter(flat(a).lower().split()), Counter(flat(b).lower().split())
    return a != b and 2 * (one & two).total() >= 0.5 * (one.total() + two.total())


def failed_rewrites(run, line):
    """Other wordings of this line that a judge turned down after the variety auditor first asked for a better one."""
    asked = [s["at"] for s in run.raw("variety") if s["key"] == words(run) or any(alike(f["fix"], line) for f in s["result"]["findings"])]
    lost = []
    for role in ("clarity", "hirer", "facts"):
        lost += [(s["at"], s["lines"][v["line"] - 1]) for s in run.raw(role) for v in s["result"]["verdicts"] if v["verdict"] != PASS[role]]
    lost += [(s["at"], new) for s in run.raw("compare") for _, new, n in s["result"]["votes"] if n * 2 < READERS]
    for s in run.raw("summary"):
        given = dict(s["result"]["votes"])
        lost += [(s["at"], x) for x, n in given.items() if n < given.get(line, 0)]
    return list(dict.fromkeys(x for at, x in lost if asked and at > min(asked) and alike(x, line)))


def answers(run):
    return {row[0]: (row + ["", "", ""])[1:4] for row in run.rows("answers.tsv")}


def sources(run):
    """Where a quote may come from. Not rulings.txt or the voice card: Claude writes those during the run."""
    cards = [read(p) for p in (*sorted(SKILL.glob("*.md")), *sorted((SKILL / "judges").glob("*.md")))]
    notes = [read(p) for p in sorted((RESUME / "evidence").glob("*.md"))]
    said = [v["reason"] for session in (*run.raw("hirer"), *run.raw("interrogator")) for v in session["result"]["verdicts"]]
    return flat("\n".join([read(RESUME / "profile.md"), read(RESUME / "content.md"), read(RESUME / "skill-library.md"),
                           run.text("posting.txt"), run.text("bar.md"), *cards, *notes, *said]))


def open_problems(run, found):
    """One problem for each finding that nothing settles."""
    given, everything = answers(run), sources(run) if found else ""
    theirs = flat(read(RESUME / "profile.md"))
    problems = []
    for f in found:
        if f.standing:
            continue
        action, reason, quote = given.get(f.id, ("", "", ""))
        quote = flat(quote.strip('"\u201c\u201d'))
        if action == "noted" and f.optional and len(reason) > 8:
            continue
        if f.rewrite:
            tried = failed_rewrites(run, f.rewrite)
            approved = action == "kept" and len(quote) >= 12 and quote in theirs and quote in flat(f.rewrite)
            if approved or (action == "tried" and len(reason) > 8 and len(tried) >= REWRITES):
                continue
            problems.append(f"{f}\n    write a better line. {len(tried)} of {REWRITES} rewrites have failed a judge so far; at {REWRITES}, answer `tried` with what went wrong")
            continue
        if not action:
            ask = ("do it, or answer `noted` with why not" if f.optional else
                   "change the line, or answer `kept` with the candidate's words" if f.hard else "fix it, or answer it")
            problems.append(f"{f}\n    {ask}")
        elif action == "kept" or (action == "declined" and not f.hard):
            pool = theirs if action == "kept" else everything
            if len(quote) < 12 or quote not in pool or quote in flat(f.why):
                problems.append(f"{f.id}: the quote in answers.tsv is not in {'profile.md' if action == 'kept' else 'any source'}: \"{quote[:60]}\"")
        elif action != "asked" or f.hard or f.who == "dropped" or not reason.endswith("?"):
            problems.append(f"{f.id}: `{action}` does not settle this one ({'only the candidate can' if f.hard else 'a question ends in ?'})")
    return problems


def candidates(run):
    """[(key, topic, line, killer or None, findings)] for candidates.tsv, in the order the gates run."""
    given, out = verdicts(run, "candidates"), []
    for row in run.rows("candidates.tsv"):
        key, topic, line = (row + ["", ""])[:3]
        found, waiting = [], None
        for role in LINE_ROLES:
            v = given.get((role, line))
            if v is None:
                waiting = role
                break
            if v["verdict"] != PASS[role]:
                found.append(Finding(role, line, v["verdict"], v["reason"], v["fix"], hard=role == "facts" and v["verdict"] == "contradicted"))
                if role == "hirer":
                    break
        out.append((key, topic, line, waiting, found))
    return out


def killed(found):
    return any(f.who == "hirer" for f in found)


def base_summary(run):
    return (parts(base_body(run))["Summary"] or [""])[0] if run.base else ""
