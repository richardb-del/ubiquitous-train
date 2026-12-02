#!/usr/bin/env python3
"""PreToolUse hook for file edits: during a fix task, existing tests are read-only.

Start the session with LARKSPUR_FIX_TASK=1 to switch this on. Claude may add
new test files (to reproduce the bug first) but may not change a test file that
already exists on the base branch, so it cannot weaken the check on its own fix.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path


def main() -> int:
    if os.environ.get("LARKSPUR_FIX_TASK") != "1":
        return 0
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return 0
    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or ".").resolve()
    raw = event.get("tool_input", {}).get("file_path", "")
    if not raw:
        return 0
    path = Path(raw) if Path(raw).is_absolute() else root / raw
    try:
        rel = path.resolve().relative_to(root).as_posix()
    except ValueError:
        return 0
    if not rel.startswith("tests/"):
        return 0
    base = os.environ.get("LARKSPUR_BASE", "origin/main")
    exists_on_base = subprocess.run(
        ["git", "cat-file", "-e", f"{base}:{rel}"], cwd=root, capture_output=True
    ).returncode == 0
    if exists_on_base:
        print(f"Refused: {rel} exists on {base}, and this is a fix task. Fix the code, not the test. "
              "Add a new test file if you need to reproduce the bug.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
