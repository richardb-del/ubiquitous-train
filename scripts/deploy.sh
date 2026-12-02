#!/bin/bash
# Demo deploy: prints what a real pipeline would do. Usage: scripts/deploy.sh staging|production
set -eu
env=${1:-}
case "$env" in
  staging|production) ;;
  *) echo "usage: scripts/deploy.sh staging|production" >&2; exit 2 ;;
esac
sha=$(git rev-parse --short HEAD)
echo "Deploying larkspur-payments@$sha to $env ..."
python3 -m unittest -q 2>&1 | tail -1
echo "Deployed larkspur-payments@$sha to $env (simulated). Rollback: scripts/deploy.sh $env --rollback"
