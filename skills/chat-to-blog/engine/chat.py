"""The chat as the sessions see it: numbered messages with local times, no tool output, no secrets."""
import datetime
import json
import re
from pathlib import Path

from state import PROJECTS, SESSION, digest, say

LIMIT = 460_000  # characters, about 120k tokens: leaves a session room to think
PASTE = 1500
SECRET = re.compile(r"(?i)\b(sk-[\w-]{12,}|gh[pousr]_\w{20,}|github_pat_\w{20,}|AKIA\w{12,}|xox[abprs]-[\w-]{10,}|eyJ[\w-]{20,}[\w.\-]*"
                    r"|[\w.+-]+@[\w-]+\.[\w.]+|\+?\d{0,2}[ .(-]{0,2}\d{3}[). -]{1,2}\d{3}[ .-]\d{4}|(?:api[_-]?key|token|password|secret)\s*[:=]\s*\S+)")
NOISE = re.compile(r"<(system-reminder|task-notification|local-command-\w+|command-message|command-name)\b.*?</\1>", re.S)


def locate(source):
    source = SESSION if source == "this" else source
    path = Path(source).expanduser()
    if path.is_file():
        return path
    found = sorted(PROJECTS.glob(f"*/{source}*.jsonl"))
    if len(found) != 1:
        raise SystemExit(f"{len(found)} sessions match {source}: give the whole ID or a path")
    return found[0]


def when(stamp):
    if not stamp:
        return ""
    return datetime.datetime.fromisoformat(stamp).astimezone().strftime("%a %b %-d %H:%M")


def messages(path):
    """(time, who, text) for everything a person or the agent said."""
    seen, found = set(), []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(row, dict) or row.get("type") not in ("user", "assistant") or row.get("uuid") in seen:
            continue
        seen.add(row.get("uuid"))
        # A summary written when the chat ran out of room retells it, so it would count everything twice.
        if any(row.get(k) for k in ("isMeta", "isSidechain", "isCompactSummary")):
            continue
        content = (row.get("message") or {}).get("content")
        if isinstance(content, list):
            content = "\n".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")
        text = SECRET.sub("[redacted]", NOISE.sub("", content or "")).strip()
        if text and not text.startswith("This session is being continued"):
            found.append((when(row.get("timestamp")), "AUTHOR" if row["type"] == "user" else "AGENT", text))
    return found


def shown(found, longest):
    def cut(who, text):
        if who == "AGENT" and len(text) > longest:
            return text[:longest] + " [message shortened]"
        return re.sub(r"(<pasted_content[^>]*>)(.*?)(</pasted_content)",
                      lambda m: m[1] + (m[2][:PASTE] + " [paste shortened]\n" if len(m[2]) > PASTE else m[2]) + m[3], text, flags=re.S)
    return "\n\n".join(f"[{n}] {time} {who}: {cut(who, text)}" for n, (time, who, text) in enumerate(found, 1))


def extract(run, source):
    """chat.txt is what everyone reads, author.txt is what the author typed. Both live in the run's own folder of the article."""
    path = locate(source)
    if path.suffix == ".jsonl":
        found = messages(path)
        longest = 1_000_000
        while len(text := shown(found, longest)) > LIMIT:
            longest = min(longest, 8000) * 3 // 4
            if longest < 200:
                raise SystemExit("the chat is too long even with the agent's messages shortened: split it")
        typed = "\n\n".join(said for _, who, said in found if who == "AUTHOR")
    else:
        text, typed = SECRET.sub("[redacted]", path.read_text(encoding="utf-8")), ""
        if len(text) > LIMIT:
            raise SystemExit(f"the chat is {len(text)} characters and {LIMIT} fit: split it")
    if len(text.split()) < 200:
        raise SystemExit(f"{path.name} has only {len(text.split())} words of conversation: is it the right chat?")
    run.keep("source", f"{path}\n{digest(text)}\n")
    (run.dir / "chat.txt").write_text(text, encoding="utf-8")
    run.keep("author.txt", typed)
    say(f"chat.txt: {len(text.split())} words, {len(text)} characters")
