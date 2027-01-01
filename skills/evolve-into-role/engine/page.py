"""Reading a built resume."""
import html
import re

from state import RESUME, digest, read

LINE_ROLES = ("hirer", "interrogator", "vagueness", "clarity", "brevity", "facts")
SKILL_ROLES = ("hirer", "interrogator", "facts")


def plain(fragment):
    text = html.unescape(re.sub(r"<[^>]+>", "", fragment))
    return " ".join(text.split()).removeprefix("\u2022").strip()


def strip(page):
    return re.sub(r"<(style|script|title)\b.*?</\1>", "", page, flags=re.S)


def body(run):
    return strip(read(RESUME / f"{run.name}.html"))


def base_body(run):
    """The base resume as it was when the run started."""
    return strip(run.text("base.html"))


def words(run):
    return digest(plain(body(run)))


def judged_lines(page):
    """(kind, line) for everything a judge rules on, in reading order."""
    found = [(m.start(), m[1].replace("job-scope", "intro"), plain(m[2]))
             for m in re.finditer(r'<p class="(summary|job-scope|skill)">(.*?)</p>', page, re.S)]
    found += [(m.start(), "bullet", plain(m[1])) for m in re.finditer(r"<li>(.*?)</li>", page, re.S)]
    if awards := re.search(r"<h2>Awards</h2>(.*?)(?:<h2>|\Z)", page, re.S):
        found += [(awards.start() + m.start(), "award", plain(m[1]))
                  for m in re.finditer(r'<p class="edu">(.*?)</p>', awards[1], re.S)]
    return [(kind, line) for _, kind, line in sorted(found)]


def roles_for(kind):
    return SKILL_ROLES if kind == "skill" else LINE_ROLES


def bullets(page):
    return [line for kind, line in judged_lines(page) if kind == "bullet"]


def org_of(block):
    """The employer or project a block is about; the plain theme and the banded one mark it differently."""
    org = re.search(r'class="(?:job-title )?org">(.*?)</span>', block, re.S)
    return plain(org[1]) if org else "Untitled"


def parts(page):
    """The page by section: {"Summary": [text], employer or project: [bullets], its intro, and the awards}. Skills lines are left out: they are
    composed anew for each job."""
    found = {"Summary": [plain(m[1]) for m in re.finditer(r'<p class="summary">(.*?)</p>', page, re.S)]}
    for block in page.split('<div class="job">')[1:]:
        own = block.split("<h2>")[0]
        found[org_of(own)] = [plain(m[1]) for m in re.finditer(r"<li>(.*?)</li>", own, re.S)]
        if intro := re.search(r'<p class="job-scope">(.*?)</p>', own, re.S):
            found[f"{org_of(own)}, intro"] = [plain(intro[1])]
    return {**found, "Awards": [line for kind, line in judged_lines(page) if kind == "award"]}


def employers(page):
    work = re.search(r"<h2>(?:Professional |Work )?Experience</h2>(.*?)(?:<h2>|\Z)", page, re.S)
    return [org_of(block) for block in work[1].split('<div class="job">')[1:]] if work else []


def changed_lines(run):
    """(old, new) for each line that replaced one on the base resume, and the base lines nothing replaced."""
    before, now = parts(base_body(run)), parts(body(run))
    pairs, dropped = [], []
    for section, old_lines in before.items():
        new_lines = [x for x in now.get(section, []) if x not in old_lines]
        old_lines = [x for x in old_lines if x not in now.get(section, [])]
        terms = {x: set(re.findall(r"\w{4,}", x.lower())) for x in old_lines + new_lines}
        scored = sorted(((len(terms[o] & terms[n]) / max(1, min(len(terms[o]), len(terms[n]))), o, n)
                         for o in old_lines for n in new_lines), reverse=True)
        used = set()
        for score, o, n in scored:
            if (score >= 0.25 or section == "Summary" or len(old_lines) == len(new_lines) == 1) and not {o, n} & used:
                pairs.append((o, n))
                used |= {o, n}
        dropped += [o for o in old_lines if o not in used]
    return pairs, dropped
