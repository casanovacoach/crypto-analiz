from rest_framework import serializers

from .models import CoinPrice, Snapshot, WatchlistItem


class CryptoSerializer(serializers.ModelSerializer):
    class Meta:
        model = CoinPrice
        fields = ('coin_id', 'coin_name', 'symbol', 'price')


class SnapshotSerializer(serializers.ModelSerializer):
    prices = CryptoSerializer(
        source='coinprice_set',
        many=True,
        read_only=True,
    )

    class Meta:
        model = Snapshot
        fields = ('snapshot_id', 'created_at', 'prices')


class CoinHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = CoinPrice
        fields = ('snapshot', 'coin_id', 'coin_name', 'symbol', 'price')


class WatchlistItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = WatchlistItem
        fields = ('symbol',)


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

    def validate(self, attrs):
        min_price = attrs.get("min_price")
        max_price = attrs.get("max_price")

        # Здесь проверяем соотношение границ.
        if (
                min_price is not None
                and max_price is not None
                and max_price < min_price
        ):
            raise serializers.ValidationError(
                "Минимальная цена не должна превышать максимальную."
            )
        return attrs


class TopMoverSerializer(serializers.ModelSerializer):
    class Meta:
        model = CoinPrice
        fields = ("coin_id", "coin_name", "symbol", "price", "change_24h")


class TopVolumeLeadersSerializer(serializers.ModelSerializer):
    class Meta:
        model = CoinPrice
        fields = ("coin_id", "coin_name", "symbol", "price", "change_24h", 'volume',)