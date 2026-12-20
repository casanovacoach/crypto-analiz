from celery.result import AsyncResult
from django.http import HttpResponse
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from rest_framework.viewsets import ModelViewSet, GenericViewSet
from rest_framework.mixins import ListModelMixin
from rest_framework.response import Response

from .serializers import (SnapshotSerializer,
                          CoinHistorySerializer,
                          WatchlistItemSerializer,
                          CoinPriceFilterSerializer,
                          TopMoverSerializer,
                          TopVolumeLeadersSerializer, MarketStatsSerializer)

from .pagination import SnapshotPagination
from crypto.models import Snapshot
from .services import (get_watchlist,
                       add_to_watchlist,
                       remove_from_watchlist,
                       get_market_stats,
                       get_top_movers,
                       get_top_volume,
                       get_coin_history)

from rest_framework import status
from crypto.tasks import fetch_snapshot_task

class SnapshotTaskStartView(APIView):
    def post(self, request):
        task = fetch_snapshot_task.delay()
        return Response(
            {"task_id": task.id},
            status=status.HTTP_202_ACCEPTED,
        )

class SnapshotTaskStatusView(APIView):
    def get(self, request, task_id):
        task = AsyncResult(task_id)

        return Response({
            "task_id": task_id,
            "state": task.state,
            "result": task.result if task.successful() else None,
        })

def index(request):
    return HttpResponse('Страница представления crypto')


def snapshots(request, snap_id):
    return HttpResponse(f"<h1>Снимки</h1><p>id: {snap_id}</p>")


class SnapshotViewSet(ModelViewSet):
    queryset = Snapshot.objects.prefetch_related("coinprice_set").order_by('snapshot_id')
    serializer_class = SnapshotSerializer
    pagination_class = SnapshotPagination
    http_method_names = ['get', 'head', 'options']


class CoinHistoryViewSet(ListModelMixin, GenericViewSet):
    serializer_class = CoinHistorySerializer

    def get_queryset(self):
        filters = CoinPriceFilterSerializer(data=self.request.query_params)
        filters.is_valid(raise_exception=True)

        min_price = filters.validated_data.get("min_price")
        max_price = filters.validated_data.get("max_price")

        symbol = self.request.query_params.get('symbol')

        return get_coin_history(
            symbol=symbol,
            min_price=min_price,
            max_price=max_price,
        )


class WatchlistViewSet(ListModelMixin, GenericViewSet):
    serializer_class = WatchlistItemSerializer
    permission_classes = [IsAuthenticated]
    lookup_field = 'symbol'

    def get_queryset(self):
        return get_watchlist(self.request.user)

    def create(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        symbol = serializer.validated_data["symbol"]
        item = add_to_watchlist(request.user, symbol)

        return Response(self.get_serializer(item).data)


    def destroy(self, request, symbol):
        deleted = remove_from_watchlist(request.user, symbol)
        if not deleted:
            return Response(status=404)

        return Response(status=204)


class MarketStatsView(APIView):
    def get(self, request):
        stats = get_market_stats()
        serializer = MarketStatsSerializer(stats)
        return Response(serializer.data)


class TopMoversView(APIView):
    def get(self, request):
        coins = get_top_movers()
        serializer = TopMoverSerializer(coins, many=True)
        return Response(serializer.data)


class TopVolumeLeaders(APIView):
    def get(self, request):
        coins = get_top_volume()
        serializer = TopVolumeLeadersSerializer(coins, many=True)
        return Response(serializer.data)