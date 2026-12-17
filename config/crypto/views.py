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
                          TopVolumeLeadersSerializer)

from .pagination import SnapshotPagination
from crypto.models import CoinPrice, Snapshot
from .services import get_watchlist, add_to_watchlist, remove_from_watchlist, get_market_stats, get_top_movers, get_top_volume

from django.db.models import Q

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

        coins = CoinPrice.objects.order_by('snapshot_id', 'id')
        symbol = self.request.query_params.get('symbol')

        if symbol:
            coins = coins.filter(symbol__iexact=symbol)

        price_conditions = Q()

        if min_price is not None:
            price_conditions &= Q(price__gte=min_price)

        if max_price is not None:
            price_conditions &= Q(price__lte=max_price)

        coins = coins.filter(price_conditions)

        return coins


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
        return Response(get_market_stats())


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