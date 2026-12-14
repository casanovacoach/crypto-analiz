from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from cryptoanalyzer.settings import EXCHANGE_PROVIDER
from .models import CoinPrice, Snapshot, WatchlistItem
from .services import add_to_watchlist, remove_from_watchlist, exchange_has_symbol


class CoinFilterTests(TestCase):
    def test_filters_coins_by_symbol(self):
        snapshot = Snapshot.objects.create()
        CoinPrice.objects.create(
            snapshot=snapshot, coin_id="bitcoin", coin_name="Bitcoin", symbol="BTC", price=100,
        )
        CoinPrice.objects.create(
            snapshot=snapshot, coin_id="ethereum", coin_name="Ethereum", symbol="ETH", price=20,
        )

        response = self.client.get("/api/coins/", {"symbol": "BTC"})
        self.assertEqual([coin["symbol"] for coin in response.json()], ["BTC"])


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


class WatchlistTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.petya = users.create_user(username="petya")
        cls.masha = users.create_user(username="masha")


class ExchangeProviderTests(TestCase):
    @override_settings(EXCHANGE_PROVIDER="coinmarketcap")
    def test_selects_coinmarketcap_provider(self):
        with patch("crypto.services.coinmarketcap_has_symbol", return_value=True) as marketcap:
            with patch("crypto.services.coingecko_has_symbol", return_value=True) as gecko:
                exchange_has_symbol("BTC")

        marketcap.assert_called_once_with("BTC")
        gecko.assert_not_called()

    @override_settings(EXCHANGE_PROVIDER="coingecko")
    def test_selects_coingecko_provider(self):
        with patch("crypto.services.coingecko_has_symbol", return_value=True) as gecko:
            with patch("crypto.services.coinmarketcap_has_symbol") as marketcap:
                exchange_has_symbol("BTC")

        gecko.assert_called_once_with("BTC")
        marketcap.assert_not_called()

class WatchlistItemTests(WatchlistTestCase):
    def test_remove_from_watchlist_twice(self):
        WatchlistItem.objects.create(user=self.petya, symbol="BTC")
        self.assertTrue(remove_from_watchlist(self.petya, "BTC"))
        self.assertFalse(remove_from_watchlist(self.petya, "BTC"))

    def test_remove_only_current_users_coin(self):
        WatchlistItem.objects.create(user=self.petya, symbol="BTC")
        WatchlistItem.objects.create(user=self.masha, symbol="BTC")

        remove_from_watchlist(self.petya, "BTC")
        self.assertTrue(WatchlistItem.objects.filter(user=self.masha, symbol="BTC").exists())
        self.assertFalse(WatchlistItem.objects.filter(user=self.petya, symbol="BTC").exists())

    def test_add_existing_symbol_to_watchlist(self):
        with patch("crypto.services.exchange_has_symbol", return_value=True):
            item = add_to_watchlist(self.petya, "BTC")

        self.assertEqual(item.user, self.petya)
        self.assertEqual(item.symbol, "BTC")

    def test_add_unknown_symbol_to_watchlist(self):
        with patch("crypto.services.exchange_has_symbol", return_value=False):
            with self.assertRaisesMessage(ValueError, "Такого символа нет на бирже"):
                add_to_watchlist(self.petya, "RUS")

        self.assertFalse(WatchlistItem.objects.filter(user=self.petya, symbol="RUS").exists())


class WatchlistAPITests(WatchlistTestCase):
    client_class = APIClient

    def test_unknown_symbol_returns_400(self):
        self.client.force_authenticate(user=self.petya)
        with patch("crypto.services.exchange_has_symbol", return_value=False):
            response = self.client.post("/api/watchlist/", {"symbol": "RUS"}, format="json")

        self.assertEqual(response.status_code, 400)
        self.assertFalse(WatchlistItem.objects.filter(user=self.petya, symbol="RUS").exists())

    def test_user_can_add_coin(self):
        self.client.force_authenticate(user=self.petya)
        with patch("crypto.services.exchange_has_symbol", return_value=True):
            response = self.client.post("/api/watchlist/", {"symbol": "BTC"}, format="json")

        self.assertEqual(response.status_code, 200)
        self.assertTrue(WatchlistItem.objects.filter(user=self.petya, symbol="BTC").exists())

    def test_user_can_delete_only_own_coins(self):
        WatchlistItem.objects.create(user=self.petya, symbol="BTC")
        WatchlistItem.objects.create(user=self.masha, symbol="ETH")
        self.client.force_authenticate(user=self.petya)

        response = self.client.delete("/api/watchlist/BTC/")
        self.assertEqual(response.status_code, 204)
        self.assertFalse(WatchlistItem.objects.filter(user=self.petya, symbol="BTC").exists())

        response = self.client.delete("/api/watchlist/ETH/")
        self.assertEqual(response.status_code, 404)
        self.assertTrue(WatchlistItem.objects.filter(user=self.masha, symbol="ETH").exists())

    def test_user_sees_only_own_coins(self):
        WatchlistItem.objects.create(user=self.petya, symbol="BTC")
        WatchlistItem.objects.create(user=self.masha, symbol="ETH")
        self.client.force_authenticate(user=self.petya)

        response = self.client.get("/api/watchlist/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [{"symbol": "BTC"}])

    def test_guest_cannot_view_watchlist(self):
        response = self.client.get("/api/watchlist/")
        self.assertEqual(response.status_code, 401)
