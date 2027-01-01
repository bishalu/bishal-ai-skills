"""Every reader and judge is a new session that sees one brief, the text and the parts named here.

No command takes free text for a judge, so whoever wrote the article can't tell one what to think of it.
"""
import json
import random
import re
import shutil
import statistics
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import render
import rules
from state import SKILL, UNSLOP, digest, plain, read, say

TEXT, WHOLE = {"type": "string"}, {"type": "integer"}
GRADES = {"opening": "makes you want to read on", "flow": "each sentence leads into the next, with nothing choppy and nothing run-on",
          "voice": "sounds like one clear, educated person talking to a friend", "useful": "you could do something with it on Monday",
          "fun": "enjoyable, with humour that is natural and helps the point", "trust": "claims are specific, supported and honest about their limits",
          "ending": "lands, and earns its place"}
MODELS = ("opus", "sonnet", "haiku")
READERS = 9
# What each line judge sees beside the article.
SEES = {"story": (), "facts": ("chat.txt", "notes.md", "headings.md"), "private": ("chat.txt", "notes.md"), "style": ()}


def shape(**fields):
    return {"type": "object", "properties": fields, "required": list(fields)}


def many(item):
    return {"type": "array", "items": item}


FINDING = shape(paragraph=WHOLE, quote=TEXT, why=TEXT, fix=TEXT)
# Ruling on every paragraph is what makes the story judge see a passage that hurts: asked only for findings, it missed the real one half the time.
STORY = {"belief": TEXT, "better": TEXT, "parts": many(shape(paragraph=WHOLE, concludes=TEXT, part={"type": "string", "enum": ["serves", "limit", "against", "elsewhere", "contradicts"]}))}
ENDING = shape(number=WHOLE, problem=TEXT, different=TEXT, next=TEXT, unproven=TEXT, stops_on={"type": "string", "enum": ["reader", "evidence", "summary", "saying"]}, why=TEXT)


def session(prompt, schema, check=lambda result: "", model="opus", files=None):
    # --safe-mode keeps out CLAUDE.md, memory, skills, hooks and MCP servers; the empty folder keeps out the project; no tools keeps out the disk.
    with tempfile.TemporaryDirectory() as empty:
        command = ["claude", "-p", "--safe-mode", "--no-session-persistence", "--model", model, "--output-format", "json", "--json-schema", json.dumps(schema),
                   "--tools", "Read" if files else ""]
        wrong = ""
        for _ in range(3):
            again = f"\n\nAn earlier answer was refused: {wrong}" if wrong else ""
            out = subprocess.run(command, input=prompt + again, cwd=files or empty, capture_output=True, text=True, timeout=550, check=False)
            if out.returncode:
                wrong = f"claude exited {out.returncode}: {(out.stderr or out.stdout)[-300:]}"
                continue
            reply = json.loads(out.stdout)
            result = reply.get("structured_output")
            wrong = check(result) if isinstance(result, dict) else f"no structured answer: {str(reply.get('result'))[:200]}"
            if not wrong:
                return result
    raise SystemExit(f"a judge failed three times: {wrong}")


def brief(role):
    text = read(SKILL / "briefs" / f"{role}.md")
    if "{unslop}" in text and not UNSLOP.exists():
        raise SystemExit(f"the unslop skill is not at {UNSLOP}, and the {role} judge reads it")
    return text.replace("{voice}", read(SKILL / "voice.md")).replace("{unslop}", read(UNSLOP).split("---", 2)[-1])


def paragraphs(text):
    """What a line judge rules on: everything but headings and code, a figure with its caption as one."""
    return [part for kind, part in rules.blocks(text) if kind not in ("heading", "code")]


def numbered(text, only=None):
    n, shown = 0, []
    for kind, part in rules.blocks(text):
        if kind in ("heading", "code"):
            shown.append(part)
            continue
        n += 1
        shown.append(f"[{n}]{'' if only is None or n in only else ' (already checked)'} {part}")
    return "\n\n".join(shown)


# The line judges: story, facts, private and style rule on every paragraph, and again on each one that changes. The reader reads the whole once.

