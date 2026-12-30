from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import SystemCatalogViewSet, SystemRoleViewSet

router = DefaultRouter()
router.register("systems", SystemCatalogViewSet, basename="systems")
router.register("system-roles", SystemRoleViewSet, basename="system-roles")

urlpatterns = [
    path("", include(router.urls)),
]
