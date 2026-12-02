import unittest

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


if __name__ == "__main__":
    unittest.main()
