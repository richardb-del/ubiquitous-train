#!/usr/bin/env python3
"""Credential scanner shared by Claude's commit hook, the git pre-commit hook and CI.

Usage:
  secret_scan.py --staged [FILE ...]   scan staged changes, plus whole FILEs
  secret_scan.py --base REF            scan lines added since REF (CI)
  secret_scan.py FILE ...              scan whole files

Exit 0: clean. Exit 1: findings (printed to stderr). Exit 2: scan error.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

PATTERNS = [
    ("private key block", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----")),
    ("AWS access key id", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("Anthropic API key", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}")),
    ("Larkspur directory API key", re.compile(r"\blsk_live_[0-9a-f]{32}\b")),
    (
        "credential assignment",
        re.compile(
            r"(?i)\b(api[_-]?key|secret|password|access[_-]?token|auth[_-]?token)\b"
            r"\s*[:=]\s*['\"]?([A-Za-z0-9_\-./+]{16,})['\"]?"
        ),
    ),
]

PLACEHOLDERS = {"REPLACE_ME", "CHANGE_ME", "your-key-here", "<redacted>", "xxxxxxxxxxxxxxxx"}
SKIP_SUFFIXES = {".png", ".jpg", ".gif", ".pdf", ".zip"}


def scan_text(path: str, lines: list[tuple[int, str]]) -> list[str]:
    findings = []
    for number, line in lines:
        for label, pattern in PATTERNS:
            match = pattern.search(line)
            if not match:
                continue
            value = match.group(match.lastindex or 0)
            if value in PLACEHOLDERS:
                continue
            findings.append(f"{path}:{number}: looks like a {label}")
            break
    return findings


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def added_lines(diff: str) -> dict[str, list[tuple[int, str]]]:
    files: dict[str, list[tuple[int, str]]] = {}
    current, number = None, 0
    for line in diff.splitlines():
        if line.startswith("+++ "):
            current = line[6:] if line.startswith("+++ b/") else None
        elif line.startswith("@@"):
            hunk = re.search(r"\+(\d+)", line)
            number = int(hunk.group(1)) - 1 if hunk else 0
        elif current and line.startswith("+"):
            number += 1
            files.setdefault(current, []).append((number, line[1:]))
        elif current and not line.startswith("-"):
            number += 1
    return files


def scan_file(name: str) -> list[str]:
    path = ROOT / name
    if path.suffix in SKIP_SUFFIXES or not path.is_file():
        return []
    text = path.read_text(errors="replace").splitlines()
    return scan_text(name, list(enumerate(text, start=1)))


def main(argv: list[str]) -> int:
    findings: list[str] = []
    try:
        if argv[:1] == ["--staged"]:
            for name, lines in added_lines(git("diff", "--cached", "-U0", "--no-color")).items():
                findings += scan_text(name, lines)
            for name in argv[1:]:
                findings += scan_file(name)
        elif argv[:1] == ["--base"] and len(argv) == 2:
            base = git("merge-base", argv[1], "HEAD").strip()
            for name, lines in added_lines(git("diff", base, "HEAD", "-U0", "--no-color")).items():
                findings += scan_text(name, lines)
        elif argv:
            for name in argv:
                findings += scan_file(name)
        else:
            print(__doc__, file=sys.stderr)
            return 2
    except (subprocess.CalledProcessError, OSError) as error:
        print(f"secret scan could not run: {error}", file=sys.stderr)
        return 2

    findings = sorted(set(findings))
    for finding in findings:
        print(finding, file=sys.stderr)
    if findings:
        return 1
    print("secret scan: clean")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
