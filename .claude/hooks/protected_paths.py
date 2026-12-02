#!/usr/bin/env python3
"""PreToolUse hook: back up the deny rules on files owned outside the feature team.

The deny rules in .claude/settings.json stop Claude's editor tools from
changing these paths. This hook covers the same paths for every tool,
including shell commands (sed -i, tee, cp, mv, redirects, python -c ...).
Reading them is fine; changing them is not.

Exit 2 refuses the action and explains the route to approval.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

PROTECTED = {
    "config/limits.yaml": "owned by Risk; changes go through a risk change ticket (RCT)",
    "CLAUDE.md": "team rulebook; changes go through a code-owner PR",
    "REVIEW.md": "reviewer standard; changes go through a code-owner PR",
    ".claude/": "agent controls; changes go through a code-owner PR",
    ".githooks/": "git hooks; changes go through a code-owner PR",
    ".github/": "CI and review pipeline; changes go through a code-owner PR",
    "ci/": "CI checks; changes go through a code-owner PR",
}

READ_ONLY = {"cat", "head", "tail", "less", "more", "grep", "rg", "wc", "ls", "file", "stat", "diff", "jq",
             "find", "tree", "ruff", "pyflakes", "pycodestyle", "shellcheck"}
READ_ONLY_GIT = {"diff", "log", "show", "status", "blame", "ls-files", "grep", "add", "commit", "push", "fetch",
                 "pull", "rev-parse", "branch", "switch"}


def refuse(path: str) -> int:
    print(f"Refused: {path} is {PROTECTED[match_key(path) or path]}. "
          "Read it if you need to, but do not change it in this session. "
          "If a change is needed, draft the request text for its owner instead.", file=sys.stderr)
    return 2


def match_key(path: str) -> str:
    for key in PROTECTED:
        if key.endswith("/"):
            if path == key.rstrip("/") or path.startswith(key):
                return key
        elif path == key:
            return key
    return ""


def mention_pattern(key: str) -> re.Pattern:
    name = re.escape(key.rstrip("/"))
    after = r"(?=/|(?![\w.\-]))" if key.endswith("/") else r"(?![\w.\-])"
    return re.compile(r"(?<![\w\-])" + name + after)


MENTIONS = {key: mention_pattern(key) for key in PROTECTED}


def relative(root: Path, raw: str) -> str:
    path = Path(raw)
    if not path.is_absolute():
        path = root / path
    try:
        return path.resolve().relative_to(root).as_posix()
    except ValueError:
        return ""


def check_file_tool(root: Path, tool_input: dict) -> int:
    raw = tool_input.get("file_path") or tool_input.get("notebook_path") or ""
    rel = relative(root, raw)
    return refuse(rel) if rel and match_key(rel) else 0


def check_bash(command: str) -> int:
    for part in re.split(r"&&|\|\||;|\n", command):
        words = part.split()
        if not words:
            continue
        mentioned = [key for key, pattern in MENTIONS.items() if pattern.search(part)]
        if not mentioned:
            continue
        writes = re.search(r"(^|[^0-9&])>{1,2}\s*\S", part) or "-i" in words or "--in-place" in words
        first = Path(words[0]).name
        if first == "git" and len(words) > 1 and words[1] in READ_ONLY_GIT and not writes:
            continue
        if first in READ_ONLY and not writes:
            continue
        if first == "python3" and len(words) > 1 and words[1].startswith("ci/") and not writes:
            continue  # running a CI check is fine
        return refuse(mentioned[0])
    return 0


def main() -> int:
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return 0
    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or ".").resolve()
    tool = event.get("tool_name", "")
    tool_input = event.get("tool_input", {})
    if tool == "Bash":
        return check_bash(tool_input.get("command", ""))
    if tool in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        return check_file_tool(root, tool_input)
    return 0


if __name__ == "__main__":
    sys.exit(main())
