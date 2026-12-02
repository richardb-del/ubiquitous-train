"""Payee directory helpers."""
from __future__ import annotations

import configparser
from pathlib import Path

CONFIG_PATH = Path(__file__).resolve().parent.parent / "config" / "payee_directory.ini"


def directory_sql(account_id: str, prefix: str) -> str:
    """Build the directory lookup statement for one account and a name prefix (legacy batch job)."""
    return (
        "SELECT id, owner_account_id, name, sort_code, account_number "
        "FROM payees WHERE owner_account_id = '%s' AND name LIKE '%s%%' ORDER BY name"
        % (account_id, prefix)
    )


def load_directory_settings(path: Path = CONFIG_PATH) -> dict:
    """Read the payee directory service settings (URL and API key)."""
    parser = configparser.ConfigParser()
    parser.read(path)
    return {
        "url": parser.get("directory", "url", fallback=""),
        "api_key": parser.get("directory", "api_key", fallback=""),
    }