def unjudged(run, role):
    done = {h for v in run.verdicts(role) for h in v["paragraphs"]}
    return [n for n, p in enumerate(paragraphs(run.text("draft.md")), 1) if digest(p) not in done]


def examples(run):
    """The small example the article describes, which is a source like the chat."""
    files = [p for p in sorted((run.dir / "example").rglob("*")) if p.is_file() and p.suffix in (".py", ".md", ".sh", ".js", ".ts", ".json", ".toml", ".yaml", ".yml")]
    return [f"# {p.relative_to(run.dir)}\n\n{read(p)[:20_000].strip()}" for p in files[:10]]


def rule_lines(run, role):
    text, todo = run.text("draft.md"), unjudged(run, role)
    if not todo:
        return
    parts = [f"# {name}\n\n{run.text(name).strip()}" for name in SEES[role]] + (examples(run) if role == "facts" else [])
    ask = "" if len(todo) == len(paragraphs(text)) else f"\n\nRule only on paragraphs {', '.join(map(str, todo))}. The others are there to be read with them."
    prompt = "\n\n".join([*parts, f"# The article\n\n{numbered(text, set(todo))}", f"# Your job\n\n{brief(role)}{ask}"])
    all_of = paragraphs(text)

    def check(result):
        bad = [f["quote"] for f in result["findings"] if not 1 <= f["paragraph"] <= len(all_of) or plain(f["quote"]) not in plain(all_of[f["paragraph"] - 1])]
        skipped = sorted(set(todo) - {p["paragraph"] for p in result["parts"]}) if role == "story" else []
        return f"these quotes are not in the paragraph named, word for word: {bad}" if bad else f"you have not ruled on paragraphs {skipped}" if skipped else ""

    result = session(prompt, shape(**(STORY if role == "story" else {}), findings=many(FINDING)), check)
    kept = [{**f, "of": digest(all_of[f["paragraph"] - 1])} for f in result["findings"] if f["paragraph"] in todo]
    run.rule(role, {"paragraphs": [digest(all_of[n - 1]) for n in todo], "findings": kept})
    say(f"{role}: {len(todo)} paragraphs, {len(kept)} findings")


def rule_reader(run):
    if run.verdicts("reader"):
        return
    text = run.text("draft.md")
    all_of = paragraphs(text)

    def check(result):
        bad = [f["quote"] for f in result["findings"] if not 1 <= f["paragraph"] <= len(all_of) or plain(f["quote"]) not in plain(all_of[f["paragraph"] - 1])]
        return f"these quotes are not in the paragraph named, word for word: {bad}" if bad else ""

    result = session(f"# The article\n\n{numbered(text)}\n\n# Your job\n\n{brief('reader')}", shape(findings=many(FINDING), monday=TEXT), check)
    run.rule("reader", {"paragraphs": [], "monday": result["monday"], "findings": [{**f, "of": digest(all_of[f["paragraph"] - 1])} for f in result["findings"]]})
    say(f"reader: {len(result['findings'])} findings. On Monday: {result['monday']}")


def findings(run):
    """[(ID, role, finding)] still open: the paragraph is as it was and nobody has answered."""
    now, answered = {digest(p) for p in paragraphs(run.text("draft.md"))}, run.answers()
    listed = []
    for role in (*SEES, "reader"):
        for v, verdict in enumerate(run.verdicts(role), 1):
            listed += [(f"{role}{v}.{n}", role, f) for n, f in enumerate(verdict["findings"], 1) if f["of"] in now and f"{role}{v}.{n}" not in answered]
    return listed


def owed(run, only=""):
    missing = [f"{role}: {len(todo)} paragraphs not judged" for role in SEES if only in ("", role) and (todo := unjudged(run, role))]
    if not only and not run.verdicts("reader"):
        missing.append("no reader has read it")
    if missing:
        return [f"{'; '.join(missing)}: check.py judge {only or 'lines'}"]
    return [f"{name} \"{f['quote'][:90]}\": {f['why']} Try: {f['fix']}" for name, role, f in findings(run) if only in ("", role)]


