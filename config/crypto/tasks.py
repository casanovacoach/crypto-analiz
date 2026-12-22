from decimal import Decimal

import requests
from celery import shared_task
from crypto.models import CoinPrice, Snapshot
from django.db import transaction
from requests.exceptions import ConnectionError, HTTPError, Timeout

from modules.api_request import CoinGeckoRequest


class RetryableAPIError(Exception):
    pass


COINGECKO_URL = "https://api.coingecko.com/api/v3/coins/markets"

COINGECKO_PARAMS = {
    "vs_currency": "usd",
    "order": "market_cap_desc",
    "per_page": 50,
    "page": 1,
}


@shared_task(
    autoretry_for=(ConnectionError, Timeout, RetryableAPIError),
    retry_backoff=True,
    retry_jitter=False,
    max_retries=3,
)
def fetch_snapshot_task() -> dict[str, int]:
    session = requests.Session()

    provider = CoinGeckoRequest(
        COINGECKO_URL,
        COINGECKO_PARAMS,
        session,
    )

    with provider:
        try:
            coins = provider.fetch_coins_data()
        except HTTPError as exc:
            if exc.response is not None and exc.response.status_code >= 500:
                raise RetryableAPIError("CoinGecko server error") from exc
            raise

    with transaction.atomic():
        snapshot = Snapshot.objects.create()

        for coin in coins:
            CoinPrice.objects.create(
                snapshot=snapshot,
                coin_id=coin.coin_id,
                coin_name=coin.name,
                symbol=coin.symbol,
                price=Decimal(str(coin.price)),
                change_24h=Decimal(str(coin.change_24h)),
                volume=Decimal(str(coin.volume)),
                market_cap=Decimal(str(coin.market_cap)),
            )

    return {
        "snapshot_id": snapshot.snapshot_id,
        "coins_count": len(coins),
    }
