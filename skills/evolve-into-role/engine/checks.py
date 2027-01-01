"""Checks a script can settle without a judge."""
import json
import re
import statistics

from findings import candidates, killed
from page import base_body, body, bullets, employers, judged_lines, parts, plain
from state import RESUME, SKILL, digest, flat, others, read

SAME_OPENER = 3  # bullets on a page that may start with the same word
MAX_WORDS = 35  # in a bullet that is new or reworded: past this, one achievement goes or gets its own bullet


def banned(run):
    page = body(run)
    summary = re.search(r'<p class="summary">(.*?)</p>', page, re.S)
    scopes = {"page": plain(page), "summary": plain(summary[1]) if summary else ""}
    problems = []
    own = RESUME / "banned.tsv"  # the candidate's rulings are private, so they live with the resume; the skill only ships an example
    for number, raw in enumerate(read(own if own.exists() else SKILL / "banned.tsv").splitlines(), 1):
        if not raw.strip() or raw.startswith("#"):
            continue
        fields = raw.split("\t")
        if len(fields) != 3 or fields[0] not in scopes:
            raise SystemExit(f"banned.tsv:{number}: want scope<TAB>pattern<TAB>reason, with scope page or summary")
        scope, pattern, reason = fields
        if hit := re.search(pattern, scopes[scope]):
            problems.append(f'banned in the {scope}: "{hit[0]}". {reason}')
    return problems


def snapshot(name):
    others = [p for p in sorted(RESUME.glob("*.html")) if p.stem != name]
    return {"html": {p.name: digest(read(p)) for p in others},
            "pdf": {q.name: digest(q.read_bytes().hex()) for p in others if (q := p.with_suffix(".pdf")).exists()}}


def changed_resumes(run):
    """A page that another open run is writing may change; any other page may not."""
    before, now = run.baseline(), snapshot(run.name)
    busy = [r.name for r in others(run)]
    maybe = f" If this session did not change it, one of these did: {', '.join(busy)}." if busy else ""
    return [f"{f} changed since this run started: restore it.{maybe}"
            for kind in now for f in sorted(before.get(kind, {}))
            if f.rsplit(".", 1)[0] not in busy and before[kind][f] != now[kind].get(f)]


def accept_page(run, name):
    """Take another run's page into this run's baseline as it stands now."""
    before = run.baseline()
    for kind, pages in snapshot(run.name).items():
        page = f"{name}.{kind}"
        if page in pages:
            before.setdefault(kind, {})[page] = pages[page]
    (run.dir / "baseline.json").write_text(json.dumps(before, indent=1) + "\n", encoding="utf-8")


def variant(name):
    found = re.search(rf"^## variant {re.escape(name)}\n(.*?)(?=^## |\Z)", read(RESUME / "content.md"), re.S | re.M)
    return found[1] if found else ""


def picked(name):
    picks = re.search(r"^bullets: *(.*)$", variant(name), re.M)
    return [k.strip() for k in picks[1].split(",")] if picks else []


def library():
    """{key: its tag's fields} for every bullet in the library."""
    content = read(RESUME / "content.md")
    found = {}
    for heading in ("bullets", "earlier roles and projects"):
        section = re.search(rf"^## {heading}\n(.*?)(?=^## )", content, re.S | re.M)
        for entry in re.split(r"^### ", section[1], flags=re.M)[1:] if section else []:
            key = entry.split("\n", 1)[0].split("|")[0].strip()
            tag = re.search(r"<!-- (for: .*?) -->", entry)
            fields = {k.strip(): v.strip() for k, v in (f.split(":", 1) for f in tag[1].split(" | ") if ":" in f)} if tag else {}
            found[key] = {**fields, "tag": tag[1] if tag else "", "section": heading}
    return found


def killed_picks(run):
    """A bullet a hirer killed, in this run or an earlier one, stays off unless it stands on the base resume or the candidate cleared it."""
    dead = {}
    for path in sorted((RESUME / "evidence").glob("*-retired.md")):
        for key, why in re.findall(r"^- `(\w+)` \((.*)\)$", read(path), re.M):
            if not why.startswith("reworded"):
                dead[key] = f"retired earlier: {why}"
    cleared = {key for key, tag in library().items() if re.search(r"\bcleared \d{4}-\d\d-\d\d", tag["tag"])}
    dead |= {key: found[0].why for key, _, _, _, found in candidates(run) if killed(found)}
    allowed = picked(run.base) if run.base else []
    return [f"{k} was killed ({dead[k][:90]}). Leave the slot empty." for k in picked(run.name) if k in dead and k not in allowed and k not in cleared]


def niche_skills(run):
    """A skill is a bare keyword: nothing on the page says where or how it was used."""
    terms = [t.strip() for kind, line in judged_lines(body(run)) if kind == "skill" for t in re.split(r",(?![^()]*\))", line.split(":", 1)[-1])]
    return [f'skill "{t}" is qualified: print the bare keyword, or split it in two' for t in terms if re.search(r"[()]| (with|on|for|in|via|using) ", t)]


def build_problems(run):
    return banned(run) + niche_skills(run) + killed_picks(run) + changed_resumes(run)


