"""Where a run lives, and what it has recorded so far."""
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
# The skill sits in resume/skills/, or is linked into a project that has a resume/ folder.
RESUME = next((d for d in (SKILL.parents[1], Path.cwd() / "resume") if (d / "content.md").exists()), Path.cwd())
RUNS = RESUME / "runs"
ACTIVE = RUNS / "open"  # one file for each open run, named after the Claude session that holds it
MODES = ("resume", "plan", "grow", "fix")


def say(text):
    sys.stdout.write(text + "\n")


def read(path):
    return path.read_text(encoding="utf-8") if path.exists() else ""


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def flat(text):
    """Text as a reader sees it: no markdown marks, one space between words. Quotes are matched on this."""
    return " ".join(re.sub(r"[*_`]", "", text).split())


class Schema:
    """A JSON object whose named fields, where present, have the given types."""

    def __init__(self, source, **fields):
        self.source, self.fields = source, fields

    def parse(self, data):
        if not isinstance(data, dict):
            raise SystemExit(f"{self.source}: expected a JSON object")
        for field, kind in self.fields.items():
            if data.get(field) is not None and not isinstance(data[field], kind):
                raise SystemExit(f"{self.source}: {field} should be {kind.__name__}")
        return data


VERDICT = Schema("saved verdict", judge=str, job=str, scope=str, lines=list, key=str, result=dict)
BASELINE = Schema("baseline.json", html=dict, pdf=dict)


class Run:
    """One application: resume/runs/NAME/. Judges' answers are in raw/, one file per session, and are never edited."""

    def __init__(self, name):
        self.name = name
        self.dir = RUNS / name

    def text(self, file):
        return read(self.dir / file)

    def rows(self, file):
        """The filled rows of a tab-separated file, without comments."""
        return [[c.strip() for c in r.split("\t")] for r in self.text(file).splitlines() if r.strip() and not r.startswith("#")]

    @property
    def mode(self):
        return self.text("mode").strip() or "resume"

    @property
    def base(self):
        return self.text("base").strip()

    def posting(self):
        """The header fields of posting.txt, and the posting itself under `text`."""
        head, _, body = self.text("posting.txt").partition("\n\n")
        fields = dict(m.groups() for m in re.finditer(r"^(\w+): *(\S.*)$", head, re.M))
        return {**fields, "text": body.strip()}

    @property
    def job(self):
        job = self.posting()
        return digest(flat(f"{job.get('title')} {job.get('candidate')} {job['text']}"))[:12]

    def baseline(self):
        raw = self.text("baseline.json")
        return BASELINE.parse(json.loads(raw)) if raw else {}

    def raw(self, judge, scope=None):
        """Every saved session of one judge for this posting, oldest first."""
        found = [{**VERDICT.parse(json.loads(read(p))), "at": int(p.name.split("-")[0])} for p in sorted((self.dir / "raw").glob(f"*-{judge}.json"))]
        # A verdict holds for the posting it was given: another posting with the same title can want something else.
        return [r for r in found if scope in (None, r.get("scope")) and r.get("job", self.job) == self.job]

    def save(self, judge, **fields):
        folder = self.dir / "raw"
        folder.mkdir(exist_ok=True)
        text = json.dumps({"judge": judge, "job": self.job, **fields}, indent=1, ensure_ascii=False)
        (folder / f"{time.time_ns()}-{judge}.json").write_text(text, encoding="utf-8")


def marker(session=None):
    """The file that names a session's run. Outside Claude Code there is no session, so a person's own terminal counts as one."""
    known = session or (os.environ["CLAUDE_CODE_SESSION_ID"] if "CLAUDE_CODE_SESSION_ID" in os.environ else "terminal")
    return ACTIVE / re.sub(r"[^\w-]", "_", known)


def active(session=None):
    name = read(marker(session)).strip()
    return Run(name) if name else None


def open_runs():
    """Every run some session holds."""
    return [Run(name) for name in sorted({read(p).strip() for p in ACTIVE.glob("*")} - {""})]


def others(run):
    return [r for r in open_runs() if r.name != run.name]


def release(name):
    """Drop every marker on a run, so that at most one session holds it."""
    for path in ACTIVE.glob("*"):
        if read(path).strip() == name:
            path.unlink()
