# Intent: Payee lookup for the cards app
Author: Cards platform team, via richardb-del. Source: ticket LRK-214 (GitHub issue #8). Status: draft.

## Problem
The cards app cannot autocomplete saved payees as a customer types (e.g.
"Smi"); the payments service holds payees but offers no search.

## Proposed outcome
Read-only `GET /payees?prefix=<text>` returns the signed-in holder's saved
payees whose name starts with the prefix (case-insensitive), sorted by name:
`id`, `name`, `sort_code`, `account_number`. Errors use the existing JSON shape.

## Affected users and systems
Cards app customers and the Cards platform team (new consumer); support
(audit trail); larkspur-payments (`ROUTES`, `api/contract.json`, tests).

## Constraints
The ticket's pointers conflict with house rules in four places; this intent
follows the rules and spec.md will list each under Areas of concern.
1. **Account from the token, not the query string.** The ticket passes
   `account_id` in the URL. Payees are account-holder data, so the route must
   call `auth.require_token` and take the account from the token (CLAUDE.md
   Security; REVIEW.md item 3). "Same shape as `/payments/limits`" therefore
   applies to the response and error format only, not to that route being public.
2. **Parameterised SQL.** `directory_sql()` builds SQL with `%` formatting,
   and `db.query_raw` "takes no request-derived input". The lookup must use
   `db.query(sql, params)` (CLAUDE.md; REVIEW.md item 2).
3. **No account-holder data in logs.** `log_request(handler, body=...,
   result=...)` would log names, sort codes and account numbers. Use
   `log_event` with identifiers only (CLAUDE.md; REVIEW.md item 1).
4. **No credentials in the repo.** `config/payee_directory.ini` is local only
   and must not be committed. CI should use
   `config/payee_directory.example.ini` or CI secrets (CLAUDE.md; REVIEW.md
   item 6). Also: standard library only; every behaviour change needs a test.

## Open questions
1. Can the cards app send the customer's bearer token (needed for item 1)?
2. What must support "replay"? Is account id + returned payee ids enough?
3. Is the directory service needed at all, or only the local `payees` table?
4. Minimum prefix length, result cap, and mask `account_number` or not?
