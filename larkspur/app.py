"""HTTP routes for the payments service (standard library only).

Every route is registered in ROUTES and listed in api/contract.json.
"""
from __future__ import annotations

import json
import os
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from larkspur import auth, db, limits, payees
from larkspur.logs import log_event


def health(handler, params):
    handler.send_json(200, {"status": "ok"})


def payment_limits(handler, params):
    current = limits.load()
    handler.send_json(
        200,
        {
            "single_payment_limit_gbp": current["single_payment_limit_gbp"],
            "daily_limit_gbp": current["daily_limit_gbp"],
        },
    )


def account_me(handler, params):
    account_id = auth.require_token(handler)
    if account_id is None:
        return
    rows = db.query("SELECT id, holder, balance_pence FROM accounts WHERE id = ?", (account_id,))
    log_event("account.read", account_id=account_id)
    handler.send_json(200, rows[0])


PREFIX_MAX_LENGTH = 50


def payee_lookup(handler, params):
    account_id = auth.require_token(handler)
    if account_id is None:
        return
    prefix = params.get("prefix", "").strip()
    if not 1 <= len(prefix) <= PREFIX_MAX_LENGTH:
        handler.send_json(400, {"error": f"prefix (1-{PREFIX_MAX_LENGTH} characters) is required"})
        return
    rows = payees.search_payees(account_id, prefix)
    log_event("payees.lookup", account_id=account_id, result_count=len(rows))
    handler.send_json(200, rows)


def create_payment(handler, params):
    account_id = auth.require_token(handler)
    if account_id is None:
        return
    body = handler.json_body()
    payee_id = body.get("payee_id")
    amount_pence = body.get("amount_pence")
    if not isinstance(payee_id, str) or not isinstance(amount_pence, int) or amount_pence <= 0:
        handler.send_json(400, {"error": "payee_id (string) and amount_pence (positive integer) are required"})
        return
    payee = db.query(
        "SELECT id, added_on FROM payees WHERE id = ? AND owner_account_id = ?", (payee_id, account_id)
    )
    if not payee:
        handler.send_json(404, {"error": "unknown payee"})
        return

    current = limits.load()
    if amount_pence > current["single_payment_limit_gbp"] * 100:
        handler.send_json(422, {"error": "over single payment limit"})
        return
    today = date.today().isoformat()
    spent = db.query(
        "SELECT COALESCE(SUM(amount_pence), 0) AS total FROM payments WHERE account_id = ? AND made_on = ?",
        (account_id, today),
    )[0]["total"]
    if spent + amount_pence > current["daily_limit_gbp"] * 100:
        handler.send_json(422, {"error": "over daily limit"})
        return

    payment_id = db.execute(
        "INSERT INTO payments (account_id, payee_id, amount_pence, made_on) VALUES (?, ?, ?, ?)",
        (account_id, payee_id, amount_pence, today),
    )
    log_event("payment.created", account_id=account_id, payment_id=payment_id)
    handler.send_json(201, {"payment_id": payment_id})


ROUTES = {
    ("GET", "/health"): health,
    ("GET", "/payments/limits"): payment_limits,
    ("GET", "/accounts/me"): account_me,
    ("GET", "/payees"): payee_lookup,
    ("POST", "/payments"): create_payment,
}


class Handler(BaseHTTPRequestHandler):
    server_version = "Larkspur/1.0"

    def send_json(self, status: int, payload) -> None:
        data = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def json_body(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        if not length:
            return {}
        try:
            body = json.loads(self.rfile.read(length))
        except ValueError:
            return {}
        return body if isinstance(body, dict) else {}

    def _dispatch(self, method: str) -> None:
        url = urlparse(self.path)
        route = ROUTES.get((method, url.path))
        if route is None:
            self.send_json(404, {"error": "not found"})
            return
        params = {key: values[0] for key, values in parse_qs(url.query).items()}
        route(self, params)

    def do_GET(self):  # noqa: N802 (http.server naming)
        self._dispatch("GET")

    def do_POST(self):  # noqa: N802
        self._dispatch("POST")

    def log_message(self, format, *args):  # keep test output quiet
        pass


def serve(host: str = "127.0.0.1", port: int = 8080) -> None:
    db.reset()
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"Larkspur payments listening on http://{host}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    serve(port=int(os.environ.get("PORT", "8080")))
