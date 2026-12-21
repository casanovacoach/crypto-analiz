from types import SimpleNamespace
from unittest.mock import patch

from crypto.models import CoinPrice, Snapshot
from crypto.tasks import fetch_snapshot_task
from crypto.tests.helpers import create_coin
from django.test import TestCase
from requests.exceptions import Timeout


class SnapshotTaskTests(TestCase):
    @patch("crypto.tasks.CoinGeckoRequest.fetch_coins_data")
    def test_task_retries_after_api_timeout(self, mock_fetch):
        mock_fetch.side_effect = [
            Timeout("CoinGecko не ответил"),
            [],
        ]

        result = fetch_snapshot_task.apply(throw=False).get()

        self.assertEqual(mock_fetch.call_count, 2)
        self.assertEqual(result["coins_count"], 0)
        self.assertEqual(Snapshot.objects.count(), 1)

    @patch("crypto.tasks.CoinGeckoRequest.fetch_coins_data")
    def test_task_creates_snapshot_and_coin(self, mock_fetch):
        mock_fetch.return_value = [
            SimpleNamespace(
                coin_id="bitcoin",
                name="Bitcoin",
                symbol="btc",
                price=100,
                change_24h=2,
                volume=1000,
                market_cap=5000,
            )
        ]

        result = fetch_snapshot_task.apply(throw=True).get()

        self.assertEqual(Snapshot.objects.count(), 1)
        self.assertEqual(CoinPrice.objects.count(), 1)
        self.assertEqual(result["coins_count"], 1)
        self.assertEqual(
            result["snapshot_id"],
            Snapshot.objects.get().snapshot_id,
        )


class SnapshotTaskAPITests(TestCase):
    @patch("crypto.views.fetch_snapshot_task.delay")
    def test_start_returns_202_and_task_id(self, mock_delay):
        mock_delay.return_value = SimpleNamespace(id="task-123")

        response = self.client.post("/api/snapshot-tasks/")

        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.json(), {"task_id": "task-123"})
        mock_delay.assert_called_once_with()


class SnapshotPaginationTests(TestCase):
    def test_snapshots_are_paginated(self):
        first = Snapshot.objects.create()
        second = Snapshot.objects.create()

        page = self.client.get("/api/snapshots/").json()
        self.assertEqual(page["count"], 2)
        self.assertEqual(
            [s["snapshot_id"] for s in page["results"]], [first.snapshot_id]
        )
        self.assertIsNotNone(page["next"])

        second_page = self.client.get(page["next"]).json()
        self.assertEqual(
            [s["snapshot_id"] for s in second_page["results"]], [second.snapshot_id]
        )
        self.assertIsNone(second_page["next"])

    @patch("crypto.pagination.SnapshotPagination.page_size", 5)
    def test_snapshots_use_prefetch_for_prices(self):
        snapshots = [
            Snapshot.objects.create(),
            Snapshot.objects.create(),
            Snapshot.objects.create(),
        ]

        for snapshot in snapshots:
            create_coin(
                snapshot,
                "TST",
                coin_id=f"coin-{snapshot.snapshot_id}",
                coin_name="Test coin",
            )

        with self.assertNumQueries(3):
            response = self.client.get("/api/snapshots/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["results"]), 3)
