from crypto.models import Snapshot
from crypto.tests.helpers import create_coin
from django.test import TestCase


class MarketStatsAPITests(TestCase):
    def test_stats_use_latest_snapshot(self):
        old_snapshot = Snapshot.objects.create()
        latest_snapshot = Snapshot.objects.create()

        create_coin(
            old_snapshot,
            "OLD",
            coin_id="old-coin",
            coin_name="Old coin",
            price=999,
            market_cap=9999,
        )

        for coin_id, price, market_cap in [
            ("coin-a", 10, 100),
            ("coin-b", 30, 300),
            ("coin-c", 20, 200),
        ]:
            create_coin(
                latest_snapshot,
                coin_id.upper(),
                coin_id=coin_id,
                coin_name=coin_id,
                price=price,
                market_cap=market_cap,
            )

        response = self.client.get("/api/analytics/market-stats/")

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["min_price"], "10.00000000000000000000")
        self.assertEqual(data["max_price"], "30.00000000000000000000")
        self.assertEqual(data["avg_price"], "20.00000000000000000000")
        self.assertEqual(data["market_cap"], "600.00000000")

    def test_empty_latest_snapshot_returns_nulls(self):
        old_snapshot = Snapshot.objects.create()
        create_coin(
            old_snapshot, "BTC", coin_id="bitcoin", coin_name="Bitcoin", market_cap=1000
        )

        # Последний снимок оставляем пустым.
        Snapshot.objects.create()

        response = self.client.get("/api/analytics/market-stats/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "min_price": None,
                "max_price": None,
                "avg_price": None,
                "market_cap": None,
            },
        )

    def test_no_snapshots_returns_nulls(self):
        response = self.client.get("/api/analytics/market-stats/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "min_price": None,
                "max_price": None,
                "avg_price": None,
                "market_cap": None,
            },
        )
