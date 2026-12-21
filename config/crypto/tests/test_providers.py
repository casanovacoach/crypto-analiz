from io import BytesIO
from unittest.mock import patch

from crypto.services import (
    coingecko_has_symbol,
    coinmarketcap_has_symbol,
    exchange_has_symbol,
)
from django.test import TestCase, override_settings


class ExchangeProviderTests(TestCase):
    @override_settings(EXCHANGE_PROVIDER="coinmarketcap")
    def test_selects_coinmarketcap_provider(self):
        with patch(
            "crypto.services.coinmarketcap_has_symbol", return_value=True
        ) as marketcap:
            with patch(
                "crypto.services.coingecko_has_symbol", return_value=True
            ) as gecko:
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

        with patch(
            "crypto.services.urlopen", side_effect=[BytesIO(body), BytesIO(body)]
        ):
            self.assertTrue(coingecko_has_symbol("BTC"))
            self.assertFalse(coingecko_has_symbol("SOL"))

    @override_settings(COIN_MARKET_API_KEY="test-key")
    def test_coinmarketcap_checks_response_symbols(self):
        body = b'{"data":[{"symbol":"ETH"},{"symbol":"BTC"}]}'

        with patch(
            "crypto.services.urlopen", side_effect=[BytesIO(body), BytesIO(body)]
        ):
            self.assertTrue(coinmarketcap_has_symbol("BTC"))
            self.assertFalse(coinmarketcap_has_symbol("SOL"))
