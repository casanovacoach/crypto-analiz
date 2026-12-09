from django.contrib import admin
from django.urls import include, path
from rest_framework.routers import DefaultRouter
from crypto.views import CoinHistoryViewSet

from crypto.views import SnapshotViewSet
from django.conf import settings

router = DefaultRouter()
router.register('snapshots', SnapshotViewSet, basename='snapshot')
router.register('coins', CoinHistoryViewSet, basename='coin')

urlpatterns = [
    path('crypto/', include('crypto.urls')),
    path('admin/', admin.site.urls),
    path('api/', include(router.urls)),
]

if settings.DEBUG:
    from debug_toolbar.toolbar import debug_toolbar_urls

    urlpatterns.extend(debug_toolbar_urls())