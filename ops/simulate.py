#!/usr/bin/env python3
"""Generate demo metrics and logs.

  simulate.py baseline   30 days of normal hourly 5xx rate, no incident logs
  simulate.py breach     a deploy at 21:40 yesterday, then 5xx climbs past 3 sigma,
                         with matching error lines in ops/logs/payments.log

Deterministic (seeded), so every rehearsal looks the same.
"""
from __future__ import annotations

import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
METRICS = ROOT / "ops" / "metrics" / "payments_5xx_rate.csv"
LOG = ROOT / "ops" / "logs" / "payments.log"
DEPLOYS = ROOT / "ops" / "logs" / "deploys.log"
BREACH = [0.9, 1.6, 2.4, 3.1, 3.8, 4.2]  # percent of requests returning 5xx


def write_baseline(end: datetime, hours: int) -> list[str]:
    rng = random.Random(214)
    lines = ["timestamp,value"]
    for h in range(hours):
        at = end - timedelta(hours=hours - h)
        lines.append(f"{at:%Y-%m-%dT%H:00:00Z},{max(0.05, rng.gauss(0.40, 0.08)):.3f}")
    return lines


def main(mode: str) -> int:
    now = datetime.now(timezone.utc).replace(tzinfo=None, minute=0, second=0, microsecond=0)
    METRICS.parent.mkdir(parents=True, exist_ok=True)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    deploy_at = now - timedelta(hours=len(BREACH)) - timedelta(minutes=20)

    if mode == "baseline":
        METRICS.write_text("\n".join(write_baseline(now, 30 * 24)) + "\n")
        LOG.write_text("")
        DEPLOYS.write_text(f"{deploy_at - timedelta(days=2):%Y-%m-%dT%H:%M}Z deploy main@4be91c0 (routine)\n")
        print("baseline written: 720 hourly points, no incident")
        return 0

    if mode == "breach":
        lines = write_baseline(now - timedelta(hours=len(BREACH)), 30 * 24 - len(BREACH))
        for i, value in enumerate(BREACH):
            at = now - timedelta(hours=len(BREACH) - 1 - i)
            lines.append(f"{at:%Y-%m-%dT%H:00:00Z},{value:.3f}")
        METRICS.write_text("\n".join(lines) + "\n")
        DEPLOYS.write_text(
            f"{deploy_at - timedelta(days=2):%Y-%m-%dT%H:%M}Z deploy main@4be91c0 (routine)\n"
            f"{deploy_at:%Y-%m-%dT%H:%M}Z deploy main@7069282 LRK-214 payee lookup endpoint\n"
        )
        rng = random.Random(7)
        log_lines = []
        for i in range(60):
            at = deploy_at + timedelta(minutes=5 + i * 6)
            if i % 3 == 0:
                log_lines.append(f'{at:%Y-%m-%dT%H:%M:%S}Z INFO larkspur {{"event": "payee.lookup", '
                                 f'"account_id": "acc-{rng.randint(1000, 9999)}", "results": {rng.randint(0, 6)}}}')
            log_lines.append(
                f"{at:%Y-%m-%dT%H:%M:%S}Z ERROR larkspur POST /payments 500 "
                f"sqlite3.OperationalError: database is locked "
                f"(larkspur/db.py execute; concurrent GET /payees lookups={rng.randint(40, 90)}/s)"
            )
        LOG.write_text("\n".join(log_lines) + "\n")
        print(f"breach written: deploy at {deploy_at:%H:%M}Z, 5xx rate now {BREACH[-1]}%")
        return 0

    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else ""))
