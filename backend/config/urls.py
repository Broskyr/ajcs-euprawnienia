from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)

urlpatterns = [
    path("django-admin/", admin.site.urls),
    # Dokumentacja OpenAPI / Swagger
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
    # API v1
    path("api/v1/", include("apps.core.urls")),
    path("api/v1/", include("apps.accounts.urls")),
    path("api/v1/", include("apps.organization.urls")),
    path("api/v1/", include("apps.systems.urls")),
    path("api/v1/", include("apps.requests_workflow.urls")),
    path("api/v1/", include("apps.entitlements.urls")),
    path("api/v1/", include("apps.documents.urls")),
    path("api/v1/", include("apps.audit.urls")),
    path("api/v1/", include("apps.integrations.urls")),
    path("api/v1/", include("apps.lifecycle.urls")),
]
