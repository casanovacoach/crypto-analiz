import csv
from abc import ABC, abstractmethod

from rich.console import Console
from rich.table import Table

from modules.storage import JsonStorage

console = Console()


class Output(ABC):
    def __init__(self, report):
        self.report = report

    @abstractmethod
    def output(self):
        pass


class ConsoleOutput(Output):
    def output(self):
        table = Table(title="Топ Роста и Падения")
        table.add_column("Рост", justify="right", style="green")
        table.add_column("За 24 часа", justify="right", style="green")
        table.add_column("Падение", justify="left", style="red")
        table.add_column("За 24 часа", justify="left", style="red")
        # заполнение таблицы с переводом процентов(float) в string
        for gainer, loser in zip(self.report.top_gainers, self.report.top_losers):
            table.add_row(
                gainer["name"],
                f"{gainer['change_24h']:.2f}%",
                loser["name"],
                f"{loser['change_24h']:.2f}%",
            )

        console.print(table)
        console.print(
            f"Самый крупный по объёму торгов: [bold green]{self.report.highest_volume['name']}[/bold green]"  # noqa: E501
        )
        console.print(
            f"Капитал рынка: [bold green]{self.report.total_market_cap_usd}[/bold green]"  # noqa: E501
        )


class JsonOutput(Output):
    def output(self):
        print(JsonStorage.serialize(self.report.__dict__))


class CsvOutput(Output):
    def output(self):
        with open("crypto_report.csv", "w", newline="", encoding="UTF8") as f:
            dict_csv = []

            for i, coin in enumerate(self.report.top_gainers, start=1):
                dict_csv.append(
                    {
                        "type": "gainer",
                        "rank": i,
                        "name": coin["name"],
                        "symbol": coin["symbol"],
                        "change_24h": coin["change_24h"],
                    }
                )

            for i, coin in enumerate(self.report.top_losers, start=1):
                dict_csv.append(
                    {
                        "type": "loser",
                        "rank": i,
                        "name": coin["name"],
                        "symbol": coin["symbol"],
                        "change_24h": coin["change_24h"],
                    }
                )

            writer = csv.DictWriter(
                f, fieldnames=["type", "rank", "name", "symbol", "change_24h"]
            )

            writer.writeheader()
            writer.writerows(dict_csv)