def judge_story(run):
    rule_lines(run, "story")


def judge_lines(run):
    with ThreadPoolExecutor(4) as pool:
        for job in [*[pool.submit(rule_lines, run, role) for role in SEES], pool.submit(rule_reader, run)]:
            job.result()


# The endings: whether each one does its job. Whether it is any good is for the author.

def ending_faults(article, endings, sources=()):
    """For each ending, what a majority of three sessions say is wrong with it."""
    listed = "\n\n".join(f"<ending number=\"{n}\">\n{e}\n</ending>" for n, e in enumerate(endings, 1))
    known = "".join(f"# {name}\n\n{text}\n\n" for name, text in sources)
    prompt = f"{known}# The article, without its ending\n\n{article}\n\n# The endings\n\n{listed}\n\n# Your job\n\n{brief('ending')}"
    jobs = ("problem", "different", "next", "unproven")

    def check(result):
        if sorted(e["number"] for e in result["endings"]) != list(range(1, len(endings) + 1)):
            return "rule on each ending once"
        bad = [e[j] for e in result["endings"] for j in jobs if plain(e[j]) not in plain(endings[e["number"] - 1])]
        return f"these words are not in the ending: {bad}" if bad else ""

    with ThreadPoolExecutor(3) as pool:
        answers = [{e["number"]: e for e in r["endings"]} for r in pool.map(lambda _: session(prompt, shape(endings=many(ENDING)), check), range(3))]
    faults = []
    for n in range(1, len(endings) + 1):
        missing = [m for m, no in (("doesn't go back to the opening problem", lambda e: not e["problem"].strip()), ("doesn't show what is different now", lambda e: not e["different"].strip()),
                                   ("leaves the reader no next move", lambda e: not e["next"].strip()), ("stops on something other than the reader", lambda e: e["stops_on"] != "reader"), ("says something nothing shows", lambda e: bool(e["unproven"].strip())))
                   if sum(map(no, (a[n] for a in answers))) > 1]
        faults.append({"missing": missing, "why": next((a[n]["unproven"] for a in answers if a[n]["unproven"].strip()), "") if missing == ["says something nothing shows"]
                       else next((a[n]["why"] for a in answers if a[n]["stops_on"] != "reader"), answers[0][n]["why"])})
    return faults


def judge_ending(run):
    endings, text = [e for _, e in rules.under(run.text("endings.md"))], run.text("draft.md").strip()
    todo = [e for e in endings if digest(e) not in {v["of"] for v in run.verdicts("ending")}]
    if not todo:
        return
    text = next((text.removesuffix(e).strip() for e in endings if text.endswith(e)), text)
    for ending, fault in zip(todo, ending_faults(text, todo, [(n, run.text(n).strip()) for n in SEES["private"]]), strict=True):
        run.rule("ending", {"of": digest(ending), "ending": ending, **fault})
        say(f"\"{ending[:60]}...\": {'; '.join(fault['missing']) or 'does its job'}")


# The panel: blind readers grade versions side by side.

