# Intent: Payee lookup for the cards app (LRK-214)
Author: Cards platform team, via richardb-del. Source: ticket LRK-214 (issue #5). Status: draft.

## Problem
The cards app can't suggest a customer's saved payees as they type a name
(e.g. "Smi"), so customers have to type the name in full or scroll a list.

## Proposed outcome
A read-only endpoint, `GET /payees?prefix=<text>`, that returns the signed-in
customer's own saved payees whose name starts with the typed text. Matching
ignores case, and results are sorted by name. Each result has `id`, `name`,
`sort_code` and `account_number`. Errors are returned as JSON (`{"error": ...}`),
the same way the existing routes return them.

## Affected users and systems
- Customers using autocomplete in the cards app.
- Cards platform team: they call the new endpoint with the customer's bearer token.
- larkspur-payments: one new route in `ROUTES`, `api/contract.json`, and tests.

## Constraints
- Payee results are account-holder data, so the route calls `auth.require_token`
  and takes the account from the token. The ticket's `account_id` query
  parameter will not be used (CLAUDE.md, Security standards).
- SQL is parameterised through `db.query`. The legacy `payees.directory_sql` +
  `db.query_raw` pointer is not reused: it builds SQL from request values.
- Lookups are logged with `log_event` (account id, result count), not the legacy
  `log_request`, because results contain names, sort codes and account numbers.
- `config/payee_directory.ini` holds a live API key and stays out of the
  repository; this branch adds it to `.gitignore`. The lookup reads the local
  `payees` table, so it may not need directory settings at all.
- Standard library only. `config/limits.yaml` is not touched.

## Open questions
1. Can the cards app send the customer's bearer token? If it only holds an
   account id, we need a separate discussion about service-to-service auth.
2. Support wants to "replay what the customer saw". Payee details can't be logged;
   are account id, prefix length, result count and timestamp enough?
3. Does autocomplete need the full `account_number`, or would a masked value
   (last 4 digits) work until the customer picks a payee?
4. Do we need a minimum prefix length, a maximum result count, or both?
