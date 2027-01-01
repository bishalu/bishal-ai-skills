"""Claude Code hooks: `hook` when Claude tries to stop, `guard` before a tool runs. Both act only while an article is open."""
import json
import re
import sys

from state import digest, plain, say
from steps import waiting, where

PATIENCE = 3
OWN = re.compile(r"\.run\b|\.chat-to-blog\b")
QUIET = re.compile(r"\d?>\s*/dev/null|\d>&\d")
WRITES = re.compile(r">|\b(rm|mv|cp|tee|touch|truncate|ln|dd|rsync|python3?|node|perl|ruby)\b|\bsed\b[^|;]*\s-\w*i")
RUN_ON = 8  # words in a row from the draft


def event():
    return json.loads(sys.stdin.read() or "{}")


def stop(run):
    """Send Claude back while work is owed. A question gets through, after one reminder that the chat may hold the answer."""
    now = event()
    if not run or now.get("background_tasks"):
        return
    step, owed = where(run)
    if not step or waiting(owed):
        return
    listed = "\n".join(f"- {o}" for o in owed[:8])
    asking = (now.get("last_assistant_message") or "").rstrip().rstrip("*_`)").endswith("?")
    place = f"{'asked' if asking else 'owed'} {digest(step + listed)}"
    count, _, seen = run.kept("stops").partition("\n")
    tries = int(count) + 1 if seen == place else 1
    run.keep("stops", f"{tries}\n{place}")
    if asking and tries == 1:
        say(json.dumps({"decision": "block", "reason": f"{run.name} is at step {step}. Before you ask the author, look for the answer in chat.txt and notes.md: they dislike being "
                                                       "asked what the chat already says. If it isn't there, ask again and it will go through."}))
    elif asking or tries > PATIENCE:
        why = "is waiting for you" if asking else f"NOT FINISHED, stuck after {PATIENCE} tries"
        say(json.dumps({"systemMessage": f"{run.name}: {why}, at step {step}:\n{listed}"}))
    else:
        say(json.dumps({"decision": "block", "reason": f"{run.name} is at step {step}:\n{listed}\nRun check.py next and do that step. If the author dropped the article: "
                                                       "check.py close \"their words\"."}))


def from_draft(run, text):
    """True when the text carries a stretch of the draft, or points at one."""
    if re.search(rf"\b{re.escape(run.name)}/\S*\.md\b|\b(draft|plain)\.md\b", text):
        return True
    words, asked = plain(run.text("draft.md")).split(), f" {plain(text)} "
    return any(f" {' '.join(words[n:n + RUN_ON])} " in asked for n in range(max(0, len(words) - RUN_ON + 1)))


def refusal(run, tool, given):
    """Why this call would let the run judge or approve itself, or an empty string."""
    if tool in ("Write", "Edit", "NotebookEdit") and OWN.search(str(given.get("file_path") or given.get("notebook_path") or "")):
        return "The script writes this from what the judges and the author said. To change a verdict, change the line and ask the judge again."
    if tool == "Bash":
        for part in re.split(r"&&|\|\||;|\n", str(given.get("command", ""))):
            bare = QUIET.sub("", part)
            if "check.py" not in bare and OWN.search(bare) and WRITES.search(bare):
                return "Files in .run/ are never written, moved or deleted by hand. Reading them is fine."
            if re.search(r"\bclaude\b[^|]*\s(-p|--print)\b", bare):
                return "While an article is open, judges start only through check.py judge, so that nobody can tell one what to think."
    if tool in ("Agent", "Task") and from_draft(run, f"{given.get('description', '')} {given.get('prompt', '')}"):
        return "A subagent can see this conversation, so it is no judge of the draft. Use check.py judge, or check.py compare for versions. Research is fine."
    return ""


def guard(run):
    now = event()
    why = refusal(run, now.get("tool_name", ""), now.get("tool_input") or {}) if run else ""
    if why:
        say(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": why}}))
