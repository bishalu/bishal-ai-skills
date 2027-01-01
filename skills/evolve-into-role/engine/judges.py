"""Every judge is a new Claude session that sees a brief from judges/, the files named here, and nothing else.

No command takes free text for a judge, so nobody can tell one why a line is there. Answers are saved as returned.
"""
import json
import random
import re
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from checks import variant
from findings import (
    PASS,
    READERS,
    answers,
    base_summary,
    brief_key,
    candidates,
    cold_findings,
    evidence_key,
    junior_phrases,
    lookups,
    lost_facts,
    open_problems,
    page_findings,
    replaced,
    summary_options,
    summary_votes,
    unclear_summaries,
    verdicts,
    votes,
    work_lines,
)
from page import base_body, body, bullets, changed_lines, judged_lines, plain, roles_for, words
from state import RESUME, SKILL, Schema, digest, read, say

LETTERS = "ABCDEFGHIJ"
REPLY = Schema("claude's answer", structured_output=dict)
SUMMARY_READERS = 7  # three split on five versions: a different one won on another day
VERDICTS = {
    "hirer": ["wins", "routine", "own-mess", "nothing-came", "loses"],
    "interrogator": ["stands", "exposed", "collapses"],
    "vagueness": ["clear", "vague", "machine-written"],
    "clarity": ["plain", "reread"],
    "brevity": ["fits", "trim", "cut"],
    "facts": ["backed", "ask", "contradicted"],
}
COLD = ["keep", "too deep", "too thin", "off voice", "table stakes", "cut or shrink", "page"]
TEXT, NUMBER = {"type": "string"}, {"type": "integer"}


def many(**fields):
    return {"type": "array", "items": {"type": "object", "properties": fields, "required": list(fields)}}


def answer(**fields):
    return {"type": "object", "properties": fields, "required": list(fields)}


def one_of(options):
    return {"type": "string", "enum": options}


def session(prompt, schema, check=lambda result: "", files=None):
    """One answer from one clean session. `files` is a folder it may read; without it the session has no tools."""
    # --safe-mode keeps out CLAUDE.md, hooks, plugins and MCP servers; the empty folder keeps out the project.
    with tempfile.TemporaryDirectory() as empty:
        command = ["claude", "-p", "--safe-mode", "--no-session-persistence", "--model", "opus", "--output-format", "json",
                   "--json-schema", json.dumps(schema), "--tools", "Read,Grep,Glob" if files else ""]
        wrong = ""
        for _ in range(2):
            out = subprocess.run(command, input=prompt, cwd=files or empty, capture_output=True, text=True, timeout=900, check=False)
            if out.returncode:
                wrong = f"claude exited {out.returncode}: {(out.stderr or out.stdout)[-400:]}"
                continue
            reply = REPLY.parse(json.loads(out.stdout))
            result = reply.get("structured_output")
            wrong = f"no structured answer: {str(reply.get('result'))[:300]}" if not isinstance(result, dict) else check(result)
            if not wrong:
                return result
    raise SystemExit(f"a judge failed twice: {wrong}")


def brief(run, role):
    job = run.posting()
    text = read(SKILL / "judges" / f"{role}.md")
    return text.replace("{title}", job["title"]).replace("{level}", job["candidate"])


def section(title, text):
    return f"\n\n# {title}\n\n{text.strip()}" if text.strip() else ""


def material(run, role):
    """What each role is allowed to see beside the lines."""
    job = run.posting()
    seen = {
        "hirer": section("The posting", job["text"]) + section("Your bar, written before you saw any line", run.text("bar.md")),
        "vagueness": section("Names list", run.text("names-list.txt")),
        "brevity": section("Length card", read(SKILL / "LENGTH.md")) + f"\n\nUse the column for: {job['card']}",
        "facts": section("Rulings", run.text("rulings.txt")),
    }
    return seen.get(role, "")


def evidence_folder(target):
    for name in ("profile.md", "skill-library.md"):
        shutil.copy(RESUME / name, target)
    for name in ("evidence", "term-pool"):
        if (RESUME / name).exists():
            shutil.copytree(RESUME / name, Path(target) / name)
    portfolio = Path(target) / "portfolio"
    portfolio.mkdir()
    for path in (RESUME.parent / "docs/wayfinder/claims-audit/research").glob("evidence-*.md"):
        shutil.copy(path, portfolio)


