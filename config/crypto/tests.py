from django.test import TestCase

from .models import CoinPrice, Snapshot


# Create your tests here.

class CoinFilterTests(TestCase):
    def test_filters_coins_by_symbol(self):
        snapshot = Snapshot.objects.create()

        CoinPrice.objects.create(snapshot = snapshot,
                                 coin_id='bitcoin',
                                 coin_name='Bitcoin',
                                 symbol='BTC',
                                 price=100)
        CoinPrice.objects.create(snapshot = snapshot,
                                 coin_id='ethereum',
                                 coin_name='Ethereum',
                                 symbol='ETH',
                                 price=20)

        response = self.client.get('/api/coins/', {'symbol': 'BTC'})
        coins = response.json()
        self.assertEqual(len(coins), 1)
        self.assertEqual(coins[0]['symbol'], 'BTC')


class SnapshotPaginationTests(TestCase):
    def test_snapshots_are_paginated(self):
        first = Snapshot.objects.create()
        second = Snapshot.objects.create()
        response = self.client.get('/api/snapshots/')
        page = response.json()

        self.assertEqual(page['count'], 2)
        self.assertEqual(len(page['results']), 1)
        self.assertEqual([s['snapshot_id'] for s in page['results']], [first.snapshot_id])

        self.assertIsNotNone(page['next'])
        second_response = self.client.get(page['next'])
        second_page = second_response.json()
        self.assertIsNone(second_page['next'])

        self.assertEqual([s['snapshot_id'] for s in second_page['results']], [second.snapshot_id])