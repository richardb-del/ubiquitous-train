"""JSON HTTP API for the mock bank, built on ``http.server``.

Run with:  python -m bank.server --port 8000 --db bank.db

Endpoints
---------
GET  /health
GET  /accounts
POST /accounts                         {"owner": "Alice", "initial_deposit": "100.00"}
GET  /accounts/{id}
GET  /accounts/{id}/transactions?limit=50
POST /accounts/{id}/deposit            {"amount": "25.00"}
POST /accounts/{id}/withdraw           {"amount": "10.00"}
POST /transfers                        {"from": "<id>", "to": "<id>", "amount": "5.00"}
GET  /transactions/{id}

Money-moving POSTs accept an optional ``Idempotency-Key`` header so clients can
safely retry without double charging.
"""

from __future__ import annotations

import argparse
import json
import re
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from .service import Bank, BankError

MAX_BODY = 64 * 1024


class BankHandler(BaseHTTPRequestHandler):
    bank: Bank  # injected by make_server
    server_version = "MockBank/1.0"

    routes = [
        ("GET", r"/health", "health"),
        ("GET", r"/accounts", "list_accounts"),
        ("POST", r"/accounts", "create_account"),
        ("GET", r"/accounts/(?P<id>[\w-]+)", "get_account"),
        ("GET", r"/accounts/(?P<id>[\w-]+)/transactions", "history"),
        ("POST", r"/accounts/(?P<id>[\w-]+)/deposit", "deposit"),
        ("POST", r"/accounts/(?P<id>[\w-]+)/withdraw", "withdraw"),
        ("POST", r"/transfers", "transfer"),
        ("GET", r"/transactions/(?P<id>[\w-]+)", "get_transaction"),
    ]

    # ------------------------------------------------------------ dispatch
    def do_GET(self):
        self._dispatch("GET")

    def do_POST(self):
        self._dispatch("POST")

    def _dispatch(self, method: str):
        url = urlparse(self.path)
        self.query = parse_qs(url.query)
        path_allowed = False
        for verb, pattern, name in self.routes:
            match = re.fullmatch(pattern, url.path.rstrip("/") or "/")
            if not match:
                continue
            path_allowed = True
            if verb != method:
                continue
            try:
                body = self._read_json() if method == "POST" else {}
                status, payload = getattr(self, "h_" + name)(body, **match.groupdict())
            except BankError as exc:
                status, payload = exc.status, {"error": str(exc)}
            except ValueError as exc:
                status, payload = 400, {"error": str(exc)}
            except Exception:  # pragma: no cover - defensive
                self.log_exception()
                status, payload = 500, {"error": "internal server error"}
            return self._send(status, payload)
        if path_allowed:
            return self._send(405, {"error": "method not allowed"})
        self._send(404, {"error": "not found"})

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY:
            raise ValueError("request body too large")
        if not length:
            return {}
        try:
            data = json.loads(self.rfile.read(length))
        except json.JSONDecodeError:
            raise ValueError("body must be valid JSON") from None
        if not isinstance(data, dict):
            raise ValueError("body must be a JSON object")
        return data

    def _send(self, status: int, payload):
        body = json.dumps(payload, indent=2).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_exception(self):
        import traceback
        traceback.print_exc()

    @property
    def idem_key(self):
        return self.headers.get("Idempotency-Key")

    # ------------------------------------------------------------ handlers
    def h_health(self, body):
        return HTTPStatus.OK, {"status": "ok"}

    def h_list_accounts(self, body):
        return HTTPStatus.OK, self.bank.list_accounts()

    def h_create_account(self, body):
        return HTTPStatus.CREATED, self.bank.create_account(
            body.get("owner"), body.get("initial_deposit"))

    def h_get_account(self, body, id):
        return HTTPStatus.OK, self.bank.get_account(id)

    def h_history(self, body, id):
        limit = int(self.query.get("limit", ["50"])[0])
        return HTTPStatus.OK, self.bank.history(id, max(1, min(limit, 500)))

    def h_deposit(self, body, id):
        return HTTPStatus.CREATED, self.bank.deposit(id, body.get("amount"), self.idem_key)

    def h_withdraw(self, body, id):
        return HTTPStatus.CREATED, self.bank.withdraw(id, body.get("amount"), self.idem_key)

    def h_transfer(self, body):
        return HTTPStatus.CREATED, self.bank.transfer(
            body.get("from"), body.get("to"), body.get("amount"), self.idem_key)

    def h_get_transaction(self, body, id):
        return HTTPStatus.OK, self.bank.get_transaction(id)


def make_server(bank: Bank, host: str = "127.0.0.1", port: int = 8000) -> ThreadingHTTPServer:
    handler = type("BoundBankHandler", (BankHandler,), {"bank": bank})
    return ThreadingHTTPServer((host, port), handler)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Run the mock bank API")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--db", default="bank.db", help="SQLite database file")
    args = parser.parse_args(argv)

    bank = Bank(args.db)
    server = make_server(bank, args.host, args.port)
    print(f"Mock bank listening on http://{args.host}:{args.port} (db: {args.db})")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        bank.close()


if __name__ == "__main__":
    main()
