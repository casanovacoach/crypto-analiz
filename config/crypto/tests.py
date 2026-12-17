from unittest.mock import patch
from io import BytesIO
from urllib.error import URLError, HTTPError
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.test import APIClient
from .exceptions import UnknownSymbolError

from .models import CoinPrice, Snapshot, WatchlistItem

from .services import (
    add_to_watchlist,
    remove_from_watchlist,
    exchange_has_symbol,
    coingecko_has_symbol,
    coinmarketcap_has_symbol,
)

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

    def test_filters_coins_by_price_range(self):
        snapshot = Snapshot.objects.create()

        for symbol, price in [
            ("LOW", 99),
            ("MIN", 100),
            ("MID", 200),
            ("MAX", 500),
            ("HIGH", 501),
        ]:
            CoinPrice.objects.create(
                snapshot=snapshot,
                coin_id=symbol.lower(),
                coin_name=symbol,
                symbol=symbol,
                price=price,
            )

        response = self.client.get(
            "/api/coins/",
            {"min_price": "100", "max_price": "500"},
        )

        self.assertEqual(response.status_code, 200)

        symbols = [coin["symbol"] for coin in response.json()]
        self.assertEqual(symbols, ['MIN', 'MID', 'MAX'])

        response = self.client.get(
            "/api/coins/",
            {"min_price": "200"},
        )

        self.assertEqual(response.status_code, 200)
        symbols = [coin["symbol"] for coin in response.json()]
        self.assertEqual(symbols, ["MID", "MAX", "HIGH"])

        response = self.client.get(
            "/api/coins/",
            {"max_price": "100"},
        )

        self.assertEqual(response.status_code, 200)
        symbols = [coin["symbol"] for coin in response.json()]
        self.assertEqual(symbols, ["LOW", "MIN"])


    def test_rejects_reversed_price_range(self):
        response = self.client.get(
            "/api/coins/",
            {"min_price": "500", "max_price": "100"},
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("non_field_errors", response.json())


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
            CoinPrice.objects.create(
                snapshot=snapshot,
                coin_id=f"coin-{snapshot.snapshot_id}",
                coin_name="Test coin",
                symbol="TST",
                price=100,
            )

        with self.assertNumQueries(3):
            response = self.client.get("/api/snapshots/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["results"]), 3)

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

    def test_coingecko_checks_response_symbols(self):
        body = b'[{"symbol":"eth"},{"symbol":"btc"}]'

        with patch("crypto.services.urlopen", side_effect=[BytesIO(body), BytesIO(body)]):
            self.assertTrue(coingecko_has_symbol("BTC"))
            self.assertFalse(coingecko_has_symbol("SOL"))

    @override_settings(COIN_MARKET_API_KEY="test-key")
    def test_coinmarketcap_checks_response_symbols(self):
        body = b'{"data":[{"symbol":"ETH"},{"symbol":"BTC"}]}'

        with patch("crypto.services.urlopen", side_effect=[BytesIO(body), BytesIO(body)]):
            self.assertTrue(coinmarketcap_has_symbol("BTC"))
            self.assertFalse(coinmarketcap_has_symbol("SOL"))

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
            with self.assertRaisesMessage(UnknownSymbolError, "Такого символа нет на бирже"):
                add_to_watchlist(self.petya, "RUS")

        self.assertFalse(
            WatchlistItem.objects.filter(user=self.petya, symbol="RUS").exists()
        )

    def test_repeated_add_returns_same_item(self):
        with patch("crypto.services.exchange_has_symbol", return_value=True):
            first = add_to_watchlist(self.petya, "BTC")
            second = add_to_watchlist(self.petya, " btc ")

        self.assertEqual(first.pk, second.pk)
        self.assertEqual(
            WatchlistItem.objects.filter(user=self.petya).count(), 1
        )


class WatchlistAPITests(WatchlistTestCase):
    client_class = APIClient

    @override_settings(EXCHANGE_PROVIDER=None)
    def test_missing_provider_returns_500(self):
        self.client.force_authenticate(user=self.petya)

        response = self.client.post(
            "/api/watchlist/",
            {"symbol": "BTC"},
            format="json"
        )

        self.assertEqual(response.status_code, 500)
        self.assertFalse(WatchlistItem.objects.exists())

    @override_settings(EXCHANGE_PROVIDER="coingecko")
    def test_provider_unavailable_returns_503(self):
        self.client.force_authenticate(user=self.petya)

        errors = [
            URLError("Connection failed"),
            TimeoutError(),
            HTTPError("", 429, "Rate limit", {}, None),
        ]

        for error in errors:
            with self.subTest(error=error):
                with patch("crypto.services.urlopen", side_effect=error):
                    response = self.client.post(
                        "/api/watchlist/",
                        {"symbol": "BTC"},
                        format="json"
                    )

                self.assertEqual(response.status_code, 503)
                self.assertFalse(WatchlistItem.objects.exists())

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


class MarketStatsAPITests(TestCase):
    def test_stats_use_latest_snapshot(self):
        old_snapshot = Snapshot.objects.create()
        latest_snapshot = Snapshot.objects.create()

        CoinPrice.objects.create(
            snapshot=old_snapshot,
            coin_id="old-coin",
            coin_name="Old coin",
            symbol="OLD",
            price=999,
            market_cap=9999,
        )

        for coin_id, price, market_cap in [
            ("coin-a", 10, 100),
            ("coin-b", 30, 300),
            ("coin-c", 20, 200),
        ]:
            CoinPrice.objects.create(
                snapshot=latest_snapshot,
                coin_id=coin_id,
                coin_name=coin_id,
                symbol=coin_id.upper(),
                price=price,
                market_cap=market_cap,
            )

        response = self.client.get("/api/analytics/market-stats/")

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["min_price"], 10)
        self.assertEqual(data["max_price"], 30)
        self.assertEqual(data["avg_price"], 20)
        self.assertEqual(data["market_cap"], 600)


    def test_empty_latest_snapshot_returns_nulls(self):
        old_snapshot = Snapshot.objects.create()
        CoinPrice.objects.create(
            snapshot=old_snapshot,
            coin_id="bitcoin",
            coin_name="Bitcoin",
            symbol="BTC",
            price=100,
            market_cap=1000,
        )

        # Последний снимок оставляем пустым.
        Snapshot.objects.create()

        response = self.client.get("/api/analytics/market-stats/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            "min_price": None,
            "max_price": None,
            "avg_price": None,
            "market_cap": None,
        })


    def test_no_snapshots_returns_nulls(self):
        response = self.client.get("/api/analytics/market-stats/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            "min_price": None,
            "max_price": None,
            "avg_price": None,
            "market_cap": None,
        })


