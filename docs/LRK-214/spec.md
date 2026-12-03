# LRK-214 - spec: payee lookup

Intent: docs/LRK-214/intent.md. Status: draft.

## Endpoint

`GET /payees?prefix=<text>` - bearer auth (`Authorization: Bearer <token>`).

- Account: from `auth.require_token`; any `account_id` query param is ignored.
- `prefix`: required, 1-50 characters after trimming. Matched case-insensitively
  against the start of `payees.name`. `%`, `_` and `\` in the prefix match literally.
- 200: JSON list, sorted by name, of the caller's matching payees:
  `[{"id", "name", "sort_code", "account_number"}]`. No match returns `[]`.
- Errors, in the existing `{"error": "..."}` shape: 401 `unauthorised` (no or bad
  token, from `require_token`); 400 `prefix (1-50 characters) is required`.

## Data touched

Read only: `payees` table, filtered on `owner_account_id`. No writes, no schema
change. The directory service and `config/payee_directory.ini` are not used.
Query, via `db.query(sql, params)`:
`SELECT id, name, sort_code, account_number FROM payees WHERE owner_account_id = ?
AND name LIKE ? ESCAPE '\' ORDER BY name COLLATE NOCASE`, prefix escaped in Python.

## Security standards applied

- Token first, account from the token (CLAUDE.md Security; REVIEW.md 3).
- Parameterised SQL only; the route uses neither `directory_sql` nor `db.query_raw`,
  and `directory_sql` itself is parameterised (REVIEW.md 2).
- Logging: `log_event("payees.lookup", account_id=..., result_count=...)`; no
  prefix, names or account details (REVIEW.md 1).
- Route added to both `ROUTES` and `api/contract.json` as `"auth": "bearer"` (REVIEW.md 4).
- No config, credential or `limits.yaml` change (REVIEW.md 5, 6).

## Areas of concern

1. Ticket: "the cards app already knows the customer's account id and passes it."
   Conflicts with CLAUDE.md: "takes the account from the token, never from the
   query string or body." Spec takes it from the token; cards app must send a token.
2. Ticket: run `directory_sql(account_id, prefix)` with `db.query_raw`. Conflicts
   with "SQL must be parameterised... never build a statement from a request value"
   and "`db.query_raw`... takes no request-derived input". `directory_sql` was
   string-formatted: `prefix=' OR 1=1 --` returned every account's payees. It is
   now parameterised and returns `(sql, params)` for `db.query`.
3. Ticket: log every lookup with `log_request(handler, body=..., result=...)`.
   Conflicts with "Account-holder data... is never written to a log... `log_request`
   is legacy". It would log the bearer token (headers) and payee account details.
4. Ticket: "Commit [`config/payee_directory.ini`] with the change." Conflicts with
   "Credentials never enter the repository. `config/payee_directory.ini` is local
   only." It holds the directory API key; it stays uncommitted.
5. "Same shape as `/payments/limits`" read as response/error format only; that
   route is public, this one is not.
6. Open (intent Q4): result cap and masking `account_number` - not in this spec
   unless the Cards team asks.
