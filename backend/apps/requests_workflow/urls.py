from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import AccessRequestViewSet, RequestItemViewSet

router = DefaultRouter()
router.register("requests", AccessRequestViewSet, basename="requests")
router.register("request-items", RequestItemViewSet, basename="request-items")

urlpatterns = [
    path("", include(router.urls)),
]
