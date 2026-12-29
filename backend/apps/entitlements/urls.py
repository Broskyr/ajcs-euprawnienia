from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import EntitlementViewSet

router = DefaultRouter()
router.register("entitlements", EntitlementViewSet, basename="entitlements")

urlpatterns = [
    path("", include(router.urls)),
]
