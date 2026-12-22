from decimal import Decimal

from rest_framework import serializers

from .models import CoinPrice, Snapshot, WatchlistItem


class CryptoSerializer(serializers.ModelSerializer[CoinPrice]):
    class Meta:
        model = CoinPrice
        fields = ("coin_id", "coin_name", "symbol", "price")


class SnapshotSerializer(serializers.ModelSerializer[Snapshot]):
    prices = CryptoSerializer(
        source="coinprice_set",
        many=True,
        read_only=True,
    )

    class Meta:
        model = Snapshot
        fields = ("snapshot_id", "created_at", "prices")


class CoinHistorySerializer(serializers.ModelSerializer[CoinPrice]):
    class Meta:
        model = CoinPrice
        fields = ("snapshot", "coin_id", "coin_name", "symbol", "price")


class WatchlistItemSerializer(serializers.ModelSerializer[WatchlistItem]):
    class Meta:
        model = WatchlistItem
        fields = ("symbol",)


class CoinPriceFilterSerializer(serializers.Serializer):
    min_price = serializers.DecimalField(
        max_digits=40,
        decimal_places=20,
        required=False,
        min_value=0,
    )
    max_price = serializers.DecimalField(
        max_digits=40,
        decimal_places=20,
        required=False,
        min_value=0,
    )

    def validate(self, attrs: dict[str, Decimal]) -> dict[str, Decimal]:
        min_price = attrs.get("min_price")
        max_price = attrs.get("max_price")

        # Здесь проверяем соотношение границ.
        if min_price is not None and max_price is not None and max_price < min_price:
            raise serializers.ValidationError(
                "Минимальная цена не должна превышать максимальную."
            )
        return attrs


class TopMoverSerializer(serializers.ModelSerializer[CoinPrice]):
    class Meta:
        model = CoinPrice
        fields = ("coin_id", "coin_name", "symbol", "price", "change_24h")


class TopVolumeLeadersSerializer(serializers.ModelSerializer[CoinPrice]):
    class Meta:
        model = CoinPrice
        fields = (
            "coin_id",
            "coin_name",
            "symbol",
            "price",
            "change_24h",
            "volume",
        )


class MarketStatsSerializer(serializers.Serializer[dict[str, Decimal | None]]):
    min_price = serializers.DecimalField(
        max_digits=40,
        decimal_places=20,
        allow_null=True,
        coerce_to_string=True,
        read_only=True,
    )
    max_price = serializers.DecimalField(
        max_digits=40,
        decimal_places=20,
        allow_null=True,
        coerce_to_string=True,
        read_only=True,
    )
    avg_price = serializers.DecimalField(
        max_digits=40,
        decimal_places=20,
        allow_null=True,
        coerce_to_string=True,
        read_only=True,
    )
    market_cap = serializers.DecimalField(
        max_digits=50,
        decimal_places=8,
        allow_null=True,
        coerce_to_string=True,
        read_only=True,
    )
