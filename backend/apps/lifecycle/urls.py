from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import (
    AccessReviewViewSet,
    JobProfileItemViewSet,
    JobProfileViewSet,
    SubstitutionViewSet,
    matrix_export_view,
    matrix_view,
    offboarding_candidates_view,
    offboarding_initiate_view,
    report_run_view,
    reports_catalog_view,
)

router = DefaultRouter()
router.register("job-profiles", JobProfileViewSet, basename="job-profiles")
router.register("job-profile-items", JobProfileItemViewSet, basename="job-profile-items")
router.register("substitutions", SubstitutionViewSet, basename="substitutions")
router.register("reviews", AccessReviewViewSet, basename="reviews")

urlpatterns = [
    path("matrix/", matrix_view, name="matrix"),
    path("matrix/export/", matrix_export_view, name="matrix-export"),
    path("offboarding/candidates/", offboarding_candidates_view, name="offboarding-candidates"),
    path("offboarding/<uuid:user_id>/initiate/", offboarding_initiate_view, name="offboarding-initiate"),
    path("reports/", reports_catalog_view, name="reports-catalog"),
    path("reports/<str:report_type>/", report_run_view, name="report-run"),
    path("", include(router.urls)),
]
