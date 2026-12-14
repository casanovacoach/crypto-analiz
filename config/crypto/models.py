from django.db import models

from django.conf import settings

class Snapshot(models.Model):
    snapshot_id = models.BigAutoField(primary_key=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'snapshots'

class CoinPrice(models.Model):
    id = models.BigAutoField(primary_key=True)
    snapshot = models.ForeignKey(Snapshot, on_delete=models.CASCADE)
    coin_id = models.CharField(max_length=200)
    coin_name = models.CharField(max_length=200)
    symbol = models.CharField(max_length=50, null=False)
    price = models.DecimalField(max_digits=40, decimal_places=20)
    change_24h = models.DecimalField(max_digits=40, decimal_places=8, null=True)
    volume = models.DecimalField(max_digits=40, decimal_places=8, null=True)
    market_cap = models.DecimalField(max_digits=40, decimal_places=8, null=True)

    class Meta:
        db_table = 'coin_prices'
        constraints = [
            models.UniqueConstraint(
                fields=['snapshot', 'coin_id'],
                name='unique_snapshot_coin'
            )
        ]


class WatchlistItem(models.Model):
    id = models.BigAutoField(primary_key=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    symbol = models.CharField(max_length=50)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'symbol'],
                name= 'unique_watchlist_user_symbol'
            )
        ]