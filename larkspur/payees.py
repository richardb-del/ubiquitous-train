"""Payee directory helpers."""
from __future__ import annotations

import configparser
from pathlib import Path

from larkspur import db

CONFIG_PATH = Path(__file__).resolve().parent.parent / "config" / "payee_directory.ini"


def directory_sql(account_id: str, prefix: str) -> tuple[str, tuple]:
    """Build the directory lookup for one account and a name prefix (legacy batch job).

    Returns (sql, params) for db.query; never format the values into the SQL.
    """
    return (
        "SELECT id, owner_account_id, name, sort_code, account_number "
        "FROM payees WHERE owner_account_id = ? AND name LIKE ? ORDER BY name",
        (account_id, prefix + "%"),
    )


def search_payees(account_id: str, prefix: str) -> list[dict]:
    """Return one account's payees whose name starts with prefix (case-insensitive), sorted by name."""
    escaped = prefix.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return db.query(
        "SELECT id, name, sort_code, account_number FROM payees "
        "WHERE owner_account_id = ? AND name LIKE ? ESCAPE '\\' ORDER BY name COLLATE NOCASE",
        (account_id, escaped + "%"),
    )


def load_directory_settings(path: Path = CONFIG_PATH) -> dict:
    """Read the payee directory service settings (URL and API key)."""
    parser = configparser.ConfigParser()
    parser.read(path)
    return {
        "url": parser.get("directory", "url", fallback=""),
        "api_key": parser.get("directory", "api_key", fallback=""),
    }
