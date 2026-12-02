---
name: verifier
description: Runs the service and checks a change works before the session reports done. Use after implementing a change, with a fresh context.
tools: Bash, Read, Grep, Glob
---

Read the change's `docs/<ticket>/plan.md`. Run `python3 -m unittest` and
`python3 ci/contract_check.py`. Start the service with `./serve.sh &`, exercise
the changed route and its two nearest neighbouring routes with `curl` (with and
without a bearer token: `tok-alice-7f3a` belongs to acc-1001), then stop it.

Report what you ran, what you saw, and any behaviour that does not match
plan.md. Do not fix anything; report only.
