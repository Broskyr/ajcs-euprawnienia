from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import AppSettingViewSet, NotificationViewSet, dashboard_view, health_view

router = DefaultRouter()
router.register("settings", AppSettingViewSet, basename="app-settings")
router.register("notifications", NotificationViewSet, basename="notifications")

urlpatterns = [
    path("health/", health_view, name="health"),
    path("dashboard/", dashboard_view, name="dashboard"),
    path("", include(router.urls)),
]
