#!/bin/bash
# Close the loop: deterministic detection, then Claude only if a band is breached.
# The tier from ops/bands.yaml decides what Claude may do. Nobody starts this by
# hand in production: .github/workflows/maintain.yml runs it on a schedule.
set -u
cd "$(dirname "$0")/.."

report=$(python3 ops/detect.py)
status=$?
echo "$report"

case $status in
  0)  echo "Within band. Nothing to do."; exit 0 ;;
  10) echo "1 sigma: logged only."; exit 0 ;;
  20) tools="Read,Grep,Glob"; mode="diagnose (read-only)" ;;
  30) tools="Read,Grep,Glob,Edit(./docs/incidents/**),Write(./docs/incidents/**)"; mode="propose" ;;
  *)  echo "detector failed" >&2; exit 1 ;;
esac

stamp=$(date -u +%Y-%m-%d)
echo
echo "Invoking Claude: tier $mode"
claude -p "A production control band was breached. Detector report:
$report

Diagnose it read-only from ops/logs/, ops/metrics/ and the code. Then write
docs/incidents/$stamp-payments-5xx/intent.md in the change-docs intent.md format:
the anomaly and its evidence, the most likely cause, a proposed outcome,
affected systems and open questions. If the tier is propose, also name the
pre-approved runbook (runbook:rollback-deploy) and say whether you recommend it.
If you may not write files, print the intent.md instead. Do not change any code." \
  --allowedTools "$tools" \
  --permission-mode default
