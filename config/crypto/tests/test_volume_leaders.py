from decimal import Decimal

from crypto.models import Snapshot
from crypto.tests.helpers import create_coin
from django.test import TestCase


class VolumeLeadersAPITests(TestCase):
    def test_orders_coins_by_volume(self):
        snapshot = Snapshot.objects.create()

        for symbol, volume in [
            ("LOW", 100),
            ("HIGH", 900),
            ("MID", 400),
            ("ZERO", 0),
            ("UNKNOWN", None),
        ]:
            create_coin(snapshot, symbol, change_24h=5, volume=volume)

        response = self.client.get("/api/analytics/volume-leaders/")

        self.assertEqual(response.status_code, 200)

        data = response.json()

        symbols = [coin["symbol"] for coin in data]
        self.assertIn("volume", data[0])
        self.assertEqual(symbols, ["HIGH", "MID", "LOW", "ZERO"])
        for coin in data:
            self.assertEqual(
                set(coin),
                {"coin_id", "coin_name", "symbol", "price", "change_24h", "volume"},
            )
        self.assertEqual(Decimal(str(data[0]["volume"])), Decimal("900"))
        self.assertEqual(Decimal(str(data[-1]["volume"])), Decimal("0"))

    def test_no_snapshots_returns_empty_list(self):
        response = self.client.get("/api/analytics/volume-leaders/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])

    def test_unknown_volumes_return_empty_list(self):
        snapshot = Snapshot.objects.create()
        create_coin(snapshot, "UNKNOWN_A", volume=None)
        create_coin(snapshot, "UNKNOWN_B", volume=None)

        response = self.client.get("/api/analytics/volume-leaders/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])

    def test_uses_only_latest_snapshot(self):
        old_snapshot = Snapshot.objects.create()
        create_coin(
            old_snapshot, "OLD", coin_id="old-coin", coin_name="Old coin", volume=99999
        )

        latest_snapshot = Snapshot.objects.create()
        create_coin(
            latest_snapshot, "NEW", coin_id="new-coin", coin_name="New coin", volume=100
        )

        response = self.client.get("/api/analytics/volume-leaders/")

        self.assertEqual(response.status_code, 200)
        symbols = [coin["symbol"] for coin in response.json()]
        self.assertEqual(symbols, ["NEW"])

    def test_returns_only_ten_volume_leaders(self):
        snapshot = Snapshot.objects.create()

        for number in range(12):
            create_coin(
                snapshot,
                f"C{number}",
                coin_id=f"coin-{number}",
                coin_name=f"Coin {number}",
                volume=number * 100,
            )

        response = self.client.get("/api/analytics/volume-leaders/")

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(len(data), 10)

        symbols = [coin["symbol"] for coin in data]
        expected = [f"C{number}" for number in range(11, 1, -1)]
        self.assertEqual(symbols, expected)

    def test_empty_latest_snapshot_returns_empty_list(self):
        old_snapshot = Snapshot.objects.create()
        create_coin(
            old_snapshot, "OLD", coin_id="old-coin", coin_name="Old coin", volume=99999
        )

        # Более новый снимок существует, но монет в нём нет.
        Snapshot.objects.create()

        response = self.client.get("/api/analytics/volume-leaders/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])
