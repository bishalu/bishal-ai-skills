"""Where things are, and the files of one run. Everything about an article is in its own folder beside skills/."""
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
# Articles stay with the author, never with the skill. The first `start` writes this file, so the script and its hooks agree on the folder wherever they run.
FOLDER = Path.home() / ".claude" / "chat-to-blog-folder"
WRITING = Path(FOLDER.read_text(encoding="utf-8").strip()) if FOLDER.exists() else Path.cwd() / "writing"
ACTIVE = WRITING / ".chat-to-blog"
PROJECTS = Path.home() / ".claude" / "projects"
UNSLOP = Path.home() / ".claude" / "skills" / "unslop" / "SKILL.md"
SESSION = os.environ.get("CLAUDE_CODE_SESSION_ID", "")


def say(words):
    sys.stdout.write(words + "\n")


def read(path):
    return path.read_text(encoding="utf-8") if path.exists() else ""


def digest(text):
    return hashlib.sha256(text.strip().encode()).hexdigest()[:12]


def plain(text):
    """Lower case words only, so that a quote is found whatever its punctuation."""
    return " ".join(re.findall(r"\w+", text.lower().replace("'", "").replace("’", "")))


class Run:
    def __init__(self, name):
        self.name, self.dir = name, WRITING / name
        self.own = self.dir / ".run"          # written by the script only
        self.raw = self.own / "raw"

    def text(self, name):
        return read(self.dir / name)

    def kept(self, name):
        return read(self.own / name)

    def keep(self, name, text):
        path = self.own / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def verdicts(self, role):
        return [json.loads(read(f)) for f in sorted(self.raw.glob(f"{role}-*.json"))]

    def rule(self, role, verdict):
        """Verdicts are added, never replaced: asking twice can't erase an answer."""
        self.keep(f"raw/{role}-{len(list(self.raw.glob(f'{role}-*.json'))) + 1:02}.json", json.dumps({"at": time.time(), **verdict}, indent=1))

    def answers(self):
        return dict(line.split("\t", 1) for line in self.kept("answers.tsv").splitlines() if "\t" in line)


def active():
    name = read(ACTIVE).strip()
    return Run(name) if name and (WRITING / name).is_dir() else None
