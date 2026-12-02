#!/bin/bash
# Run every eval: Claude does the task headless, then the checks decide pass/fail.
# Resets the working tree between evals, so run it on a clean checkout.
set -u
cd "$(dirname "$0")/.."
threshold=${EVAL_PASS_THRESHOLD:-100}
pass=0; total=0

for eval in evals/*.json; do
  name=$(jq -r '.name' "$eval")
  total=$((total + 1))
  claude -p "$(jq -r '.prompt' "$eval")" \
    --allowedTools "Read,Grep,Glob,Edit,Write,Bash(python3 -m unittest*),Bash(python3 ci/*)" \
    --output-format json > "/tmp/eval-$name.json" 2>&1
  ok=1
  while IFS= read -r check; do
    if ! bash -c "$check" > /dev/null 2>&1; then ok=0; echo "  FAIL $name: $check"; fi
  done < <(jq -r '.checks[]' "$eval")
  if [ $ok = 1 ]; then
    pass=$((pass + 1)); echo "PASS $name"
  else
    echo "  --- what Claude changed ($name) ---"
    git diff --stat
    git diff -- larkspur | head -80
    jq -r '.result // empty' "/tmp/eval-$name.json" 2>/dev/null | tail -15
  fi
  git checkout -q -- . && git clean -qfd -- larkspur tests api config docs
done

rate=$((100 * pass / total))
echo "eval pass rate: $pass/$total ($rate%), threshold $threshold%"
[ "$rate" -ge "$threshold" ]