def rule_on(run, role, scope, lines, wanted, extra=""):
    """One role rules on `wanted`, seeing all of `lines` for context. lines: [(kind, line)]."""
    asked = [n for n, (_, line) in enumerate(lines, 1) if line in wanted]
    shown = "\n".join(f"{n}. [{kind}] {line}" + (f" ({len(line.split())} words)" if role == "brevity" else "")
                      for n, (kind, line) in enumerate(lines, 1))
    prompt = (brief(run, role) + material(run, role) + extra + section("The lines", shown)
              + f"\n\nRule on these, once each: {', '.join(map(str, asked))}. Any other line is there for context.")
    schema = answer(verdicts=many(line=NUMBER, verdict=one_of(VERDICTS[role]), reason=TEXT, fix=TEXT, **({"said": TEXT} if role == "clarity" else {})))

    def check(result):
        got = sorted(v["line"] for v in result["verdicts"])
        return "" if got == asked else f"{role} ruled on {got}, not {asked}"

    seen = evidence_key() if role == "facts" else ""
    if role == "facts":
        with tempfile.TemporaryDirectory() as folder:
            evidence_folder(folder)
            result = session(prompt, schema, check, files=folder)
    else:
        result = session(prompt, schema, check)
    run.save(role, scope=scope, brief=brief_key(role), lines=[line for _, line in lines], result=result, **({"key": seen} if seen else {}))
    held = sum(v["verdict"] == PASS[role] for v in result["verdicts"])
    say(f"{role}: {held} of {len(asked)} lines pass")


def readers(run, name, prompts, schema, check):
    with ThreadPoolExecutor(len(prompts)) as pool:
        return list(pool.map(lambda prompt: session(brief(run, name) + "\n\n" + prompt, schema, check), prompts))


def significance(run, lines):
    """Three readers judge the size of the work, in three orders, without the posting."""
    known = votes(run, "significance")
    if all(line in known for line in lines):
        return
    orders = [random.Random(seed).sample(range(len(lines)), len(lines)) for seed in range(READERS)]
    prompts = ["\n".join(f"{n}. {lines[i]}" for n, i in enumerate(order, 1)) for order in orders]
    results = readers(run, "significance", prompts,
                      answer(verdicts=many(line=NUMBER, size=one_of(["significant", "ordinary", "filler"]), reason=TEXT),
                             delete={"type": "array", "items": NUMBER}),
                      lambda r: "" if set(r["delete"]) <= set(range(1, len(lines) + 1)) else "deleted a line that is not there")
    count = [0] * len(lines)
    for order, result in zip(orders, results, strict=True):
        for n in set(result["delete"]):
            count[order[n - 1]] += 1
    run.save("significance", lines=lines, result={"votes": [[x, n] for x, n in zip(lines, count, strict=True)], "readers": results})
    say(f"significance: {sum(n * 2 > READERS for n in count)} of {len(lines)} bullets would be deleted by most readers")


def pick(run, groups, panel=READERS):
    """How many readers chose each option of each group; `same` counts for every option. Also their answers."""
    first = sum(len(s["result"]["readers"]) for s in run.raw("summary"))  # new orders for new readers
    orders = [[random.Random(f"{first + seed}-{g}").sample(range(len(x)), len(x)) for g, x in enumerate(groups)] for seed in range(panel)]
    prompts = ["\n\n".join(f"Group {g}\n" + "\n".join(f"{LETTERS[n]}. {groups[g - 1][i]}" for n, i in enumerate(o))
                           for g, o in enumerate(order, 1)) for order in orders]

    def check(result):
        got = {p["group"]: p["choice"] for p in result["picks"]}
        right = all(got.get(g) in ("same", *LETTERS[:len(x)]) for g, x in enumerate(groups, 1))
        return "" if right and len(result["picks"]) == len(groups) else f"picks do not match the groups: {got}"

    results = readers(run, "compare", prompts, answer(picks=many(group=NUMBER, choice=TEXT, reason=TEXT)), check)
    count = [[0] * len(g) for g in groups]
    for order, result in zip(orders, results, strict=True):
        for p in result["picks"]:
            shown = order[p["group"] - 1]
            for i in range(len(shown)) if p["choice"] == "same" else [shown[LETTERS.index(p["choice"])]]:
                count[p["group"] - 1][i] += 1
    return count, results


