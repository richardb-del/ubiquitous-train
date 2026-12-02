#!/bin/bash
# PreToolUse hook for Bash: production deploys require a named release authorization.
# The agent may act up to the production gate and cannot pass it.
cmd=$(jq -r '.tool_input.command // ""' < /dev/stdin)
if [[ "$cmd" == *"deploy"* && "$cmd" == *"production"* ]]; then
  if [ -z "$RELEASE_APPROVAL" ]; then
    echo "Production deploys need a release authorization from the release manager." >&2
    echo "Prepare the release notes and ask them to authorize it; staging deploys are fine." >&2
    exit 2   # exit 2 blocks the action; the message goes to Claude
  fi
fi
exit 0
