from typing import cast

from celery.result import AsyncResult
from crypto.models import CoinPrice, Snapshot, WatchlistItem
from crypto.tasks import fetch_snapshot_task
from django.contrib.auth.models import User
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from rest_framework import status
from rest_framework.mixins import ListModelMixin
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import GenericViewSet, ModelViewSet

from .pagination import SnapshotPagination
from .serializers import (
    CoinHistorySerializer,
    CoinPriceFilterSerializer,
    MarketStatsSerializer,
    SnapshotSerializer,
    TopMoverSerializer,
    TopVolumeLeadersSerializer,
    WatchlistItemSerializer,
)
from .services import (
    add_to_watchlist,
    get_coin_history,
    get_market_stats,
    get_top_movers,
    get_top_volume,
    get_watchlist,
    remove_from_watchlist,
)


class SnapshotTaskStartView(APIView):
    def post(self, request: Request) -> Response:
        task = fetch_snapshot_task.delay()
        return Response(
            {"task_id": task.id},
            status=status.HTTP_202_ACCEPTED,
        )


class SnapshotTaskStatusView(APIView):
    def get(self, request: Request, task_id: str) -> Response:
        task: AsyncResult[dict[str, int]] = AsyncResult(task_id)

        return Response(
            {
                "task_id": task_id,
                "state": task.state,
                "result": task.result if task.successful() else None,
            }
        )


def index(request: HttpRequest) -> HttpResponse:
    return HttpResponse("Страница представления crypto")


def snapshots(request: HttpRequest, snap_id: int) -> HttpResponse:
    return HttpResponse(f"<h1>Снимки</h1><p>id: {snap_id}</p>")


class SnapshotViewSet(ModelViewSet):
    queryset = Snapshot.objects.prefetch_related("coinprice_set").order_by(
        "snapshot_id"
    )
    serializer_class = SnapshotSerializer
    pagination_class = SnapshotPagination
    http_method_names = ["get", "head", "options"]


class CoinHistoryViewSet(ListModelMixin, GenericViewSet):
    serializer_class = CoinHistorySerializer

    def get_queryset(self) -> QuerySet[CoinPrice]:
        filters = CoinPriceFilterSerializer(data=self.request.query_params)
        filters.is_valid(raise_exception=True)

        min_price = filters.validated_data.get("min_price")
        max_price = filters.validated_data.get("max_price")

        symbol = self.request.query_params.get("symbol")

        return get_coin_history(
            symbol=symbol,
            min_price=min_price,
            max_price=max_price,
        )


class WatchlistViewSet(ListModelMixin, GenericViewSet):
    serializer_class = WatchlistItemSerializer
    permission_classes = [IsAuthenticated]
    lookup_field = "symbol"

    def get_queryset(self) -> QuerySet[WatchlistItem]:
        user = cast(User, self.request.user)
        return get_watchlist(user)

    def create(self, request: Request) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        symbol = serializer.validated_data["symbol"]
        user = cast(User, request.user)
        item = add_to_watchlist(user, symbol)

        return Response(self.get_serializer(item).data)

    def destroy(self, request: Request, symbol: str) -> Response:
        user = cast(User, request.user)
        deleted = remove_from_watchlist(user, symbol)

        if not deleted:
            return Response(status=404)

        return Response(status=204)


class MarketStatsView(APIView):
    def get(self, request: Request) -> Response:
        stats = get_market_stats()
        serializer = MarketStatsSerializer(stats)
        return Response(serializer.data)


class TopMoversView(APIView):
    def get(self, request: Request) -> Response:
        coins = get_top_movers()
        serializer = TopMoverSerializer(coins, many=True)
        return Response(serializer.data)


class TopVolumeLeaders(APIView):
    def get(self, request: Request) -> Response:
        coins = get_top_volume()
        serializer = TopVolumeLeadersSerializer(coins, many=True)
        return Response(serializer.data)
