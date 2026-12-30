from django.db.models import Q
from rest_framework import permissions, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.models import Role
from .models import Entitlement
from .serializers import EntitlementSerializer
from .services import refresh_entitlement_expiry_statuses


class EntitlementViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = EntitlementSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["user", "system", "system_role", "status", "needs_verification"]
    search_fields = [
        "user__username",
        "user__first_name",
        "user__last_name",
        "user__display_name",
        "system__name",
        "system_role__name",
        "account_identifier",
        "grant_basis",
    ]
    ordering_fields = ["granted_at", "valid_until", "next_review_at", "status"]

    def get_queryset(self):
        user = self.request.user
        base = Entitlement.objects.select_related(
            "user",
            "user__org_unit",
            "system",
            "system_role",
            "approved_by",
            "fulfilled_by",
            "source_request_item__request",
        ).prefetch_related("history__actor")

        if user.is_superadmin() or user.has_role(Role.CODE_AUDITOR):
            return base

        q = Q(user=user)
        managed_org_ids = user.managed_org_unit_ids()
        if managed_org_ids:
            q |= Q(user__org_unit_id__in=managed_org_ids)
        owned_sys_ids = user.owned_system_ids()
        if owned_sys_ids:
            q |= Q(system_id__in=owned_sys_ids)
        admin_sys_ids = user.administered_system_ids()
        if admin_sys_ids:
            q |= Q(system_id__in=admin_sys_ids)
        return base.filter(q).distinct()

    @action(detail=False, methods=["get"], url_path="my")
    def my_entitlements(self, request):
        qs = (
            Entitlement.objects.filter(user=request.user)
            .select_related(
                "user",
                "user__org_unit",
                "system",
                "system_role",
                "approved_by",
                "fulfilled_by",
                "source_request_item__request",
            )
            .prefetch_related("history__actor")
        )
        serializer = self.get_serializer(qs, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=["post"], url_path="refresh-expiry")
    def refresh_expiry(self, request):
        if not request.user.is_superadmin():
            return Response(
                {"detail": "Tylko Superadministrator może uruchomić przeliczenie terminów."},
                status=403,
            )
        updated = refresh_entitlement_expiry_statuses()
        return Response({"updated_count": updated})
