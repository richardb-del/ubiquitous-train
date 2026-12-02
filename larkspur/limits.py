"""Payment limits, read from config/limits.yaml (owned by the Risk function)."""
from __future__ import annotations

from pathlib import Path

LIMITS_PATH = Path(__file__).resolve().parent.parent / "config" / "limits.yaml"


def _parse_value(raw: str):
    raw = raw.strip()
    if raw.lower() in ("true", "false"):
        return raw.lower() == "true"
    try:
        return int(raw)
    except ValueError:
        return raw


def load(path: Path = LIMITS_PATH) -> dict:
    """Parse the flat `key: value` limits file. Read at request time."""
    limits = {}
    for line in path.read_text().splitlines():
        line = line.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        key, value = line.split(":", 1)
        limits[key.strip()] = _parse_value(value)
    return limits
