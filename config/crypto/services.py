from .models import WatchlistItem, CoinPrice
from urllib.parse import urlencode
from urllib.request import urlopen, Request
from django.conf import settings

import json

def coingecko_has_symbol(symbol):
    symbol = symbol.strip().lower()
    params = {
        "vs_currency": "usd",
        "symbols": symbol,
    }
    query = urlencode(params)
    url = f'https://api.coingecko.com/api/v3/coins/markets?{query}'
    with urlopen(url, timeout=10) as response:
        data = response.read()
        coins = json.loads(data)
        for coin in coins:
            if coin['symbol'] == symbol:
                return True
        return False

def coinmarketcap_has_symbol(symbol):
    symbol = symbol.strip().upper()
    headers = {
        "Accept": "application/json",
        "X-CMC_PRO_API_KEY": settings.COIN_MARKET_API_KEY,
    }
    query = urlencode({"symbol": symbol})
    url = f'https://pro-api.coinmarketcap.com/v1/cryptocurrency/map?{query}'
    request = Request(url, headers=headers)
    with urlopen(request, timeout=10) as response:
        payload = json.load(response)
        coins = payload["data"]
        for coin in coins:
            if coin["symbol"].upper() == symbol:
                return True
        return False

def exchange_has_symbol(symbol):
    if settings.EXCHANGE_PROVIDER == "coingecko":
        return coingecko_has_symbol(symbol)

    if settings.EXCHANGE_PROVIDER == "coinmarketcap":
        return coinmarketcap_has_symbol(symbol)

    raise ValueError(f"Неизвестный провайдер: {settings.EXCHANGE_PROVIDER}")

def get_watchlist(user):
    return WatchlistItem.objects.filter(user=user)


def add_to_watchlist(user, symbol):
    symbol = symbol.strip().upper()
    symbol_exists = exchange_has_symbol(symbol)
    if not symbol_exists:
        raise ValueError("Такого символа нет на бирже")

    item, created = WatchlistItem.objects.get_or_create(user=user, symbol=symbol)
    return item


def remove_from_watchlist(user, symbol):
    symbol = symbol.strip().upper()
    delete_count, _ = WatchlistItem.objects.filter(user=user, symbol=symbol).delete()
    return delete_count > 0