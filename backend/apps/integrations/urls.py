from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import (
    ADGroupMappingViewSet,
    ImportJobViewSet,
    SyncHistoryViewSet,
    ad_status_view,
    ad_sync_view,
    ad_test_view,
    data_import_view,
    smtp_send_reminders_view,
    smtp_status_view,
    smtp_test_view,
)

router = DefaultRouter()
router.register("integrations/sync-history", SyncHistoryViewSet, basename="sync-history")
router.register("integrations/ad-group-mappings", ADGroupMappingViewSet, basename="ad-group-mappings")
router.register("integrations/import-jobs", ImportJobViewSet, basename="import-jobs")

urlpatterns = [
    path("integrations/ad/status/", ad_status_view, name="ad-status"),
    path("integrations/ad/test/", ad_test_view, name="ad-test"),
    path("integrations/ad/sync/", ad_sync_view, name="ad-sync"),
    path("integrations/smtp/status/", smtp_status_view, name="smtp-status"),
    path("integrations/smtp/test/", smtp_test_view, name="smtp-test"),
    path("integrations/smtp/send-reminders/", smtp_send_reminders_view, name="smtp-send-reminders"),
    path("integrations/import/", data_import_view, name="data-import"),
    path("", include(router.urls)),
]
