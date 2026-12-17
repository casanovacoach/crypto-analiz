from crypto.models import CoinPrice


def create_coin(snapshot, symbol, **overrides):
    """Создать тестовую монету, переопределив нужные сценарию поля."""
    fields = {
        "snapshot": snapshot,
        "coin_id": symbol.lower(),
        "coin_name": symbol,
        "symbol": symbol,
        "price": 100,
    }
    fields.update(overrides)
    return CoinPrice.objects.create(**fields)
