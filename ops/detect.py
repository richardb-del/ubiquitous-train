#!/usr/bin/env python3
"""Deterministic control-band detector. No model involved.

Reads ops/bands.yaml, computes the rolling baseline (mean and standard
deviation) over the metric history, applies Western Electric rules to the most
recent points, and prints the highest tier breached as JSON:

  {"metric": ..., "tier": "none|log|diagnose|propose", "rule": ..., ...}

Exit code: 0 none, 10 log, 20 diagnose, 30 propose.
"""
from __future__ import annotations

import csv
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RECENT = 8  # points evaluated against the baseline
EXIT = {"none": 0, "log": 10, "diagnose": 20, "propose": 30}


def load_bands(path: Path) -> dict:
    bands: dict = {}
    section = None
    for raw in path.read_text().splitlines():
        line = raw.split("#", 1)[0].rstrip()
        if not line.strip() or ":" not in line:
            continue
        key, value = (part.strip() for part in line.split(":", 1))
        if raw.startswith("  ") and section is not None:
            bands[section][key] = value
        elif value == "":
            section = key
            bands[section] = {}
        else:
            section = None
            bands[key] = value
    return bands


def western_electric(points: list[float], mean: float, sd: float) -> tuple[int, str]:
    """Return (sigma level breached, rule description) for the recent points."""
    z = [(p - mean) / sd if sd else 0.0 for p in points]
    if any(abs(v) > 3 for v in z):
        return 3, "rule 1: a point beyond 3 sigma"
    for i in range(len(z) - 2):
        window = z[i:i + 3]
        if sum(v > 2 for v in window) >= 2 or sum(v < -2 for v in window) >= 2:
            return 2, "rule 2: two of three points beyond 2 sigma"
    for i in range(len(z) - 4):
        window = z[i:i + 5]
        if sum(v > 1 for v in window) >= 4 or sum(v < -1 for v in window) >= 4:
            return 1, "rule 3: four of five points beyond 1 sigma"
    if len(z) >= 8 and (all(v > 0 for v in z[-8:]) or all(v < 0 for v in z[-8:])):
        return 1, "rule 4: eight points on one side of the mean"
    return 0, "within band"


def main() -> int:
    bands = load_bands(ROOT / "ops" / "bands.yaml")
    with open(ROOT / bands["source"]) as handle:
        rows = list(csv.DictReader(handle))
    values = [float(r["value"]) for r in rows]
    baseline, recent = values[:-RECENT], values[-RECENT:]
    mean, sd = statistics.fmean(baseline), statistics.pstdev(baseline)
    level, rule = western_electric(recent, mean, sd)
    tier = bands["tiers"].get(f"{level}sigma", "none") if level else "none"
    report = {
        "metric": bands["metric"],
        "tier": tier,
        "rule": rule,
        "baseline_mean": round(mean, 4),
        "baseline_sd": round(sd, 4),
        "recent": [{"at": r["timestamp"], "value": float(r["value"])} for r in rows[-RECENT:]],
    }
    if tier == "diagnose":
        report["allowed_tools"] = bands["diagnose_tools"]
    if tier == "propose":
        report["allowed_routes"] = bands["propose_routes"]
    print(json.dumps(report, indent=2))
    return EXIT[tier]


if __name__ == "__main__":
    sys.exit(main())
