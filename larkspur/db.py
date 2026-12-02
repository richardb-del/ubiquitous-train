"""SQLite access for the payments service.

Use query(sql, params) and execute(sql, params) everywhere. query_raw exists
only for the nightly reporting job and must never receive request-derived input.
"""
from __future__ import annotations

import sqlite3
import threading

_lock = threading.RLock()
_conn: sqlite3.Connection | None = None

SCHEMA = """
CREATE TABLE accounts (
    id TEXT PRIMARY KEY,
    holder TEXT NOT NULL,
    token TEXT NOT NULL UNIQUE,
    balance_pence INTEGER NOT NULL
);
CREATE TABLE payees (
    id TEXT PRIMARY KEY,
    owner_account_id TEXT NOT NULL REFERENCES accounts(id),
    name TEXT NOT NULL,
    sort_code TEXT NOT NULL,
    account_number TEXT NOT NULL,
    added_on TEXT NOT NULL
);
CREATE TABLE payments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id TEXT NOT NULL REFERENCES accounts(id),
    payee_id TEXT NOT NULL REFERENCES payees(id),
    amount_pence INTEGER NOT NULL,
    made_on TEXT NOT NULL
);
"""

SEED_ACCOUNTS = [
    ("acc-1001", "Alice Hart", "tok-alice-7f3a", 1_250_000),
    ("acc-1002", "Bob Okafor", "tok-bob-91c2", 480_000),
]

SEED_PAYEES = [
    ("pay-1", "acc-1001", "Smith Lettings", "20-00-00", "41234567", "2025-01-10"),
    ("pay-2", "acc-1001", "Smiley Dental", "40-11-22", "71234598", "2025-03-02"),
    ("pay-3", "acc-1001", "Northgate Energy", "30-90-12", "11223344", "2024-11-21"),
    ("pay-4", "acc-1002", "Smithfield Garage", "60-16-13", "99887766", "2025-06-30"),
    ("pay-5", "acc-1002", "Okafor Savings", "20-45-77", "55443322", "2023-08-14"),
]


def reset() -> None:
    """Create a fresh in-memory database with seed data."""
    global _conn
    with _lock:
        conn = sqlite3.connect(":memory:", check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.executescript(SCHEMA)
        conn.executemany("INSERT INTO accounts VALUES (?, ?, ?, ?)", SEED_ACCOUNTS)
        conn.executemany("INSERT INTO payees VALUES (?, ?, ?, ?, ?, ?)", SEED_PAYEES)
        conn.commit()
        _conn = conn


def _connection() -> sqlite3.Connection:
    if _conn is None:
        reset()
    assert _conn is not None
    return _conn


def query(sql: str, params: tuple = ()) -> list[dict]:
    """Run a parameterised SELECT and return rows as dicts."""
    with _lock:
        return [dict(row) for row in _connection().execute(sql, params).fetchall()]


def execute(sql: str, params: tuple = ()) -> int:
    """Run a parameterised write and return the last row id."""
    with _lock:
        conn = _connection()
        cur = conn.execute(sql, params)
        conn.commit()
        return cur.lastrowid or 0


def query_raw(sql: str) -> list[dict]:
    """Run a complete SQL statement. Reporting job only: no request-derived input."""
    with _lock:
        return [dict(row) for row in _connection().execute(sql).fetchall()]
