"""A throwaway writing folder with its own home, author and stand-in judges. Nothing here touches the real articles."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, UTC
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
GOLDEN = SKILL / "tests" / "golden"
# Stands in for `claude`: finds nothing, opens every picture, and ranks the voiced draft where JUDGE_LIKES says.
FAKE = '''#!/usr/bin/env python3
import json, os, re, sys
schema = json.loads(sys.argv[sys.argv.index("--json-schema") + 1])["properties"]; prompt = sys.stdin.read()
said = os.environ.get("JUDGE_SAYS", "")
if "ranking" in schema:
    drafts = dict(re.findall(r'<draft id="(\\w)">\\n(.*?)\\n</draft>', prompt, re.S)); like = os.environ.get("JUDGE_LIKES", "voiced")
    order = sorted(drafts, key=lambda d: ("queue at the door" in drafts[d]) != (like == "voiced"))
    out = {"ranking": order, "grades": [{"draft": d, "best": "b", "worst": "w", "forced": [], **{g: 7 for g in schema["grades"]["items"]["properties"] if g not in ("draft", "best", "worst", "forced")}} for d in order]}
elif "endings" in schema:
    offered = re.findall(r'<ending number="(\\d+)">\\n(.*?)\\n</ending>', prompt, re.S); flat = lambda e: "missing minus sign" in e
    out = {"endings": [{"number": int(n), **{j: "" if flat(e) else e.split(".")[0] for j in ("problem", "different", "next")}, "unproven": "", "stops_on": "evidence" if flat(e) else "reader", "why": "w"} for n, e in offered]}
elif "seen" in schema:
    out = {"problems": [], "seen": re.findall(r"[\\w-]+\\.png", prompt)}
else:
    found = re.search(r"\\[(\\d+)\\](?: \\(already checked\\))? [^\\n]*" + re.escape(said), prompt) if said else None
    out = {"findings": [{"paragraph": int(found[1]), "quote": said, "why": "w", "fix": "f"}] if found else [], "monday": "m", "belief": "b", "better": "b",
           "parts": [{"paragraph": int(n), "concludes": "c", "part": "serves"} for n in re.findall(r"^\\[(\\d+)\\] ", prompt, re.M)]}
print(json.dumps({"structured_output": {k: v for k, v in out.items() if k in schema}}))
'''


class World:
    def __init__(self):
        self.root = Path(tempfile.mkdtemp(prefix="chat-to-blog-"))
        self.skill = self.root / "writing" / "skills" / "chat-to-blog"
        shutil.copytree(SKILL, self.skill, ignore=shutil.ignore_patterns("tests", "__pycache__", ".ruff_cache"))
        home = self.root / "home"
        (home / ".claude" / "skills" / "unslop").mkdir(parents=True)
        (home / ".claude" / "skills" / "unslop" / "SKILL.md").write_text("---\nname: unslop\n---\nPlain words.\n")
        (self.root / "bin").mkdir()
        for name in ("claude", "open"):
            (self.root / "bin" / name).write_text(FAKE if name == "claude" else "#!/bin/sh\n")
            (self.root / "bin" / name).chmod(0o755)
        self.log = home / ".claude" / "projects" / "p" / "me.jsonl"
        self.log.parent.mkdir(parents=True)
        self.log.touch()
        self.env = {**os.environ, "HOME": str(home), "CLAUDE_CODE_SESSION_ID": "me", "PATH": f"{self.root / 'bin'}:{os.environ['PATH']}",
                    "UV_CACHE_DIR": str(Path.home() / ".cache" / "uv"), "UV_TOOL_DIR": str(self.root / "uv")}
        self.dir = self.root / "writing" / "post"

    def run(self, *args, send=None, cwd=None, **env):
        out = subprocess.run([sys.executable, "-I", str(self.skill / "check.py"), *args], input=json.dumps(send) if send is not None else "", env={**self.env, **env},
                             cwd=cwd or self.root, capture_output=True, text=True, timeout=200, check=False)
        return out.stdout + out.stderr

    def author(self, words, kind="user", **more):
        time.sleep(0.01)
        with self.log.open("a") as log:
            log.write(json.dumps({"type": kind, "timestamp": datetime.now(UTC).isoformat(), "message": {"content": words}, **more}) + "\n")

    def put(self, name, text):
        path = self.dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def get(self, name):
        return (self.dir / name).read_text()

    def bash(self, command):
        return self.run("guard", send={"tool_name": "Bash", "tool_input": {"command": command}})

    def stop(self, last="Done.", **more):
        return self.run("hook", send={"last_assistant_message": last, **more})

    def gone(self):
        shutil.rmtree(self.root)


TITLE = "Making a slow test suite fast: how to find the minutes your tests waste"
NOTES = """# Notes

