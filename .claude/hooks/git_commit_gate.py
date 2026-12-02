#!/usr/bin/env python3
"""PreToolUse hook for Bash: keep credentials out of commits.

Runs before every Bash command Claude issues. When a command contains a git
commit, it:

1. refuses --no-verify (and its short form) and anything that points git at a
   different hooks path, config or index, so the plain git pre-commit hook
   always runs;
2. scans what the commit could contain with ci/secret_scan.py, the same
   scanner the git hook and CI use: the staged changes, plus the files a
   `git add` or `commit -a` in the same command is about to stage.

Exit 2 refuses the command, and stderr is shown to Claude as the reason.
Anything that stops the scan from finishing refuses as well (fail closed).
"""
from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

GIT_OVERRIDES = re.compile(
    r"(core\.hooksPath|GIT_(CONFIG|DIR|INDEX_FILE|WORK_TREE)\w*\s*=|--git-dir|--work-tree|\bgit\s+-c\b)",
    re.IGNORECASE,
)


def refuse(reason: str) -> int:
    print(reason, file=sys.stderr)
    return 2


def segments(command: str) -> list[list[str]]:
    """Split a shell command into simple commands, as lists of words."""
    parts = re.split(r"&&|\|\||;|\||\n|\$\(|`", command)
    result = []
    for part in parts:
        try:
            words = shlex.split(part, posix=True)
        except ValueError:
            words = part.split()
        if words:
            result.append(words)
    return result


def git_subcommand(words: list[str]) -> tuple[str, list[str]]:
    """Return (subcommand, args) for a git invocation, or ("", [])."""
    while words and "=" in words[0] and not words[0].startswith("-"):
        words = words[1:]  # leading VAR=value assignments
    if not words or Path(words[0]).name != "git":
        return "", []
    args = words[1:]
    while args and args[0].startswith("-"):
        args = args[2:] if args[0] in ("-C", "-c") else args[1:]
    return (args[0], args[1:]) if args else ("", [])


def skips_hooks(args: list[str]) -> bool:
    for arg in args:
        if arg == "--no-verify" or (re.fullmatch(r"-[A-Za-z]+", arg) and "n" in arg):
            return True
    return False


def files_the_commit_may_add(root: Path, segs: list[list[str]]) -> list[str]:
    files: set[str] = set()

    def git_lines(*args: str) -> list[str]:
        out = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=True).stdout
        return [line for line in out.splitlines() if line]

    for words in segs:
        sub, args = git_subcommand(words)
        if sub == "add":
            paths = [a for a in args if not a.startswith("-")]
            if any(a in ("-A", "--all", "-u", "--update") for a in args) or "." in paths or not paths:
                files.update(git_lines("ls-files", "--modified", "--others", "--exclude-standard"))
            else:
                files.update(git_lines("ls-files", "--modified", "--others", "--exclude-standard", "--", *paths))
        elif sub == "commit" and any(a in ("-a", "--all") or re.fullmatch(r"-[a-zA-Z]*a[a-zA-Z]*", a) for a in args):
            files.update(git_lines("ls-files", "--modified"))
    return sorted(f for f in files if (root / f).is_file())


def gate(root: Path, command: str, segs: list[list[str]]) -> int:
    commits = [git_subcommand(w) for w in segs]
    commit_args = [args for sub, args in commits if sub == "commit"]
    if not commit_args:
        return 0
    if GIT_OVERRIDES.search(command):
        return refuse("Refused: overriding git's hooks, config, index or work tree skips the pre-commit hook. "
                      "Run git without them.")
    if any(skips_hooks(args) for args in commit_args):
        return refuse("Refused: --no-verify skips the pre-commit credential scan. "
                      "Commit without it; if the scan is wrong, say so and a person will look.")

    scanner = root / "ci" / "secret_scan.py"
    if not scanner.exists():
        return refuse("Refused: ci/secret_scan.py is missing, so the commit cannot be checked.")
    try:
        files = files_the_commit_may_add(root, segs)
        result = subprocess.run(
            [sys.executable, str(scanner), "--staged", *files],
            cwd=root, capture_output=True, text=True, timeout=60,
        )
    except (subprocess.SubprocessError, OSError) as error:
        return refuse(f"Refused: the credential scan did not finish ({error}).")
    if result.returncode == 0:
        return 0
    findings = result.stderr.strip() or "credential pattern found"
    if result.returncode != 1:
        return refuse(f"Refused: the credential scan did not finish: {findings}")
    return refuse(
        "Commit refused, the change contains what looks like a credential:\n"
        f"{findings}\n"
        "Credentials are never committed. Keep the real value in the untracked config file "
        "and add that file to .gitignore."
    )


def main() -> int:
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return refuse("Refused: commit gate received unreadable hook input.")
    if event.get("tool_name") != "Bash":
        return 0
    command = event.get("tool_input", {}).get("command", "")
    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or ".").resolve()
    return gate(root, command, segments(command))


if __name__ == "__main__":
    sys.exit(main())
