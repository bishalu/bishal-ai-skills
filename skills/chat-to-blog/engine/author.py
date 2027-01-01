"""What the author really typed in this session. Approvals are looked up here, so nobody can approve for them."""
import datetime
import json

from state import PROJECTS, SESSION, plain


def said(since=0.0):
    """Every message or picked option from the author after `since`."""
    found = []
    for path in PROJECTS.glob(f"*/{SESSION}.jsonl") if SESSION else []:
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if row.get("type") != "user" or row.get("isMeta") or row.get("isSidechain") or row.get("isCompactSummary"):
                continue
            if datetime.datetime.fromisoformat(row.get("timestamp", "1970-01-01T00:00:00+00:00")).timestamp() < since:
                continue
            content = (row.get("message") or {}).get("content")
            parts = [content] if isinstance(content, str) else [b.get("text", "") for b in content or [] if isinstance(b, dict) and b.get("type") == "text"]
            picked = row.get("toolUseResult")
            if isinstance(picked, dict) and isinstance(picked.get("answers"), dict):
                parts += [str(a) for a in picked["answers"].values()]
            found += [p for p in parts if p and not p.startswith(("<task-notification", "<system-reminder", "Base directory for this skill"))]
    return found


def really(words, since=0.0):
    want = plain(words)
    return bool(want) and any(f" {want} " in f" {plain(message)} " for message in said(since))
