from crypto.tasks import fetch_snapshot_task
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Fetch and save cryptocurrency snapshot"

    COINGECKO_URL = "https://api.coingecko.com/api/v3/coins/markets"

    COINGECKO_PARAMS = {
        "vs_currency": "usd",
        "order": "market_cap_desc",
        "per_page": 50,
        "page": 1,
    }

    def handle(self, *args, **options):
        task = fetch_snapshot_task.delay()
        self.stdout.write(f"Задача отправлена в очередь: {task.id}")
