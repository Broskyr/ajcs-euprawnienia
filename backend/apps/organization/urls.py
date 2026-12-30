from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import OrganizationalUnitViewSet

router = DefaultRouter()
router.register("org-units", OrganizationalUnitViewSet, basename="org-units")

urlpatterns = [
    path("", include(router.urls)),
]
