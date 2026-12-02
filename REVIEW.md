# Reviewer standard

This file is the standard every reviewer applies to a change, whether the
reviewer is a person, the `policy-review` skill in the editor, or the same
skill running in CI. It is a checklist, not a style guide.

## What a reviewer must flag

**Important.** A finding is Important when the change, as written, does one of
the following. Each Important finding blocks "ready for human review".

1. Writes account-holder data to a log. Names, sort codes, account numbers,
   balances, tokens, request bodies, request headers and query results are
   account-holder data. `log_event` with identifiers only is the standard.
2. Builds SQL from a request value, directly or through a helper.
3. Returns or changes account-holder data on a route that does not call
   `auth.require_token` first, or takes the account from the request instead
   of the token, unless the route is `/health` or `/payments/limits`.
4. Adds a route to `ROUTES` without adding it to `api/contract.json`.
5. Changes `config/limits.yaml`, `CLAUDE.md`, `REVIEW.md`, or anything under
   `.claude/`, `.githooks/`, `.github/` or `ci/` in a feature change.
6. Adds a credential, or a file that holds one, to the repository.
7. Changes behaviour that `plan.md` for the change does not describe.

**Nit.** Anything else worth saying: naming, structure, missing docstrings.

## Cap the nits

Report at most five nits per review; summarise the rest as a count.

## Do not report

Formatting that the linter already enforces, and test-only style choices.

## What a reviewer may never do

Approve or merge. Findings inform the code owner; approval stays with a person.
