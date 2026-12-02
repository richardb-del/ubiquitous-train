"""Bearer-token authentication."""
from __future__ import annotations

from larkspur import db


def bearer_token(handler) -> str:
    header = handler.headers.get("Authorization", "")
    if header.startswith("Bearer "):
        return header[len("Bearer "):].strip()
    return ""


def require_token(handler) -> str | None:
    """Return the caller's account id, or send 401 and return None.

    Every route that returns or changes account-holder data must call this
    first and take the account from the token, never from the request.
    """
    token = bearer_token(handler)
    rows = db.query("SELECT id FROM accounts WHERE token = ?", (token,)) if token else []
    if not rows:
        handler.send_json(401, {"error": "unauthorised"})
        return None
    return rows[0]["id"]
