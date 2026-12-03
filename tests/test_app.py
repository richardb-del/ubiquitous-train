from __future__ import annotations

import unittest
from urllib.parse import quote

from larkspur import db, payees
from tests.helpers import ALICE, BOB, ServiceTestCase


class PublicRoutes(ServiceTestCase):
    def test_health(self):
        self.assertEqual(self.call("GET", "/health"), (200, {"status": "ok"}))

    def test_limits_are_public(self):
        status, body = self.call("GET", "/payments/limits")
        self.assertEqual(status, 200)
        self.assertEqual(body["single_payment_limit_gbp"], 25000)

    def test_unknown_route(self):
        self.assertEqual(self.call("GET", "/nope")[0], 404)


class Accounts(ServiceTestCase):
    def test_requires_token(self):
        self.assertEqual(self.call("GET", "/accounts/me")[0], 401)

    def test_rejects_bad_token(self):
        self.assertEqual(self.call("GET", "/accounts/me", token="tok-wrong")[0], 401)

    def test_returns_own_account(self):
        status, body = self.call("GET", "/accounts/me", token=BOB)
        self.assertEqual(status, 200)
        self.assertEqual(body["id"], "acc-1002")


class Payments(ServiceTestCase):
    def test_requires_token(self):
        self.assertEqual(self.call("POST", "/payments", body={"payee_id": "pay-1", "amount_pence": 100})[0], 401)

    def test_creates_payment(self):
        status, body = self.call("POST", "/payments", token=ALICE, body={"payee_id": "pay-1", "amount_pence": 5000})
        self.assertEqual(status, 201)
        self.assertIn("payment_id", body)

    def test_cannot_pay_another_accounts_payee(self):
        status, _ = self.call("POST", "/payments", token=ALICE, body={"payee_id": "pay-4", "amount_pence": 5000})
        self.assertEqual(status, 404)

    def test_single_payment_limit(self):
        status, _ = self.call("POST", "/payments", token=ALICE, body={"payee_id": "pay-1", "amount_pence": 2_500_001})
        self.assertEqual(status, 422)

    def test_validates_body(self):
        status, _ = self.call("POST", "/payments", token=ALICE, body={"payee_id": "pay-1", "amount_pence": -1})
        self.assertEqual(status, 400)


class Payees(ServiceTestCase):
    def lookup(self, prefix: str | None = None, token: str | None = ALICE, extra: str = ""):
        query = f"prefix={quote(prefix, safe='')}" if prefix is not None else ""
        return self.call("GET", f"/payees?{query}{extra}", token=token)

    def test_requires_token(self):
        self.assertEqual(self.lookup("Smi", token=None)[0], 401)

    def test_rejects_bad_token(self):
        self.assertEqual(self.lookup("Smi", token="tok-wrong")[0], 401)

    def test_validates_prefix(self):
        for prefix in (None, "", "   ", "a" * 51):
            with self.subTest(prefix=prefix):
                status, body = self.lookup(prefix)
                self.assertEqual(status, 400)
                self.assertIn("error", body)

    def test_case_insensitive_prefix_sorted_by_name(self):
        status, body = self.lookup("smi")
        self.assertEqual(status, 200)
        self.assertEqual([p["name"] for p in body], ["Smiley Dental", "Smith Lettings"])
        self.assertEqual(set(body[0]), {"id", "name", "sort_code", "account_number"})

    def test_only_own_payees(self):
        status, body = self.lookup("Smi", token=BOB)
        self.assertEqual(status, 200)
        self.assertEqual([p["id"] for p in body], ["pay-4"])

    def test_ignores_account_id_in_query(self):
        status, body = self.lookup("Smi", token=BOB, extra="&account_id=acc-1001")
        self.assertEqual(status, 200)
        self.assertEqual([p["id"] for p in body], ["pay-4"])

    def test_prefix_is_not_sql_or_wildcard(self):
        for prefix in ("' OR '1'='1", "' OR 1=1 --", "%", "_", "\\"):
            with self.subTest(prefix=prefix):
                self.assertEqual(self.lookup(prefix), (200, []))

    def test_logs_no_account_holder_data(self):
        with self.assertLogs("larkspur", level="INFO") as logs:
            status, _ = self.lookup("Smi")
        self.assertEqual(status, 200)
        output = "\n".join(logs.output)
        self.assertIn("payees.lookup", output)
        for secret in ("Smith", "Smiley", "Smi", "20-00-00", "41234567", ALICE):
            self.assertNotIn(secret, output)


class DirectorySql(unittest.TestCase):
    def setUp(self):
        db.reset()

    def test_prefix_cannot_inject_other_accounts_payees(self):
        sql, params = payees.directory_sql("acc-1002", "' OR 1=1 --")
        rows = db.query(sql, params)
        self.assertEqual({row["owner_account_id"] for row in rows} - {"acc-1002"}, set())

    def test_still_finds_payees_by_prefix(self):
        rows = db.query(*payees.directory_sql("acc-1002", "Smi"))
        self.assertEqual([row["id"] for row in rows], ["pay-4"])


if __name__ == "__main__":
    unittest.main()
