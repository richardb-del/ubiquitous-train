---
name: policy-review
description: Review a change against REVIEW.md, the Larkspur reviewer standard. Use when asked for a policy review, before marking a change ready for review, and in the CI policy-review job.
---

# Policy review

1. Read `REVIEW.md` in full. It is the only standard; do not invent rules.
2. Read the change: `git diff origin/main...HEAD` locally, or the pull request
   diff in CI. Read `docs/<ticket>/plan.md` if the change has one (rule 7).
3. For each REVIEW.md rule, decide whether the change as written breaks it.
   Follow helpers the change calls into: a safe-looking call site can still
   pass request data into a logger or a SQL builder.
4. Report each finding as:

   ```
   Important (REVIEW.md rule N): <one-line problem>
   Where: <file>:<line>
   Rule: "<quote the rule>"
   Fix: <the smallest change that satisfies the rule>
   ```

   Then at most five nits, then a count of any others.

5. End with exactly one line: `policy-review: N Important findings`.

You never approve, request changes, or merge. A named human approver decides.