def compare(run):
    """Each changed line beside the base line it replaced."""
    known = votes(run, "compare")
    pairs = [p for p in changed_lines(run)[0] if p not in known]
    if not pairs:
        return
    count, results = pick(run, [list(p) for p in pairs])
    run.save("compare", result={"votes": [[old, new, n[1]] for (old, new), n in zip(pairs, count, strict=True)], "readers": results})
    say(f"compare: {sum(n[1] * 2 > READERS for n in count)} of {len(pairs)} changed lines are at least as strong as before")


def lost(run):
    """What each changed line stopped saying. Readers who like the new line better overlook this, so it is asked on its own."""
    pairs = [p for p in replaced(run) if p not in lost_facts(run)]
    if not pairs:
        return
    shown = "\n\n".join(f"Pair {n}\nold: {old}\nnew: {new}" for n, (old, new) in enumerate(pairs, 1))
    result = session(brief(run, "lost") + section("The pairs", shown) + section("The whole new page", plain(body(run))),
                     answer(lost=many(pair=NUMBER, fact=TEXT)),
                     lambda r: "" if all(1 <= x["pair"] <= len(pairs) for x in r["lost"]) else "a loss names no pair")
    run.save("lost", pairs=pairs, result=result)
    say(f"lost: {len(result['lost'])} facts missing from {len(pairs)} changed lines")


def junior(run):
    """Routine steps told as achievements. Asked on its own: a judge with a bigger question never mentions them."""
    lines = [line for line in work_lines(run) if line not in junior_phrases(run)]
    if not lines:
        return
    result = session(brief(run, "junior") + section("The lines", "\n".join(f"{n}. {line}" for n, line in enumerate(lines, 1))),
                     answer(phrases=many(line=NUMBER, phrase=TEXT, who=one_of(["anyone", "specialist", "needed"]), fix=TEXT)),
                     lambda r: "" if all(1 <= x["line"] <= len(lines) for x in r["phrases"]) else "a phrase names no line")
    run.save("junior", brief=brief_key("junior"), lines=lines, result=result)
    say(f"junior: {sum(x['who'] == 'anyone' for x in result['phrases'])} routine steps in {len(lines)} lines")


def judge_summary(run):
    """The versions in summaries.txt, against each other and the base summary."""
    options = summary_options(run)
    if not 4 <= len(options) <= len(LETTERS):
        raise SystemExit(f"summaries.txt needs at least three new versions, one per line, and {len(LETTERS) - 1} at most")
    new = [("summary", x) for x in options if x != base_summary(run)]
    if wanted := [x for _, x in new if ("clarity", x) not in verdicts(run, "summary")]:
        rule_on(run, "clarity", "summary", new, wanted)
    if unclear := open_problems(run, unclear_summaries(run)):
        raise SystemExit("Readers choose only between versions that are plain on one read. Reword or drop:\n" + "\n".join(unclear))
    count, results = pick(run, [options], SUMMARY_READERS)
    run.save("summary", result={"votes": [[x, n] for x, n in zip(options, count[0], strict=True)], "readers": results})
    for x, n in sorted(summary_votes(run).items(), key=lambda row: -row[1]):
        say(f"{n}: {x}")


def judge_bar(run):
    """The hirer's bar, from the posting and the market file, before anyone shows it a line."""
    job = run.posting()
    # The market file sets the candidate's proof beside each concept. The bar is written before anyone sees evidence, so only the counts go.
    rows = [[c.strip() for c in r.strip("|").split("|")] for r in read(RESUME / "term-pool" / "roles" / f"{job.get('market', '')}.md").splitlines()]
    market = "\n".join(f"{r[1]}: {r[3]} of postings" for r in rows if len(r) > 3 and r[0].isdigit())
    result = session(brief(run, "bar") + section("The posting", job["text"]) + section("What similar postings ask for", market),
                     answer(impresses=many(what=TEXT), takes_for_granted=many(what=TEXT), sounds_desperate=many(what=TEXT)))
    run.save("bar", result=result)
    text = "\n\n".join(f"## {k.replace('_', ' ').capitalize()}\n" + "\n".join(f"- {x['what']}" for x in v) for k, v in result.items())
    (run.dir / "bar.md").write_text(text + "\n", encoding="utf-8")
    say(text)


