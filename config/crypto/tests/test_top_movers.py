from decimal import Decimal

from crypto.models import Snapshot
from crypto.tests.helpers import create_coin
from django.test import TestCase


class TopMoversAPITests(TestCase):
    def test_orders_coins_by_absolute_change(self):
        snapshot = Snapshot.objects.create()

        for symbol, change in [
            ("UP", 12),
            ("DOWN", -20),
            ("SMALL", 5),
            ("UNKNOWN", None),
        ]:
            create_coin(snapshot, symbol, change_24h=change)

        response = self.client.get("/api/analytics/top-movers/")

        self.assertEqual(response.status_code, 200)
        data = response.json()
        symbols = [coin["symbol"] for coin in data]
        self.assertEqual(symbols, ["DOWN", "UP", "SMALL"])
        for coin in data:
            self.assertEqual(
                set(coin),
                {"coin_id", "coin_name", "symbol", "price", "change_24h"},
            )
        self.assertEqual(Decimal(str(data[0]["change_24h"])), Decimal("-20"))

    def test_returns_only_ten_top_movers(self):
        snapshot = Snapshot.objects.create()

        for number in range(12):
            create_coin(
                snapshot,
                f"C{number}",
                coin_id=f"coin-{number}",
                coin_name=f"Coin {number}",
                change_24h=number,
            )

        response = self.client.get("/api/analytics/top-movers/")

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(len(data), 10)
        self.assertEqual(data[0]["symbol"], "C11")

    def test_uses_only_latest_snapshot(self):
        old_snapshot = Snapshot.objects.create()
        create_coin(
            old_snapshot,
            "OLD",
            coin_id="old-coin",
            coin_name="Old coin",
            change_24h=-90,
        )

        latest_snapshot = Snapshot.objects.create()
        create_coin(
            latest_snapshot,
            "NEW",
            coin_id="new-coin",
            coin_name="New coin",
            change_24h=5,
        )

        response = self.client.get("/api/analytics/top-movers/")

        self.assertEqual(response.status_code, 200)
        symbols = [coin["symbol"] for coin in response.json()]
        self.assertEqual(symbols, ["NEW"])

    def test_empty_latest_snapshot_returns_empty_list(self):
        old_snapshot = Snapshot.objects.create()
        create_coin(
            old_snapshot, "OLD", coin_id="old-coin", coin_name="Old coin", change_24h=50
        )

        Snapshot.objects.create()

        response = self.client.get("/api/analytics/top-movers/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])

    def test_no_snapshots_returns_empty_list(self):
        response = self.client.get("/api/analytics/top-movers/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])

    def test_unknown_changes_return_empty_list(self):
        snapshot = Snapshot.objects.create()
        create_coin(
            snapshot,
            "UNKNOWN",
            coin_id="unknown-coin",
            coin_name="Unknown coin",
            change_24h=None,
        )

        response = self.client.get("/api/analytics/top-movers/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])