def library_problems(run=None):
    """For one run, leave out the bullets that another open run is still adding."""
    adding = {row[0] for r in others(run) for row in r.rows("candidates.tsv")} - {row[0] for row in run.rows("candidates.tsv")} if run else set()
    evidence = read(RESUME / "profile.md")
    problems = []
    for key, tag in library().items():
        if tag["section"] != "bullets" or key in adding:
            continue
        missing = [f for f in ("for", "shows", "status") if f not in tag]
        if missing or "audited " not in tag["tag"]:
            problems.append(f"bullet {key}: tag lacks {', '.join(missing) or 'an audited date'}")
        elif not re.match(r"(ready|ask first|held|use \w+|retired,)", tag["status"]):
            problems.append(f"bullet {key}: unknown status {tag['status']}")
        if not re.search(r"\bcleared \d{4}-\d\d-\d\d", tag["tag"]) and not re.search(rf"\b{re.escape(key)}\b", evidence):
            problems.append(f"bullet {key}: no source row in profile.md, and not cleared: ask the candidate")
    for number, row in enumerate(read(RESUME / "skill-library.md").splitlines(), 1):
        cells = [c.strip() for c in row.strip("|").split("|")]
        if len(cells) != 7 or cells[0] in ("Term", "---"):
            continue
        if not all(cells) or cells[2] not in ("daily", "shipped", "used", "unknown"):
            problems.append(f"skill-library.md:{number}: {cells[0]}: empty cell or unknown depth")
        if not re.match(r"ready|ask: .+\?|never: ", cells[5]):
            problems.append(f"skill-library.md:{number}: {cells[0]}: unknown status {cells[5]}")
    return problems


def card(name):
    """The limits LENGTH.md gives this kind of job: {looked up, current job, page}."""
    for row in read(SKILL / "LENGTH.md").splitlines():
        cells = [c.strip() for c in row.strip("|").split("|")]
        if len(cells) == 6 and cells[0].lower() == name.lower() and re.fullmatch(r"\d{4}-\d\d-\d\d", cells[1]):
            return {"looked up": cells[1], "current job": int(cells[2]), "page": int(cells[3]), "older job": int(cells[4]), "median": int(cells[5])}
    return {}


def openers(page):
    return [m[1] for x in bullets(page) if (m := re.match(r"\W*(\w+)", x))]


def shape_problems(run):
    """Counts, whole work history, and keywords that are really on the page."""
    page, limits = body(run), card(run.posting().get("card", ""))
    sections = parts(page)
    problems = []
    if limits and len(bullets(page)) > limits["page"]:
        problems.append(f"{len(bullets(page))} bullets on the page; the length card allows {limits['page']}")
    jobs = employers(page)
    if limits and jobs and len(sections[jobs[0]]) > limits["current job"]:
        problems.append(f"{len(sections[jobs[0]])} bullets for {jobs[0]}; the length card allows {limits['current job']}")
    problems += [f"{len(sections[org])} bullets for {org}; the length card allows {limits['older job']}"
                 for org in jobs[1:] if limits and len(sections[org]) > limits["older job"]]
    for org in employers(base_body(run)):
        if not sections.get(org):
            problems.append(f"{org} is on the base resume and has no line here: every employer keeps one")
    finished = set(bullets(base_body(run)))
    problems += [f'{len(line.split())} words, {MAX_WORDS} at most: keep the strongest achievement and move or drop the other: "{line[:60]}"'
                 for line in bullets(page) if len(line.split()) > MAX_WORDS and line not in finished]
    opens = openers(page)
    problems += [f'{opens.count(v)} bullets open with "{v}"; {SAME_OPENER} at most: start the others with what was achieved'
                 for v in dict.fromkeys(opens) if opens.count(v) > SAME_OPENER]
    text = flat(plain(page)).lower()
    for row in run.rows("keywords.tsv")[1:]:
        if len(row) < 4:
            problems.append(f'keywords.tsv: "{row[0]}" needs keyword, posting, library and page')
            continue
        keyword, wanted, *_, have, where = row
        asked = re.search(r"required|duty|preferred", wanted)
        if asked and have.startswith("ready") and where == "no":
            problems.append(f'keywords.tsv: "{keyword}" is ready and in the posting but not on the page: add it, or write `no: reason`')
        if not where.startswith("no") and flat(where).lower() not in text:
            problems.append(f'keywords.tsv: "{keyword}" should be on the page as "{where}", and is not')
    return problems


def shape_notes(run):
    """Things worth a look that are often fine."""
    page = body(run)
    notes = []
    limits, middle = card(run.posting().get("card", "")), statistics.median([len(x.split()) for x in bullets(page)] or [0])
    if limits and middle > limits["median"]:
        notes.append(f"the middle bullet runs {middle:g} words; the length card aims for {limits['median']}")
    raw = [m[1] for m in re.finditer(r"<li>(.*?)</li>", page, re.S)]
    bold = [len(re.findall(r"<(?:b|strong)>", x)) for x in raw]
    if sum(map(bool, bold)) * 2 > len(raw) + 2 or max(bold, default=0) > 1:
        notes.append(f"bold is in {sum(map(bool, bold))} of {len(raw)} bullets, at most {max(bold)} in one")
    for row in run.text("names-list.txt").splitlines():
        name = row.split(":")[0].strip()
        if name and name.lower() not in plain(page).lower():
            notes.append(f"on the names list and not on the page: {name}")
    return notes
