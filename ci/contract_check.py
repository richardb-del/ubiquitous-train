#!/usr/bin/env python3
"""Fail if the routes registered in larkspur/app.py differ from api/contract.json."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from larkspur.app import ROUTES  # noqa: E402


def main() -> int:
    contract = json.loads((ROOT / "api" / "contract.json").read_text())
    declared = {(r["method"], r["path"]) for r in contract["routes"]}
    registered = set(ROUTES)
    problems = []
    for method, path in sorted(registered - declared):
        problems.append(f"FAIL: {method} {path} is registered in larkspur/app.py but not in api/contract.json")
    for method, path in sorted(declared - registered):
        problems.append(f"FAIL: {method} {path} is in api/contract.json but not registered in larkspur/app.py")
    if problems:
        print("\n".join(problems))
        return 1
    print(f"OK: {len(registered)} routes match api/contract.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
