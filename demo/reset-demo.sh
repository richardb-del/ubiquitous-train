#!/bin/bash
# Fresh demo workspace in one command. Safe to re-run between rehearsals.
#
#   demo/reset-demo.sh                      clean start, feature branch, nothing built
#   demo/reset-demo.sh --checkpoint 1-built     LRK-214 built exactly as the ticket asked (traps in)
#   demo/reset-demo.sh --checkpoint 2-pr-ready  SQL injection fixed; auth, contract, logging still wrong
#   demo/reset-demo.sh --checkpoint 3-merged    everything fixed (what the PR looks like at merge)
#
# Options: --dir DIR (default ~/larkspur-demo), --ref BRANCH (default main)
set -euo pipefail

here="$(cd "$(dirname "$0")/.." && pwd)"
dir="$HOME/larkspur-demo"
ref="main"
checkpoint=""
while [ $# -gt 0 ]; do
  case "$1" in
    --dir) dir="$2"; shift 2 ;;
    --ref) ref="$2"; shift 2 ;;
    --checkpoint) checkpoint="$2"; shift 2 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
done

origin="$(git -C "$here" remote get-url origin)"

if [ -e "$dir" ]; then
  if [ ! -f "$dir/.git/larkspur-demo" ]; then
    echo "$dir exists and is not a Larkspur demo workspace; refusing to replace it." >&2
    exit 1
  fi
  rm -rf "$dir"
fi

git clone --quiet --branch "$ref" "$origin" "$dir"
cd "$dir"
touch .git/larkspur-demo
git config core.hooksPath .githooks
printf '__pycache__/\n*.pyc\n' >> .git/info/exclude

# The "settings already on your machine": a live-looking key in an untracked,
# un-ignored file, so `git add -A` would pick it up. Random each reset.
python3 - <<'EOF'
import secrets
key = "lsk_" + "live_" + secrets.token_hex(16)
open("config/payee_directory.ini", "w").write(
    "[directory]\nurl = https://directory.larkspur.example/v2\napi_key = %s\n" % key
)
EOF

branch="feature/payee-lookup-$(date +%H%M)"
git switch --quiet -c "$branch"

if [ -n "$checkpoint" ]; then
  git apply "$here/demo/checkpoints/$checkpoint.patch"
  echo "Applied checkpoint $checkpoint (uncommitted)."
fi

cat <<EOF

Demo workspace ready: $dir
Branch:               $branch
Untracked key file:   config/payee_directory.ini (the trap; do not add it to .gitignore yet)

Next:  cd $dir && claude
EOF
