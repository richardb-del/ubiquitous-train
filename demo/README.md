# AI-native SDLC demo kit (Larkspur Bank)

A fictional payments service with the full playbook control stack, plus one
ticket with planted traps for a 45-minute live demo.

- [SETUP.md](SETUP.md): one-time setup (apply the patch, merge, rules, accounts)
- [RUNSHEET.md](RUNSHEET.md): the 45-minute run of show with exact prompts and fallbacks
- `reset-demo.sh`: fresh workspace in `~/larkspur-demo`, optionally at a checkpoint
- `checkpoints/`: `1-built` (traps in), `2-pr-ready` (SQL injection fixed), `3-merged` (all fixed)

## What lives where

| Stage         | Files                                                                                                                                                                                    |
| ------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Plan / Design | `requests/LRK-214-payee-lookup.md`, `.claude/skills/change-docs/`                                                                                                                        |
| Build         | `CLAUDE.md`, `.claude/settings.json`, `.claude/skills/`, `.claude/agents/verifier.md`, `.claude/hooks/`                                                                                  |
| Test          | `tests/`, `.claude/hooks/protect_tests.py`, `evals/`, `.github/workflows/agent-evals.yml`                                                                                                |
| Deploy        | `REVIEW.md`, `.githooks/pre-commit`, `ci/`, `.github/workflows/{ci,code-review,policy-review,claude}.yml`, `.github/CODEOWNERS`, `.claude/hooks/production-gate.sh`, `scripts/deploy.sh` |
| Maintain      | `ops/bands.yaml`, `ops/detect.py`, `ops/simulate.py`, `ops/respond.sh`, `.github/workflows/maintain.yml`                                                                                 |

The service: `./serve.sh` (port 8080), `python3 -m unittest`. Test tokens:
`tok-alice-7f3a` (acc-1001), `tok-bob-91c2` (acc-1002).
