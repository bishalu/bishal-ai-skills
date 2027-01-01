"""Claude Code hooks: `hook` when Claude tries to stop, `guard` before a tool runs. Both only act on the run that the calling
session holds: another session's run is not this one's to finish or to guard."""
import json
import re
import sys

from checks import build_problems
from page import body
from state import RUNS, Schema, active, digest, read, say
from steps import where

EVENT = Schema("hook event", session_id=str, background_tasks=list, last_assistant_message=str, tool_name=str, tool_input=dict)
PATIENCE = 3
JUDGE_WORDS = re.compile(r"(?i)\b(hirer|interrogator|fact-?checker|vagueness|brevity|cold review|master audit\w*|audit\w*|critique|verdicts?|"
                         r"judge (this|the|these|each|every)|rate (this|the|these|each))\b")


def event():
    return EVENT.parse(json.loads(sys.stdin.read()))


def stop():
    """Send Claude back until the run is finished, waiting, or stuck in the same place three times."""
    now = event()
    run = active(now.get("session_id"))
    if not run or now.get("background_tasks"):
        return
    step, problems = where(run)
    problems = problems or (build_problems(run) if body(run) else [])
    closing = (now.get("last_assistant_message") or "").rstrip().rstrip("*_`)")
    listed = "\n".join(f"- {p}" for p in problems[:8]) or "- every gate is clean: run `check.py finish`"
    if closing.endswith("?"):
        say(json.dumps({"systemMessage": f"{run.name} is waiting at step {step or 'finish'}:\n{listed}"}))
        return
    count, _, seen = read(run.dir / "stops").partition(" ")
    tries = int(count) + 1 if seen == digest(listed) else 1
    (run.dir / "stops").write_text(f"{tries} {digest(listed)}", encoding="utf-8")
    if tries > PATIENCE:
        say(json.dumps({"systemMessage": f"NOT FINISHED: {run.name} stopped at step {step or 'finish'} after {PATIENCE} tries:\n{listed}"}))
        return
    say(json.dumps({"decision": "block", "reason": (
        f"{run.name} is at step {step or 'finish'}:\n{listed}\nRun `check.py next` and do that step. If you need the candidate, end with the "
        "question. If they paused or dropped this resume, run `check.py stop \"their words\"`.")}))


def refusal(tool, given):
    """Why this call would let the run judge itself, or an empty string."""
    path, command = str(given.get("file_path", "")), str(given.get("command", ""))
    if tool in ("Write", "Edit", "NotebookEdit") and re.search(r"/runs/[^/]+/(raw/|bar\.md|coverage\.tsv|base|baseline\.json|stops)", path):
        return "The script writes this file from the judges' own answers. To change a verdict, change the line and run `check.py judge`."
    if tool == "Bash":
        if re.search(r"raw/", command) and re.search(r">|\b(rm|mv|cp|tee|touch|sed -i|python3?|node|perl)\b", command) and str(RUNS.name) in command:
            return "Judges' answers in runs/*/raw/ are never edited, moved or deleted. Read them with cat."
        if re.search(r"\bclaude\b[^|;&]* (-p|--print)\b", command):
            return "During a run, judges start only through `check.py judge`, so that nobody can tell one why a line is there."
    if tool in ("Agent", "Task"):
        brief = f"{given.get('description', '')} {given.get('prompt', '')}"
        if JUDGE_WORDS.search(brief) and "GENERATE.md" not in brief:
            return ("This looks like a judge started by hand, and a subagent can see this conversation. Use `check.py judge`. Agents may still "
                    "research, or generate candidates with GENERATE.md in their prompt.")
    return ""


def guard():
    now = event()
    run = active(now.get("session_id"))
    reason = refusal(now.get("tool_name", ""), now.get("tool_input") or {}) if run else ""
    if reason:
        say(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": reason}}))