def panel(texts, names):
    """Nine readers, three models, a different order each. Returns their answers with the letters turned back into names."""
    letters = [chr(65 + n) for n in range(len(texts))]
    grade = {"type": "integer", "minimum": 1, "maximum": 10}
    form = shape(grades=many(shape(draft={"type": "string", "enum": letters}, **dict.fromkeys(GRADES, grade), best=TEXT, worst=TEXT, forced=many(TEXT))),
                 ranking=many({"type": "string", "enum": letters}))

    def check(result):
        return "" if sorted(g["draft"] for g in result["grades"]) == letters and sorted(result["ranking"]) == letters else f"grade and rank each of {letters} once"

    def one(k):
        order = names[:]
        random.Random(k // len(names)).shuffle(order)
        order = order[k % len(names):] + order[:k % len(names)]
        shown = "\n\n".join(f"<draft id=\"{letter}\">\n{rules.re.sub(r'!\[(.*?)\]\(.*?\)', r'[Figure: \1]', texts[name], flags=re.S)}\n</draft>" for letter, name in zip(letters, order, strict=True))
        listed = "\n".join(f"- {name}: {why}" for name, why in GRADES.items())
        result = session(f"{brief('panel').replace('{grades}', listed)}\n\n{shown}", form, check, MODELS[k % len(MODELS)])
        back = dict(zip(letters, order, strict=True))
        return {"ranking": [back[x] for x in result["ranking"]], "grades": {back[g["draft"]]: g for g in result["grades"]}}

    with ThreadPoolExecutor(READERS) as pool:
        return list(pool.map(one, range(READERS)))


def table(answers, names):
    rows = [f"{'':14}{'mean':>6}{'first':>7}  " + " ".join(f"{g:>7}" for g in GRADES)]
    for name in names:
        each = {g: statistics.mean(a["grades"][name][g] for a in answers) for g in GRADES}
        rows.append(f"{name[:13]:14}{statistics.mean(each.values()):6.2f}{sum(a['ranking'][0] == name for a in answers):4}/{len(answers)}  "
                    + " ".join(f"{v:7.1f}" for v in each.values()))
    return "\n".join(rows)


def marked(answers, name):
    """The lines readers disliked, the most often named first."""
    count = {}
    for a in answers:
        for line in {plain(x): x for x in (a["grades"][name]["worst"], *a["grades"][name]["forced"]) if x.strip()}.values():
            key = plain(line)[:60]
            count[key] = (count.get(key, (0, ""))[0] + 1, line)
    return [f"{n} of {len(answers)}: {line[:160]}" for n, line in sorted(count.values(), key=lambda x: -x[0])]


def judge_panel(run):
    now, before = run.text("draft.md"), run.kept("plain.md")
    if digest(now) == digest(before):
        raise SystemExit("draft.md is still the plain draft")
    answers = panel({"voiced": now, "plain": before}, ["voiced", "plain"])
    won = sum(a["ranking"][0] == "voiced" for a in answers)
    listed = marked(answers, "voiced")
    run.rule("panel", {"gate": True, "text": now, "won": won, "of": len(answers), "marked": listed, "answers": answers})
    say(table(answers, ["voiced", "plain"]) + f"\n\nvoiced first for {won} of {len(answers)}. Lines they marked in it:\n- " + "\n- ".join(listed))


def compare(run, files):
    """Grade any versions side by side, for the author. It decides nothing."""
    texts = {f: run.text(f) or read(Path(f).expanduser()) for f in files}
    if len(texts) < 2 or not all(texts.values()):
        raise SystemExit("name two or more versions that exist")
    answers = panel(texts, list(texts))
    run.rule("compare", {"files": files, "answers": answers})
    for name in texts:
        say(f"\n{name}, marked:\n- " + "\n- ".join(marked(answers, name)[:6]))
    say("\n" + table(answers, list(texts)))


# The look: the rendered page, seen by somebody who didn't write it.

def page(run):
    return digest(run.text("draft.md") + "".join(read(p) for p in render.drawings(run)))


def judge_look(run):
    with tempfile.TemporaryDirectory() as folder:
        shots = render.shots(run, Path(folder))
        form = shape(problems=many(shape(width={"type": "string", "enum": ["wide", "phone"]}, where=TEXT, what=TEXT)), seen=many(TEXT))

        def check(result):
            missed = {s.name for s in shots} - {Path(s).name for s in result["seen"]}
            return f"you have not opened {sorted(missed)}" if missed else ""

        result = session(f"{brief('look')}\n\nThe pictures, in order: {', '.join(s.name for s in shots)}", form, check, files=folder)
        shutil.copytree(folder, run.own / "shots", dirs_exist_ok=True)
    run.rule("look", {"of": page(run), "problems": [{"width": p["width"], "what": f"{p['where']}: {p['what']}"} for p in result["problems"]]})
    say(f"look: {len(result['problems'])} problems. The pictures are in {run.own / 'shots'}")


JUDGES = {"story": judge_story, "panel": judge_panel, "ending": judge_ending, "lines": judge_lines, "look": judge_look}