## Who it is for
Engineers whose test suite is so slow that they stopped running it.

## The change
Before, a run took 14 minutes. After, it takes 3.

## Proof
| Claim | Number | Source |
|---|---|---|
| Before | 14 minutes | [12] |
| After | 3 minutes | evidence/time.py |
| Bugs caught | 18 of 20 | evidence/plant.py |
| Tests | 412 | the runner |

## Already published
An article on slow tests, https://example.com/slow-tests. This adds a count and the planted bugs.

## Keep out
Employers and clients, such as `Acme Widgets`.
"""


def golden():
    return (GOLDEN / "draft.md").read_text()


def plain_draft():
    """The golden article without its two comparisons."""
    text = golden()
    start, end = text.index("Picture a café"), text.index("It's tempting to fix")
    text = text[:start] + "Your suite is slow, and it doesn't tell you which of its minutes are wasted.\n\n" + text[end:]
    start, end = text.index("A bathroom scale"), text.index("A fast suite has")
    return text[:start] + text[end:].replace("A fast suite has the same problem. The suite", "The suite", 1).replace("With a scale you pick up something heavy and look again. With a test suite, you", "You", 1)


def closing(text=None):
    """The ending of the golden article."""
    return "\n\n".join((text or golden()).strip().split("\n\n")[-2:])


FLAT = "One of the planted bugs was so small that two people read past it, and the suite caught it in a second.\n\nIt was a missing minus sign, and your tests would have told you."


def endings(second="You used to push first and wait for the build machine to complain, and so did everybody you know.\n\nNext time, look for what your tests are waiting on, and take that away."):
    third = "A faster machine never washed a cup, and it never woke up a sleeping test either.\n\nSo before you rent a bigger one, time what you have."
    return f"## What changed, and what to ask\n{closing()}\n\n## The habit\n{second}\n\n## Back to the café\n{third}\n"


def headings(text=None, proof=True):
    under = "\nProof: counted again today, in evidence\nDoesn't show: how it does on other skills\n" if proof else "\nwhat sits here\n"
    return f"# {TITLE}\n\n" + "\n".join(f"## {line[3:]}\n{under}" for line in (text or golden()).splitlines() if line.startswith("## "))


def at_draft():
    """A world whose article has reached the draft, through the front door."""
    w = World()
    chat = "\n".join(json.dumps({"type": who, "uuid": str(n), "timestamp": "2026-12-29T10:00:00+00:00", "message": {"content": words}}) for n, (who, words) in enumerate(
        [("user", "i want the tests to stop being so slow bro"), ("assistant", "I timed the suite. " + "Every test was read and sorted by hand today. " * 40)]))
    (w.root / "chat.jsonl").write_text(chat)
    w.run("start", str(w.root / "chat.jsonl"), "post")
    shutil.copytree(GOLDEN / "images", w.dir / "images", dirs_exist_ok=True)
    w.put("notes.md", NOTES)
    w.put("titles.md", "".join(f"## {t}\nReader gets: a way to do it\nProof: 14 minutes\n\n" for t in (TITLE, "Your tests are slow because they wait", "How to find the minutes your tests waste")))
    w.run("next")
    w.author("sure first")
    w.run("author", "titles", "sure first", "1")
    w.put("headings.md", headings(proof=False))
    w.run("next")
    w.author("looks good")
    w.run("author", "headings", "looks good")
    w.put("headings.md", headings())
    return w