def judge_skills(run):
    """The hirer composes the skills section it would want, from the terms the candidate can print."""
    terms = []
    for row in read(RESUME / "skill-library.md").splitlines():
        cells = [c.strip() for c in row.strip("|").split("|")]
        if len(cells) == 7 and cells[5].startswith("ready"):
            terms.append(f"{cells[0]} ({cells[1]})")
    wanted = "\n".join(" | ".join(r[:-2]) for r in run.rows("keywords.tsv"))
    result = session(brief(run, "skills") + material(run, "hirer") + section("Keywords this job is searched by", wanted)
                     + section("Terms to choose from", "\n".join(terms)),
                     answer(lines=many(label=TEXT, terms={"type": "array", "items": TEXT}), padding={"type": "array", "items": TEXT},
                            missing={"type": "array", "items": TEXT}))
    run.save("skills", result=result)
    say("\n".join(f"{x['label']}: {', '.join(x['terms'])}" for x in result["lines"]) + f"\nmissing: {', '.join(result['missing'])}")


def judge_candidates(run):
    """The hirer first: a line that fails there never reaches the others, who then rule side by side."""
    base = section("The best resume so far for this kind of job. A new line has to beat one of these",
                   "\n".join(bullets(base_body(run))))
    stages = (("hirer",), ("interrogator", "vagueness", "clarity", "brevity", "facts"))
    for stage in stages:
        now = candidates(run)
        given = verdicts(run, "candidates")
        lines = [("candidate", line) for _, _, line, _, _ in now]
        alive = [line for _, _, line, _, found in now if not any(f.who == "hirer" for f in found)]
        jobs = [(role, wanted) for role in stage if (wanted := [x for x in alive if (role, x) not in given])]
        with ThreadPoolExecutor(5) as pool:
            for done in [pool.submit(rule_on, run, role, "candidates", lines, wanted, base if role == "hirer" else "") for role, wanted in jobs]:
                done.result()


def judge_page(run):
    """Every role on every line it has not ruled on, and the two blind panels, all at once."""
    lines, given = judged_lines(body(run)), verdicts(run, "page")
    jobs = []
    for role in VERDICTS:
        if wanted := [line for kind, line in lines if role in roles_for(kind) and (role, line) not in given]:
            size = 5 if role == "facts" else len(wanted)  # it reads files, so it is slow: share the lines out
            jobs += [lambda role=role, some=wanted[i:i + size]: rule_on(run, role, "page", lines, some) for i in range(0, len(wanted), size)]
    jobs += [lambda: significance(run, bullets(body(run))), lambda: compare(run), lambda: lost(run), lambda: junior(run)]
    with ThreadPoolExecutor(len(jobs)) as pool:
        for done in [pool.submit(job) for job in jobs]:
            done.result()
    lookup(run)


def judge_cold(run):
    lines = judged_lines(body(run))
    shown = "\n".join(f"{n}. [{kind}] {line}" for n, (kind, line) in enumerate(lines, 1))
    prompt = (brief(run, "cold") + section("The posting", run.posting()["text"]) + section("Voice card", run.text("voice-card.md"))
              + section("The whole resume", plain(body(run))) + section("Its lines, numbered", shown))
    result = session(prompt, answer(findings=many(line=NUMBER, verdict=one_of(COLD), reason=TEXT, fix=TEXT),
                                    guessed_title=TEXT, leave_alone={"type": "array", "items": NUMBER}, opening_question=TEXT),
                     lambda r: "" if all(0 <= f["line"] <= len(lines) for f in r["findings"]) else "a finding names no line")
    run.save("cold", lines=[line for _, line in lines], result=result)
    say(f"cold review: reads as {result['guessed_title']}; {sum(f['verdict'] != 'keep' for f in result['findings'])} findings")
    lookup(run)


def tell(judge, result):
    owed = sum(f["required"] for f in result["findings"])
    say(f"{judge}: {owed} fixes owed, {len(result['findings']) - owed} optional: see `check.py next`")


