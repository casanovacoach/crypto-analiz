from http.client import HTTPMessage
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from crypto.exceptions import UnknownSymbolError
from crypto.models import WatchlistItem
from crypto.services import add_to_watchlist, remove_from_watchlist
from django.contrib.auth import get_user_model
from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from rest_framework.test import APIClient


class WatchlistTestCase(TestCase):
    petya: User
    masha: User

    @classmethod
    def setUpTestData(cls) -> None:
        users = get_user_model().objects
        cls.petya = users.create_user(username="petya")
        cls.masha = users.create_user(username="masha")


class WatchlistItemTests(WatchlistTestCase):
    def test_remove_from_watchlist_twice(self):
        WatchlistItem.objects.create(user=self.petya, symbol="BTC")
        self.assertTrue(remove_from_watchlist(self.petya, "BTC"))
        self.assertFalse(remove_from_watchlist(self.petya, "BTC"))

    def test_remove_only_current_users_coin(self):
        WatchlistItem.objects.create(user=self.petya, symbol="BTC")
        WatchlistItem.objects.create(user=self.masha, symbol="BTC")

        remove_from_watchlist(self.petya, "BTC")
        self.assertTrue(
            WatchlistItem.objects.filter(user=self.masha, symbol="BTC").exists()
        )
        self.assertFalse(
            WatchlistItem.objects.filter(user=self.petya, symbol="BTC").exists()
        )

    def test_add_existing_symbol_to_watchlist(self):
        with patch("crypto.services.exchange_has_symbol", return_value=True):
            item = add_to_watchlist(self.petya, "BTC")

        self.assertEqual(item.user, self.petya)
        self.assertEqual(item.symbol, "BTC")

    def test_add_unknown_symbol_to_watchlist(self):
        with patch("crypto.services.exchange_has_symbol", return_value=False):
            with self.assertRaisesMessage(
                UnknownSymbolError, "Такого символа нет на бирже"
            ):
                add_to_watchlist(self.petya, "RUS")

        self.assertFalse(
            WatchlistItem.objects.filter(user=self.petya, symbol="RUS").exists()
        )

    def test_repeated_add_returns_same_item(self):
        with patch("crypto.services.exchange_has_symbol", return_value=True):
            first = add_to_watchlist(self.petya, "BTC")
            second = add_to_watchlist(self.petya, " btc ")

        self.assertEqual(first.pk, second.pk)
        self.assertEqual(WatchlistItem.objects.filter(user=self.petya).count(), 1)


class WatchlistAPITests(WatchlistTestCase):
    client_class = APIClient
    client: APIClient

    @override_settings(EXCHANGE_PROVIDER=None)
    def test_missing_provider_returns_500(self):
        self.client.force_authenticate(user=self.petya)

        response = self.client.post("/api/watchlist/", {"symbol": "BTC"}, format="json")

        self.assertEqual(response.status_code, 500)
        self.assertFalse(WatchlistItem.objects.exists())

    @override_settings(EXCHANGE_PROVIDER="coingecko")
    def test_provider_unavailable_returns_503(self):
        self.client.force_authenticate(user=self.petya)

        errors = [
            URLError("Connection failed"),
            TimeoutError(),
            HTTPError("", 429, "Rate limit", HTTPMessage(), None),
        ]

        for error in errors:
            with self.subTest(error=error):
                with patch("crypto.services.urlopen", side_effect=error):
                    response = self.client.post(
                        "/api/watchlist/", {"symbol": "BTC"}, format="json"
                    )

                self.assertEqual(response.status_code, 503)
                self.assertFalse(WatchlistItem.objects.exists())

    def test_unknown_symbol_returns_400(self):
        self.client.force_authenticate(user=self.petya)
        with patch("crypto.services.exchange_has_symbol", return_value=False):
            response = self.client.post(
                "/api/watchlist/", {"symbol": "RUS"}, format="json"
            )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(
            WatchlistItem.objects.filter(user=self.petya, symbol="RUS").exists()
        )

    def test_user_can_add_coin(self):
        self.client.force_authenticate(user=self.petya)
        with patch("crypto.services.exchange_has_symbol", return_value=True):
            response = self.client.post(
                "/api/watchlist/", {"symbol": "BTC"}, format="json"
            )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            WatchlistItem.objects.filter(user=self.petya, symbol="BTC").exists()
        )

    def test_user_can_delete_only_own_coins(self):
        WatchlistItem.objects.create(user=self.petya, symbol="BTC")
        WatchlistItem.objects.create(user=self.masha, symbol="ETH")
        self.client.force_authenticate(user=self.petya)

        response = self.client.delete("/api/watchlist/BTC/")
        self.assertEqual(response.status_code, 204)
        self.assertFalse(
            WatchlistItem.objects.filter(user=self.petya, symbol="BTC").exists()
        )

        response = self.client.delete("/api/watchlist/ETH/")
        self.assertEqual(response.status_code, 404)
        self.assertTrue(
            WatchlistItem.objects.filter(user=self.masha, symbol="ETH").exists()
        )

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
