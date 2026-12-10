from _pytest import raises
from django.http import HttpResponse
from rest_framework.permissions import IsAuthenticated
from rest_framework.viewsets import ModelViewSet, GenericViewSet
from rest_framework.mixins import ListModelMixin
from rest_framework.response import Response

from .serializers import SnapshotSerializer, CoinHistorySerializer, WatchlistItemSerializer

from .pagination import SnapshotPagination
from crypto.models import CoinPrice, Snapshot
from .services import get_watchlist, add_to_watchlist, remove_from_watchlist


def index(request):
    return HttpResponse('Страница представления crypto')


def snapshots(request, snap_id):
    return HttpResponse(f"<h1>Снимки</h1><p>id: {snap_id}</p>")


class SnapshotViewSet(ModelViewSet):
    queryset = Snapshot.objects.order_by('snapshot_id')
    serializer_class = SnapshotSerializer
    pagination_class = SnapshotPagination
    http_method_names = ['get', 'head', 'options']


class CoinHistoryViewSet(ListModelMixin, GenericViewSet):
    serializer_class = CoinHistorySerializer

    def get_queryset(self):
        coins = CoinPrice.objects.order_by('snapshot_id', 'id')
        symbol = self.request.query_params.get('symbol')

        if symbol:
            coins = coins.filter(symbol__iexact=symbol)

        return coins


class WatchlistViewSet(ListModelMixin, GenericViewSet):
    serializer_class = WatchlistItemSerializer
    permission_classes = [IsAuthenticated]
    lookup_field = 'symbol'

    def get_queryset(self):
        return get_watchlist(self.request.user)


    def create(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)  # Проверяем тело запроса
        symbol = serializer.validated_data["symbol"]  # Получаем, например, "BTC"
        try:
            item = add_to_watchlist(request.user, symbol)
        except ValueError as exc:
            return Response({"symbol": [str(exc)]}, status=400)

        return Response(self.get_serializer(item).data)


    def destroy(self, request, symbol):
        deleted = remove_from_watchlist(request.user, symbol)
        if not deleted:
            return Response(status=404)

        return Response(status=204)