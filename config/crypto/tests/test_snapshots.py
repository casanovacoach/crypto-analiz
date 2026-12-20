from unittest.mock import patch
from django.test import TestCase
from crypto.models import Snapshot
from crypto.tests.helpers import create_coin


class SnapshotPaginationTests(TestCase):
    def test_snapshots_are_paginated(self):
        first = Snapshot.objects.create()
        second = Snapshot.objects.create()

        page = self.client.get("/api/snapshots/").json()
        self.assertEqual(page["count"], 2)
        self.assertEqual([s["snapshot_id"] for s in page["results"]], [first.snapshot_id])
        self.assertIsNotNone(page["next"])

        second_page = self.client.get(page["next"]).json()
        self.assertEqual([s["snapshot_id"] for s in second_page["results"]], [second.snapshot_id])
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
