from django.contrib import admin
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from crypto.views import (SnapshotViewSet,
                          WatchlistViewSet,
                          CoinHistoryViewSet,
                          MarketStatsView,
                          TopMoversView,
                          TopVolumeLeaders, SnapshotTaskStartView, SnapshotTaskStatusView)
from django.conf import settings

from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

router = DefaultRouter()
router.register('snapshots', SnapshotViewSet, basename='snapshot')
router.register('coins', CoinHistoryViewSet, basename='coin')
router.register('watchlist', WatchlistViewSet, basename='watchlist')

urlpatterns = [
    path('crypto/', include('crypto.urls')),
    path('admin/', admin.site.urls),
    path('api/', include(router.urls)),
    path('api/token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('api/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('api/analytics/market-stats/', MarketStatsView.as_view(), name='market_stats' ),
    path("api/analytics/top-movers/", TopMoversView.as_view(), name="top-movers"),
    path("api/analytics/volume-leaders/", TopVolumeLeaders.as_view(), name="top-volumes"),
    path("api/snapshot-tasks/", SnapshotTaskStartView.as_view(),name="snapshot-task-start"),
    path("api/snapshot-tasks/<str:task_id>/", SnapshotTaskStatusView.as_view(), name="snapshot-task-status"),
]

if settings.DEBUG:
    from debug_toolbar.toolbar import debug_toolbar_urls

    urlpatterns.extend(debug_toolbar_urls())