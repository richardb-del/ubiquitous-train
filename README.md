# ubiquitous-train

A mock banking backend written using **only the Python standard library**
(`sqlite3`, `http.server`, `decimal`, `threading`, `unittest`). It needs no third-party packages.

## Run it

```bash
python -m bank.server --port 8000 --db bank.db
```

```bash
# create accounts
curl -s -X POST localhost:8000/accounts -d '{"owner":"Alice","initial_deposit":"100.00"}'
curl -s -X POST localhost:8000/accounts -d '{"owner":"Bob"}'

# move money (Idempotency-Key makes retries safe)
curl -s -X POST localhost:8000/transfers -H 'Idempotency-Key: t-1' \
     -d '{"from":"<alice-id>","to":"<bob-id>","amount":"25.00"}'

curl -s localhost:8000/accounts/<alice-id>/transactions
```

## API

| Method | Path | Body |
|---|---|---|
| GET  | `/health` | |
| GET  | `/accounts` | |
| POST | `/accounts` | `{"owner", "initial_deposit"?}` |
| GET  | `/accounts/{id}` | |
| GET  | `/accounts/{id}/transactions?limit=50` | |
| POST | `/accounts/{id}/deposit` | `{"amount"}` |
| POST | `/accounts/{id}/withdraw` | `{"amount"}` |
| POST | `/transfers` | `{"from", "to", "amount"}` |
| GET  | `/transactions/{id}` | |

Errors return JSON `{"error": "..."}` with `400` (bad input), `404` (not found),
`405` (wrong method), or `409` (insufficient funds).

## How it handles ACID

| Property | How |
|---|---|
| **Atomicity** | Every operation that moves money runs inside `BEGIN IMMEDIATE … COMMIT`. Any exception rolls the whole thing back, so a transfer never debits one account without crediting the other. |
| **Consistency** | The database enforces the rules itself with `CHECK (balance_cents >= 0)`, positive-amount checks, and foreign keys. Every movement also writes ledger entries. |
| **Isolation** | `BEGIN IMMEDIATE` takes the write lock at the start, so concurrent writers run one at a time and can't overwrite each other's balance reads. |
| **Durability** | It uses the WAL journal with `synchronous=FULL`. |

Amounts are stored as integer cents, and input is parsed with `Decimal`, so there are no float rounding errors.

## Tests

```bash
python -m unittest -v
```

The tests check rollback after a failure partway through a transfer, that 8 threads making concurrent
transfers don't lose or create money, idempotent retries, durability after reopening the database, and the HTTP API end to end.