class TopMoversAPITests(TestCase):
    def test_orders_coins_by_absolute_change(self):
        snapshot = Snapshot.objects.create()

        for symbol, change in [
            ("UP", 12),
            ("DOWN", -20),
            ("SMALL", 5),
            ("UNKNOWN", None),
        ]:
            CoinPrice.objects.create(
                snapshot=snapshot,
                coin_id=symbol.lower(),
                coin_name=symbol,
                symbol=symbol,
                price=100,
                change_24h=change,
            )

        response = self.client.get("/api/analytics/top-movers/")

        self.assertEqual(response.status_code, 200)
        data = response.json()
        symbols = [coin["symbol"] for coin in data]
        self.assertEqual(symbols, ["DOWN", "UP", "SMALL"])


    def test_returns_only_ten_top_movers(self):
        snapshot = Snapshot.objects.create()

        for number in range(12):
            CoinPrice.objects.create(
                snapshot=snapshot,
                coin_id=f"coin-{number}",
                coin_name=f"Coin {number}",
                symbol=f"C{number}",
                price=100,
                change_24h=number,
            )

        response = self.client.get("/api/analytics/top-movers/")

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(len(data), 10)
        self.assertEqual(data[0]["symbol"], 'C11')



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
            CoinPrice.objects.create(
                snapshot=snapshot,
                coin_id=symbol.lower(),
                coin_name=symbol,
                symbol=symbol,
                price=100,
                change_24h=5,
                volume=volume,
            )

        response = self.client.get("/api/analytics/volume-leaders/")

        self.assertEqual(response.status_code, 200)

        data = response.json()

        symbols = [coin["symbol"] for coin in data]
        self.assertIn("volume", data[0])
        self.assertEqual(symbols, ["HIGH", "MID", "LOW", "ZERO"])


    def test_uses_only_latest_snapshot(self):
        old_snapshot = Snapshot.objects.create()
        CoinPrice.objects.create(
            snapshot=old_snapshot,
            coin_id="old-coin",
            coin_name="Old coin",
            symbol="OLD",
            price=100,
            volume=99999,
        )

        latest_snapshot = Snapshot.objects.create()
        CoinPrice.objects.create(
            snapshot=latest_snapshot,
            coin_id="new-coin",
            coin_name="New coin",
            symbol="NEW",
            price=100,
            volume=100,
        )

        response = self.client.get("/api/analytics/volume-leaders/")

        self.assertEqual(response.status_code, 200)
        symbols = [coin["symbol"] for coin in response.json()]
        self.assertEqual(symbols, ["NEW"])


    def test_returns_only_ten_volume_leaders(self):
        snapshot = Snapshot.objects.create()

        for number in range(12):
            CoinPrice.objects.create(
                snapshot=snapshot,
                coin_id=f"coin-{number}",
                coin_name=f"Coin {number}",
                symbol=f"C{number}",
                price=100,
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
        CoinPrice.objects.create(
            snapshot=old_snapshot,
            coin_id="old-coin",
            coin_name="Old coin",
            symbol="OLD",
            price=100,
            volume=99999,
        )

        # Более новый снимок существует, но монет в нём нет.
        Snapshot.objects.create()

        response = self.client.get("/api/analytics/volume-leaders/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])