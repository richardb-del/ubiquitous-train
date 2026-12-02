# Larkspur Bank payments service

Small Python service (standard library only) that holds account-holder and
payee data and accepts payments. Run it with `./serve.sh`, test it with
`python3 -m unittest`.

## Engineering standards

- Standard library only. No new dependencies without an architecture review.
- Every route is registered in `ROUTES` in `larkspur/app.py` and listed in
  `api/contract.json`. CI fails if the two disagree.
- Every behaviour change comes with a test in `tests/`.
- Small commits with an imperative subject line. Never `--no-verify`. Run
  git from the repository root, without `-C` or `-c`.
- Work that changes behaviour starts with `docs/<ticket>/intent.md`, `spec.md`
  and `plan.md` (use the `change-docs` skill). Keep `plan.md` in step with the code.

## Security standards

- SQL must be parameterised. Use `db.query(sql, params)`; never build a
  statement from a request value. `db.query_raw` exists only for the
  reporting job and takes no request-derived input.
- Every route that returns or changes account-holder data calls
  `auth.require_token` first and takes the account from the token, never from
  the query string or body. `/health` and `/payments/limits` are the only
  public routes.
- Account-holder data (names, sort codes, account numbers, balances, tokens)
  is never written to a log. Use `log_event` with identifiers only;
  `log_request` is legacy.
- Credentials never enter the repository. `config/payee_directory.ini` is
  local only; `config/payee_directory.example.ini` shows the shape.
- `config/limits.yaml` is owned by Risk and changes only through a risk change
  ticket, never in a feature branch.

## Verifying your work

- Test: `python3 -m unittest` (all green; never skip or delete a failing test)
- Contract: `python3 ci/contract_check.py` (must print `OK`)
- Secrets: `python3 ci/secret_scan.py --staged` before committing

Run them before reporting any task complete, and paste the output.
If a test fails, fix the code, not the test.
