# LRK-214 - plan

Intent: docs/LRK-214/intent.md - Spec: docs/LRK-214/spec.md

## Build

1. `tests/test_app.py`: add a `Payees` test class first -
   401 without token and with a bad token; 400 for missing, blank and 51-char
   prefix; Alice + `smi` returns Smiley Dental, Smith Lettings (sorted, fields
   exactly `id, name, sort_code, account_number`); Bob + `Smi` returns only
   Smithfield Garage; `?account_id=acc-1001` with Bob's token still returns Bob's
   payees; `prefix=' OR '1'='1`, `' OR 1=1 --` and `%` return `[]`; log output for a
   lookup contains no payee name, sort code, account number or token.
   Add a `DirectorySql` class: `directory_sql("acc-1002", "' OR 1=1 --")` must
   not return another account's payees (fails on the old helper), and a `Smi`
   prefix still finds Bob's payee.
2. `larkspur/payees.py`: add `search_payees(account_id, prefix)` using
   `db.query` with an escaped `LIKE ? ESCAPE '\'`. Change `directory_sql` to
   return `(sql, params)` with `?` placeholders instead of a formatted string.
   Leave `load_directory_settings` untouched.
3. `larkspur/app.py`: add `payee_lookup(handler, params)` - `require_token`,
   validate `prefix`, call `search_payees`, `log_event("payees.lookup",
account_id=..., result_count=...)`, `send_json(200, rows)`. Register
   `("GET", "/payees")` in `ROUTES`.
4. `api/contract.json`: add `{ "method": "GET", "path": "/payees", "auth": "bearer" }`.

## Must pass before merge

- `python3 -m unittest` all green.
- `python3 ci/contract_check.py` prints `OK`.
- `python3 ci/secret_scan.py --staged` clean; `config/payee_directory.ini` not staged.
- `policy-review` against REVIEW.md: no Important findings.
- Code-owner approval (@richardb-del) for `/larkspur/` and `/api/contract.json`.

## Flagged risks

1. Account id from query string -> decided: token only (spec concern 1).
   Needs Cards team confirmation they can send the bearer token.
2. `directory_sql` + `db.query_raw` -> decided: not used; parameterised query (concern 2).
3. `log_request` -> decided: `log_event` with ids and count only. Support to
   confirm account id + count (or payee ids) is enough to "replay" (concern 3).
4. Committing `payee_directory.ini` -> decided: not committed; not needed (concern 4).
5. Result cap / `account_number` masking -> open, awaiting Cards team (concern 6).
6. `directory_sql` was injectable (`' OR 1=1 --` returned every account's payees)
   -> decided by the engineer: parameterise it. It now returns `(sql, params)` for
   `db.query`; the nightly export (not in this repo) must switch from
   `db.query_raw(directory_sql(...))` to `db.query(*directory_sql(...))`.

Status: approved by the engineer; `directory_sql` fix added on their request.
