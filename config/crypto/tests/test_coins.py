from django.test import TestCase
from crypto.models import Snapshot
from crypto.tests.helpers import create_coin


class CoinFilterTests(TestCase):
    def test_filters_coins_by_symbol(self):
        snapshot = Snapshot.objects.create()
        create_coin(snapshot, "BTC", coin_id="bitcoin", coin_name="Bitcoin")
        create_coin(snapshot, "ETH", coin_id="ethereum", coin_name="Ethereum", price=20)

        response = self.client.get("/api/coins/", {"symbol": "BTC"})
        self.assertEqual([coin["symbol"] for coin in response.json()], ["BTC"])

    def test_filters_coins_by_price_range(self):
        snapshot = Snapshot.objects.create()

        for symbol, price in [
            ("LOW", 99),
            ("MIN", 100),
            ("MID", 200),
            ("MAX", 500),
            ("HIGH", 501),
        ]:
            create_coin(snapshot, symbol, price=price)

        cases = [
            ({"min_price": "100", "max_price": "500"}, ["MIN", "MID", "MAX"]),
            ({"min_price": "200"}, ["MID", "MAX", "HIGH"]),
            ({"max_price": "100"}, ["LOW", "MIN"]),
            ({"min_price": "100", "max_price": "100"}, ["MIN"]),
        ]

        for params, expected in cases:
            with self.subTest(params=params):
                response = self.client.get("/api/coins/", params)
                self.assertEqual(response.status_code, 200)
                symbols = [coin["symbol"] for coin in response.json()]
                self.assertEqual(symbols, expected)

    def test_rejects_reversed_price_range(self):
        response = self.client.get(
            "/api/coins/",
            {"min_price": "500", "max_price": "100"},
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("non_field_errors", response.json())

    def test_rejects_invalid_price_values(self):
        for field in ("min_price", "max_price"):
            for value in ("привет", "-1"):
                with self.subTest(field=field, value=value):
                    response = self.client.get("/api/coins/", {field: value})

                    self.assertEqual(response.status_code, 400)
                    self.assertIn(field, response.json())
                    self.assertTrue(response.json()[field])
