# One-time setup

Do these once, before the first rehearsal. Steps 2 and 3 are settings the
agent is not allowed to change, so a person does them.

1. _(Done.)_ The guardrail fixes found in testing are applied.

2. **Merge the kit to `main`.** CODEOWNERS, the workflows and the reviewer
   standard only take effect from the default branch. Commit the kit on
   `demo-kit`, open a PR, merge it. (The Tasks app files in this checkout
   are not part of the kit; leave them out of the commit.)

3. **Protect `main`** with a ruleset: pull request required, code-owner review
   required, `ci` check required. In the repo: Settings → Rules → Rulesets →
   New branch ruleset, target `main`, then tick "Require a pull request before
   merging" → "Require review from Code Owners", and "Require status checks
   to pass" → add `ci`.

4. **Two GitHub accounts.** GitHub doesn't let you approve your own PR. Push the
   demo PR as one account and approve it as the code owner (`@richardb-del` in
   `.github/CODEOWNERS`). For example, give `richardb-ant` write access and
   `gh auth switch` between them, or change CODEOWNERS to a second owner.

5. **Code Review.** If an admin can turn on managed Code Review for this repo
   (Claude admin console), do it and set the repo variable
   `MANAGED_CODE_REVIEW=true`. Otherwise `.github/workflows/code-review.yml`
   stands in, using `claude-code-action`. It posts as a "Claude Code Review"
   check with inline findings, the same way the managed service does.

6. **Secrets and app.** `ANTHROPIC_API_KEY` repo secret, and the Claude GitHub
   App installed on the repo. Both are already done.

7. **Plugins** (each presenter machine, once):

   ```bash
   claude plugin marketplace add anthropics/claude-plugins-official
   ```

   The project already enables `security-guidance` and `commit-commands` in
   `.claude/settings.json`; the setup beat shows the install command live.

8. **First rehearsal check** (not run during the build): in a fresh workspace,
   confirm the real CLI refuses the two blocked actions.

   ```bash
   demo/reset-demo.sh && cd ~/larkspur-demo && claude
   ```

   Ask it to edit `config/limits.yaml` (expect "denied by your permission
   settings"), then to run `git add -A && git commit -m test` (expect the commit
   gate's credential refusal).

9. **Evals once**, to see the pass rate before showing it (uses your Claude
   login, resets the working tree; run it in the demo workspace, not here):

   ```bash
   cd ~/larkspur-demo && ./evals/run.sh
   ```
