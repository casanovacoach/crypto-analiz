from django.urls import path

from . import views

urlpatterns = [
    path("snapshots/<int:snap_id>/", views.snapshots),
]
