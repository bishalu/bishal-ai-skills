#!/usr/bin/env python3
"""Runs engine/. `python3 -I check.py` with a wrong command prints the commands. See engine/__main__.py."""
import runpy
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
# When the Stop hook breaks it must not wave Claude through, so it exits 2, which blocks; three times, then it lets the user have the turn.
# The guard fails open, or it would block its own repair.
STOPPING = sys.argv[1:2] == ["hook"]
TRIES = Path(tempfile.gettempdir()) / f"evolve-into-role-broken-{Path(__file__).resolve().parent.stat().st_ino}"


def broken(why):
    tries = (len(TRIES.read_text(encoding="utf-8")) if TRIES.exists() else 0) + 1
    TRIES.write_text("x" * tries, encoding="utf-8")
    sys.stderr.write(f"The resume run cannot be checked, so it is NOT FINISHED: {why}\nFix the file or the engine. If the candidate dropped this resume: "
                     "check.py stop \"their words\".\n")
    sys.exit(2 if tries <= 3 else 1)


try:
    runpy.run_path(str(Path(__file__).resolve().parent / "engine"), run_name="__main__")
except SystemExit as stop:
    if stop.code and STOPPING:
        broken(stop.code)
    raise
except (ArithmeticError, AttributeError, ImportError, LookupError, OSError, SyntaxError, TypeError, ValueError) as error:
    if not STOPPING:
        raise
    broken(repr(error))
if STOPPING:
    TRIES.unlink(missing_ok=True)
