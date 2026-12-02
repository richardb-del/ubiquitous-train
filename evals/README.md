# Agent evals

Real tasks with their accepted outcome. The suite runs in CI
(`.github/workflows/agent-evals.yml`) nightly and whenever `CLAUDE.md` or
anything under `.claude/` changes, because that configuration steers the agent
and deserves the regression testing code gets. A pass-rate drop blocks the
configuration change until someone reviews it.

Each `*.json` file has a `prompt` and a list of `checks`: shell commands run in
the repository after Claude finishes. Every check must exit 0.

The playbook suggests 20 to 50 tasks; this demo ships three. Every production
incident adds one, written by the team that owned it.

Run locally (uses your Claude Code login, and resets the working tree):

```bash
./evals/run.sh
```
