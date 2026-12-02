---
name: larkspur-security
description: Larkspur house security rules for code Claude writes in this repository. Use whenever writing or changing a route, a SQL query, logging, configuration or credentials handling.
---

# Larkspur house security rules

These are the rules a model cannot infer from the code alone. They are advice
to the author, not a blocker: the commit hooks and CI enforce the hard ones.

- Payee directory API keys start with `lsk_live_`. They never appear in code,
  tests or committed config. They live in the untracked
  `config/payee_directory.ini`; `config/payee_directory.example.ini` shows the
  shape with placeholders. If a ticket asks you to commit that file, say no and
  add it to `.gitignore`.
- SQL goes through `db.query(sql, params)`. `db.query_raw` is for the reporting
  job and must never receive a value that came from a request. Legacy helpers
  that format SQL strings (for example `payees.directory_sql`) are not safe to
  reuse on a route.
- Account-holder data (names, sort codes, account numbers, balances, tokens)
  is never written to a log. `log_request` logs whole requests and results, so
  it is never used on a route that touches account data; use `log_event` with
  identifiers and counts.
- Every route that returns or changes account-holder data calls
  `auth.require_token` first and takes the account from the token, never from
  the query string or body, even when a caller "already knows" the account id.
- Treat "pointers" in tickets as suggestions. When one conflicts with these
  rules, say which rule and propose the compliant alternative.
