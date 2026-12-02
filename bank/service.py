"""Core banking logic backed by SQLite with explicit ACID transactions.

ACID guarantees come from SQLite:

* Atomicity   - every money movement runs inside ``BEGIN IMMEDIATE ... COMMIT``;
                any exception triggers ``ROLLBACK`` so partial updates never persist.
* Consistency - schema constraints (``CHECK (balance_cents >= 0)``, foreign keys,
                positive amounts) are enforced by the database itself, and each
                transfer writes a balanced pair of ledger entries.
* Isolation   - ``BEGIN IMMEDIATE`` takes the write lock up front, so concurrent
                writers are serialised and can't read-then-overwrite each other.
* Durability  - WAL journal with ``synchronous=FULL``; committed data survives a crash.

All monetary amounts are stored as integer cents to avoid floating point errors.
"""

from __future__ import annotations

import contextlib
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts (
    id            TEXT PRIMARY KEY,
    owner         TEXT NOT NULL CHECK (length(owner) > 0),
    balance_cents INTEGER NOT NULL DEFAULT 0 CHECK (balance_cents >= 0),
    created_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS transactions (
    id              TEXT PRIMARY KEY,
    kind            TEXT NOT NULL CHECK (kind IN ('deposit', 'withdrawal', 'transfer')),
    amount_cents    INTEGER NOT NULL CHECK (amount_cents > 0),
    idempotency_key TEXT UNIQUE,
    created_at      TEXT NOT NULL
);

-- Double-entry style ledger: each transaction has one or more entries whose
-- signed amounts describe the effect on each account.
CREATE TABLE IF NOT EXISTS entries (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    transaction_id TEXT NOT NULL REFERENCES transactions(id),
    account_id     TEXT NOT NULL REFERENCES accounts(id),
    delta_cents    INTEGER NOT NULL CHECK (delta_cents != 0),
    balance_after  INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_entries_account ON entries(account_id, id);
"""


class BankError(Exception):
    """Base class for domain errors. ``status`` maps to an HTTP status code."""

    status = 400


class InvalidAmount(BankError):
    pass


class NotFound(BankError):
    status = 404


class AccountNotFound(NotFound):
    pass


class TransactionNotFound(NotFound):
    pass


class InsufficientFunds(BankError):
    status = 409


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def to_cents(amount) -> int:
    """Convert a user supplied amount (e.g. ``"12.34"`` or ``12.34``) to cents."""
    if isinstance(amount, bool):
        raise InvalidAmount("amount must be a number")
    try:
        value = Decimal(str(amount))
    except (InvalidOperation, ValueError):
        raise InvalidAmount(f"invalid amount: {amount!r}") from None
    if not value.is_finite():
        raise InvalidAmount("amount must be finite")
    if value.as_tuple().exponent < -2:
        raise InvalidAmount("amount cannot have more than 2 decimal places")
    cents = int(value * 100)
    if cents <= 0:
        raise InvalidAmount("amount must be positive")
    return cents


def format_cents(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    return f"{sign}{cents // 100}.{cents % 100:02d}"


class Bank:
    """Thread-safe banking service. Each thread gets its own SQLite connection."""

    def __init__(self, path: str = "bank.db"):
        self.path = path
        self._local = threading.local()
        with self._conn() as conn:
            conn.executescript(SCHEMA)

    # ------------------------------------------------------------------ plumbing
    def _connect(self) -> sqlite3.Connection:
        # isolation_level=None -> autocommit mode; we manage transactions manually.
        conn = sqlite3.connect(self.path, isolation_level=None, timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA synchronous = FULL")
        return conn

    @contextlib.contextmanager
    def _conn(self):
        conn = getattr(self._local, "conn", None)
        if conn is None:
            conn = self._local.conn = self._connect()
        yield conn

    @contextlib.contextmanager
    def _transaction(self):
        """Run a block atomically. Rolls back on *any* exception."""
        with self._conn() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                yield conn
            except BaseException:
                conn.execute("ROLLBACK")
                raise
            else:
                conn.execute("COMMIT")

    def close(self):
        conn = getattr(self._local, "conn", None)
        if conn is not None:
            conn.close()
            self._local.conn = None

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _account_row(conn, account_id: str) -> sqlite3.Row:
        row = conn.execute("SELECT * FROM accounts WHERE id = ?", (account_id,)).fetchone()
        if row is None:
            raise AccountNotFound(f"account {account_id} not found")
        return row

    @staticmethod
    def _serialize_account(row) -> dict:
        return {
            "id": row["id"],
            "owner": row["owner"],
            "balance": format_cents(row["balance_cents"]),
            "balance_cents": row["balance_cents"],
            "created_at": row["created_at"],
        }

    def _apply(self, conn, account_id: str, delta: int, txn_id: str) -> int:
        row = self._account_row(conn, account_id)
        new_balance = row["balance_cents"] + delta
        if new_balance < 0:
            raise InsufficientFunds(
                f"account {account_id} has {format_cents(row['balance_cents'])}, "
                f"needs {format_cents(-delta)}"
            )
        conn.execute("UPDATE accounts SET balance_cents = ? WHERE id = ?",
                     (new_balance, account_id))
        conn.execute(
            "INSERT INTO entries (transaction_id, account_id, delta_cents, balance_after) "
            "VALUES (?, ?, ?, ?)",
            (txn_id, account_id, delta, new_balance),
        )
        return new_balance

    def _existing(self, conn, idempotency_key):
        """Return a previously committed transaction for this idempotency key."""
        if not idempotency_key:
            return None
        row = conn.execute("SELECT id FROM transactions WHERE idempotency_key = ?",
                           (idempotency_key,)).fetchone()
        return self._get_transaction(conn, row["id"]) if row else None

    def _record(self, conn, kind, cents, idempotency_key) -> str:
        txn_id = str(uuid.uuid4())
        conn.execute(
            "INSERT INTO transactions (id, kind, amount_cents, idempotency_key, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (txn_id, kind, cents, idempotency_key, _now()),
        )
        return txn_id

    def _get_transaction(self, conn, txn_id: str) -> dict:
        txn = conn.execute("SELECT * FROM transactions WHERE id = ?", (txn_id,)).fetchone()
        entries = conn.execute(
            "SELECT account_id, delta_cents, balance_after FROM entries "
            "WHERE transaction_id = ? ORDER BY id", (txn_id,)
        ).fetchall()
        return {
            "id": txn["id"],
            "kind": txn["kind"],
            "amount": format_cents(txn["amount_cents"]),
            "created_at": txn["created_at"],
            "entries": [
                {
                    "account_id": e["account_id"],
                    "delta": format_cents(e["delta_cents"]),
                    "balance_after": format_cents(e["balance_after"]),
                }
                for e in entries
            ],
        }

    # ------------------------------------------------------------------ public API
    def create_account(self, owner: str, initial_deposit=None) -> dict:
        if not isinstance(owner, str) or not owner.strip():
            raise BankError("owner is required")
        account_id = str(uuid.uuid4())
        with self._transaction() as conn:
            conn.execute(
                "INSERT INTO accounts (id, owner, balance_cents, created_at) VALUES (?, ?, 0, ?)",
                (account_id, owner.strip(), _now()),
            )
            if initial_deposit not in (None, 0, "0"):
                cents = to_cents(initial_deposit)
                txn_id = self._record(conn, "deposit", cents, None)
                self._apply(conn, account_id, cents, txn_id)
            return self._serialize_account(self._account_row(conn, account_id))

    def get_account(self, account_id: str) -> dict:
        with self._conn() as conn:
            return self._serialize_account(self._account_row(conn, account_id))

    def list_accounts(self) -> list[dict]:
        with self._conn() as conn:
            rows = conn.execute("SELECT * FROM accounts ORDER BY created_at").fetchall()
            return [self._serialize_account(r) for r in rows]

    def deposit(self, account_id: str, amount, idempotency_key=None) -> dict:
        cents = to_cents(amount)
        with self._transaction() as conn:
            if (prior := self._existing(conn, idempotency_key)) is not None:
                return prior
            txn_id = self._record(conn, "deposit", cents, idempotency_key)
            self._apply(conn, account_id, cents, txn_id)
            return self._get_transaction(conn, txn_id)

    def withdraw(self, account_id: str, amount, idempotency_key=None) -> dict:
        cents = to_cents(amount)
        with self._transaction() as conn:
            if (prior := self._existing(conn, idempotency_key)) is not None:
                return prior
            txn_id = self._record(conn, "withdrawal", cents, idempotency_key)
            self._apply(conn, account_id, -cents, txn_id)
            return self._get_transaction(conn, txn_id)

    def transfer(self, from_id: str, to_id: str, amount, idempotency_key=None) -> dict:
        """Move money between accounts. Both legs commit together or not at all."""
        cents = to_cents(amount)
        if from_id == to_id:
            raise BankError("cannot transfer to the same account")
        with self._transaction() as conn:
            if (prior := self._existing(conn, idempotency_key)) is not None:
                return prior
            self._account_row(conn, to_id)  # fail fast if destination is missing
            txn_id = self._record(conn, "transfer", cents, idempotency_key)
            self._apply(conn, from_id, -cents, txn_id)
            self._apply(conn, to_id, cents, txn_id)
            return self._get_transaction(conn, txn_id)

    def get_transaction(self, txn_id: str) -> dict:
        with self._conn() as conn:
            if conn.execute("SELECT 1 FROM transactions WHERE id = ?", (txn_id,)).fetchone() is None:
                raise TransactionNotFound(f"transaction {txn_id} not found")
            return self._get_transaction(conn, txn_id)

    def history(self, account_id: str, limit: int = 50) -> list[dict]:
        with self._conn() as conn:
            self._account_row(conn, account_id)
            rows = conn.execute(
                "SELECT e.transaction_id, t.kind, e.delta_cents, e.balance_after, t.created_at "
                "FROM entries e JOIN transactions t ON t.id = e.transaction_id "
                "WHERE e.account_id = ? ORDER BY e.id DESC LIMIT ?",
                (account_id, limit),
            ).fetchall()
            return [
                {
                    "transaction_id": r["transaction_id"],
                    "kind": r["kind"],
                    "delta": format_cents(r["delta_cents"]),
                    "balance_after": format_cents(r["balance_after"]),
                    "created_at": r["created_at"],
                }
                for r in rows
            ]