def lookup(run):
    """Search the candidate's notes for what the other judges asked, before any question is waived as unanswerable."""
    asked = [f for f in page_findings(run) + cold_findings(run) if f.asks and f.id not in lookups(run)]
    if not asked:
        return
    shown = "\n".join(f'{n}. On the line "{f.line}": {f.why} Suggested: {f.fix}' for n, f in enumerate(asked, 1))
    with tempfile.TemporaryDirectory() as folder:
        evidence_folder(folder)
        result = session(brief(run, "lookup") + section("Rulings", run.text("rulings.txt")) + section("The whole resume", plain(body(run)))
                         + section("The questions", shown) + "\n\nAnswer each one once, in order.",
                         answer(answers=many(question=NUMBER, status=one_of(["known", "ruled", "unknown"]), answer=TEXT, source=TEXT)),
                         lambda r: "" if [x["question"] for x in r["answers"]] == list(range(1, len(asked) + 1)) else "one answer for each question, in order",
                         files=folder)
    run.save("lookup", questions=[f.id for f in asked], result=result)
    say(f"lookup: the notes answer {sum(x['status'] == 'known' for x in result['answers'])} of {len(asked)} questions")


def master_key(run):
    """The words, and every answer except those given to the master auditor itself."""
    own = {f.id for f in page_findings(run) + cold_findings(run)}
    return digest(words(run) + json.dumps(sorted((k, v) for k, v in answers(run).items() if k in own)))


def judge_master(run):
    given = answers(run)
    rows = []
    for f in page_findings(run) + cold_findings(run):
        action, reason, quote = given.get(f.id, ("", "", ""))
        rows.append(f"{f}\n   done: " + ("kept: the line stands on the base resume, and the candidate's rule is that such a line is never cut or weakened"
                                        if f.standing and not action else f"{action}: {reason} {quote}"))
    before = "\n".join(line for _, line in judged_lines(base_body(run)))
    now = "\n".join(line for _, line in judged_lines(body(run)))
    prompt = (brief(run, "master") + section("The candidate's rulings", run.text("rulings.txt")) + section("The base resume", before)
              + section("The page now", now) + section("Findings, and what was done", "\n".join(rows)))
    result = session(prompt, answer(findings=many(what=TEXT, fix=TEXT, required={"type": "boolean"})))
    run.save("master", key=master_key(run), result=result)
    tell("master", result)


def judge_variety(run):
    lines = judged_lines(body(run))
    shown = "\n".join(f"{n}. [{kind}] {line}" for n, (kind, line) in enumerate(lines, 1))
    result = session(brief(run, "variety") + section("The lines", shown),
                     answer(findings=many(line=NUMBER, what=TEXT, fix=TEXT, required={"type": "boolean"})))
    run.save("variety", key=words(run), result=result)
    tell("variety", result)


def page_key(run):
    return digest(read(RESUME / f"{run.name}.html"))


def judge_format(run):
    layout = subprocess.run(["node", "audit.mjs", run.name], cwd=RESUME, capture_output=True, text=True, timeout=120, check=False).stdout
    with tempfile.TemporaryDirectory() as folder:
        shutil.copy(RESUME / f"{run.name}.pdf", Path(folder) / "resume.pdf")
        result = session(brief(run, "format") + section("Format card", read(SKILL / "FORMAT.md")) + section("Measured layout", layout),
                         answer(skim=TEXT, findings=many(what=TEXT, fix=TEXT, required={"type": "boolean"})), files=folder)
    graded = re.findall(r"^ +([B-F])  (.+)$", layout, re.M)
    result["findings"] += [{"what": f"layout check: {x}", "fix": "bring it to A", "required": True} for _, x in graded]
    if not re.search(r"^ +A  ", layout, re.M):
        raise SystemExit(f"audit.mjs measured nothing for {run.name}: is it in the list there?")
    run.save("format", key=page_key(run), result=result)
    tell("format", result)


JUDGES = {"bar": judge_bar, "skills": judge_skills, "candidates": judge_candidates, "summary": judge_summary, "page": judge_page,
          "cold": judge_cold, "master": judge_master, "variety": judge_variety, "format": judge_format}


def write_views(run):
    """Reading copies for people. Nothing reads them back."""
    given = verdicts(run, "page")
    rows = ["line\t" + "\t".join(VERDICTS)]
    for kind, line in judged_lines(body(run)) if variant(run.name) else []:
        cells = [given.get((r, line), {"verdict": "owed", "reason": ""}) if r in roles_for(kind) else {"verdict": "-", "reason": ""} for r in VERDICTS]
        rows.append("\t".join([line, *(f"{c['verdict']}: {c['reason']}".strip(": ").replace("\t", " ") for c in cells)]))
    (run.dir / "coverage.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")
