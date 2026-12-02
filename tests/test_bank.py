import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from unittest import mock

from bank import AccountNotFound, Bank, InsufficientFunds, InvalidAmount
from bank.server import make_server


class BankTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.bank = Bank(os.path.join(self.tmp.name, "test.db"))

    def tearDown(self):
        self.bank.close()
        self.tmp.cleanup()


class ServiceTests(BankTestCase):
    def test_create_and_deposit(self):
        acct = self.bank.create_account("Alice", "100.50")
        self.assertEqual(acct["balance"], "100.50")
        self.bank.deposit(acct["id"], 10)
        self.assertEqual(self.bank.get_account(acct["id"])["balance_cents"], 11050)

    def test_invalid_amounts(self):
        acct = self.bank.create_account("Alice")
        for bad in (0, -5, "abc", "1.001", None, True, "NaN", "inf"):
            with self.subTest(bad=bad), self.assertRaises(InvalidAmount):
                self.bank.deposit(acct["id"], bad)

    def test_withdraw_insufficient_funds_leaves_balance(self):
        acct = self.bank.create_account("Alice", 5)
        with self.assertRaises(InsufficientFunds):
            self.bank.withdraw(acct["id"], "5.01")
        self.assertEqual(self.bank.get_account(acct["id"])["balance"], "5.00")

    def test_transfer_moves_money(self):
        a = self.bank.create_account("Alice", 100)
        b = self.bank.create_account("Bob")
        txn = self.bank.transfer(a["id"], b["id"], "30.25")
        self.assertEqual(len(txn["entries"]), 2)
        self.assertEqual(self.bank.get_account(a["id"])["balance"], "69.75")
        self.assertEqual(self.bank.get_account(b["id"])["balance"], "30.25")

    def test_transfer_to_missing_account_is_atomic(self):
        a = self.bank.create_account("Alice", 100)
        with self.assertRaises(AccountNotFound):
            self.bank.transfer(a["id"], "nope", 10)
        self.assertEqual(self.bank.get_account(a["id"])["balance"], "100.00")
        # Only the initial deposit should be in history.
        self.assertEqual(len(self.bank.history(a["id"])), 1)

    def test_rollback_on_failure_mid_transfer(self):
        """Simulate a crash after debiting but before crediting: nothing persists."""
        a = self.bank.create_account("Alice", 100)
        b = self.bank.create_account("Bob")
        original = Bank._apply
        calls = {"n": 0}

        def flaky(self, conn, account_id, delta, txn_id):
            calls["n"] += 1
            if calls["n"] == 2:
                raise RuntimeError("simulated crash")
            return original(self, conn, account_id, delta, txn_id)

        with mock.patch.object(Bank, "_apply", flaky), self.assertRaises(RuntimeError):
            self.bank.transfer(a["id"], b["id"], 40)
        self.assertEqual(self.bank.get_account(a["id"])["balance"], "100.00")
        self.assertEqual(self.bank.get_account(b["id"])["balance"], "0.00")
        self.assertEqual(len(self.bank.history(a["id"])), 1)

    def test_idempotency_key_prevents_double_charge(self):
        a = self.bank.create_account("Alice", 100)
        b = self.bank.create_account("Bob")
        t1 = self.bank.transfer(a["id"], b["id"], 10, idempotency_key="k1")
        t2 = self.bank.transfer(a["id"], b["id"], 10, idempotency_key="k1")
        self.assertEqual(t1["id"], t2["id"])
        self.assertEqual(self.bank.get_account(a["id"])["balance"], "90.00")

    def test_concurrent_transfers_conserve_money(self):
        """Many threads hammering the same accounts never lose or create money."""
        a = self.bank.create_account("Alice", 1000)
        b = self.bank.create_account("Bob", 1000)
        errors = []

        def worker(src, dst):
            for _ in range(50):
                try:
                    self.bank.transfer(src, dst, 7)
                except InsufficientFunds:
                    pass
                except Exception as exc:  # pragma: no cover
                    errors.append(exc)

        threads = [threading.Thread(target=worker, args=(a["id"], b["id"]) if i % 2 else (b["id"], a["id"]))
                   for i in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(errors, [])
        total = sum(self.bank.get_account(x["id"])["balance_cents"] for x in (a, b))
        self.assertEqual(total, 200000)

    def test_durability_across_reopen(self):
        acct = self.bank.create_account("Alice", 42)
        self.bank.close()
        reopened = Bank(self.bank.path)
        try:
            self.assertEqual(reopened.get_account(acct["id"])["balance"], "42.00")
        finally:
            reopened.close()


class HttpTests(BankTestCase):
    def setUp(self):
        super().setUp()
        self.server = make_server(self.bank, port=0)
        self.server.RequestHandlerClass.log_message = lambda *a, **k: None
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        super().tearDown()

    def call(self, method, path, body=None, headers=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method,
                                     headers={"Content-Type": "application/json", **(headers or {})})
        try:
            with urllib.request.urlopen(req) as resp:
                return resp.status, json.loads(resp.read())
        except urllib.error.HTTPError as exc:
            with exc:
                return exc.code, json.loads(exc.read())

    def test_end_to_end(self):
        status, alice = self.call("POST", "/accounts", {"owner": "Alice", "initial_deposit": "50"})
        self.assertEqual(status, 201)
        _, bob = self.call("POST", "/accounts", {"owner": "Bob"})

        status, _ = self.call("POST", "/transfers",
                              {"from": alice["id"], "to": bob["id"], "amount": "20"},
                              headers={"Idempotency-Key": "abc"})
        self.assertEqual(status, 201)
        self.call("POST", "/transfers", {"from": alice["id"], "to": bob["id"], "amount": "20"},
                  headers={"Idempotency-Key": "abc"})

        _, acct = self.call("GET", f"/accounts/{alice['id']}")
        self.assertEqual(acct["balance"], "30.00")

        status, err = self.call("POST", f"/accounts/{bob['id']}/withdraw", {"amount": "100"})
        self.assertEqual(status, 409)
        self.assertIn("error", err)

        status, hist = self.call("GET", f"/accounts/{bob['id']}/transactions")
        self.assertEqual(status, 200)
        self.assertEqual(len(hist), 1)

    def test_errors(self):
        self.assertEqual(self.call("GET", "/accounts/missing")[0], 404)
        self.assertEqual(self.call("GET", "/nope")[0], 404)
        self.assertEqual(self.call("GET", "/transfers")[0], 405)
        self.assertEqual(self.call("POST", "/accounts", {"owner": ""})[0], 400)


if __name__ == "__main__":
    unittest.main()
