from django.test import TestCase

from .models import CoinPrice, Snapshot


# Create your tests here.

class CoinFilterTests(TestCase):
    def test_filters_coins_by_symbol(self):
        snapshot = Snapshot.objects.create()
        bitcoin = CoinPrice.objects.create(snapshot = snapshot, coin_id='bitcoin', coin_name='Bitcoin', symbol='BTC', price=100)
        ethereum = CoinPrice.objects.create(snapshot = snapshot, coin_id='ethereum', coin_name='Ethereum', symbol='ETH', price=20)
        response = self.client.get('/api/coins/', {'symbol': 'BTC'})
        coins  = response.json()
        self.assertEqual(len(coins), 1)
        self.assertEqual(coins[0]['symbol'], 'BTC')