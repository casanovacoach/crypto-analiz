import json
from decimal import Decimal
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from django.contrib.auth.models import User
from django.db.models import Avg, F, Max, Min, Q, QuerySet, Sum
from django.db.models.functions import Abs

from .exceptions import (
    ProviderConfigurationError,
    ProviderUnavailableError,
    UnknownSymbolError,
)
from .models import CoinPrice, Snapshot, WatchlistItem


def coingecko_has_symbol(symbol: str) -> bool:
    symbol = symbol.strip().lower()
    params = {
        "vs_currency": "usd",
        "symbols": symbol,
    }
    query = urlencode(params)
    url = f"https://api.coingecko.com/api/v3/coins/markets?{query}"
    with urlopen(url, timeout=10) as response:
        data = response.read()
        coins = json.loads(data)
        for coin in coins:
            if coin["symbol"] == symbol:
                return True
        return False


def coinmarketcap_has_symbol(symbol: str) -> bool:
    symbol = symbol.strip().upper()

    if not settings.COIN_MARKET_API_KEY:
        raise ProviderConfigurationError("Не задан COIN_MARKET_API_KEY")

    headers = {
        "Accept": "application/json",
        "X-CMC_PRO_API_KEY": settings.COIN_MARKET_API_KEY,
    }
    query = urlencode({"symbol": symbol})
    url = f"https://pro-api.coinmarketcap.com/v1/cryptocurrency/map?{query}"
    request = Request(url, headers=headers)
    with urlopen(request, timeout=10) as response:
        payload = json.load(response)
        coins = payload["data"]
        for coin in coins:
            if coin["symbol"].upper() == symbol:
                return True
        return False


def exchange_has_symbol(symbol: str) -> bool:
    try:
        if settings.EXCHANGE_PROVIDER == "coingecko":
            return coingecko_has_symbol(symbol)

        if settings.EXCHANGE_PROVIDER == "coinmarketcap":
            return coinmarketcap_has_symbol(symbol)

    except (URLError, TimeoutError) as exc:
        raise ProviderUnavailableError("Биржа временно недоступна") from exc
    raise ProviderConfigurationError(
        f"Неизвестный провайдер: {settings.EXCHANGE_PROVIDER}"
    )


# дадим последний снимок
def get_latest_snapshot() -> Snapshot | None:
    return Snapshot.objects.order_by("-created_at", "-snapshot_id").first()


# watchlist


def get_watchlist(user: User) -> QuerySet[WatchlistItem]:
    return WatchlistItem.objects.filter(user=user)


def add_to_watchlist(user: User, symbol: str) -> WatchlistItem:
    symbol = symbol.strip().upper()
    symbol_exists = exchange_has_symbol(symbol)
    if not symbol_exists:
        raise UnknownSymbolError("Такого символа нет на бирже")

    item, _ = WatchlistItem.objects.get_or_create(user=user, symbol=symbol)
    return item


def remove_from_watchlist(user: User, symbol: str) -> bool:
    symbol = symbol.strip().upper()
    delete_count, _ = WatchlistItem.objects.filter(user=user, symbol=symbol).delete()
    return delete_count > 0


# Аналитика:


def get_market_stats() -> dict[str, Decimal | None]:
    latest_snapshot = get_latest_snapshot()
    coins = CoinPrice.objects.filter(snapshot=latest_snapshot)
    market_dict = coins.aggregate(
        min_price=Min("price"),
        max_price=Max("price"),
        avg_price=Avg("price"),
        market_cap=Sum("market_cap"),
    )
    return market_dict


def get_top_movers() -> QuerySet[CoinPrice]:
    latest_snapshot = get_latest_snapshot()

    coins = CoinPrice.objects.filter(
        snapshot=latest_snapshot,
        change_24h__isnull=False,
    )

    movers = coins.annotate(movement=Abs(F("change_24h"))).order_by(
        "-movement", "coin_id"
    )[:10]

    return movers


def get_top_volume() -> QuerySet[CoinPrice]:
    latest_snapshot = get_latest_snapshot()

    coins = CoinPrice.objects.filter(
        snapshot=latest_snapshot,
        volume__isnull=False,
    )

    volumes = coins.order_by("-volume", "coin_id")[0:10]

    return volumes


def get_coin_history(
    symbol: str | None,
    min_price: Decimal | None = None,
    max_price: Decimal | None = None,
) -> QuerySet[CoinPrice]:

    coins = CoinPrice.objects.order_by("snapshot_id", "id")

    if symbol:
        coins = coins.filter(symbol__iexact=symbol)

    price_conditions = Q()

    if min_price is not None:
        price_conditions &= Q(price__gte=min_price)

    if max_price is not None:
        price_conditions &= Q(price__lte=max_price)

    coins = coins.filter(price_conditions)

    return coins
