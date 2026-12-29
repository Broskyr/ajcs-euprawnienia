from rest_framework import viewsets
from apps.accounts.permissions import IsSuperAdminOrReadOnly
from apps.audit.services import log_audit_event
from .models import OrganizationalUnit
from .serializers import OrganizationalUnitSerializer


class OrganizationalUnitViewSet(viewsets.ModelViewSet):
    queryset = OrganizationalUnit.objects.select_related("parent", "manager").prefetch_related("deputies", "members").all()
    serializer_class = OrganizationalUnitSerializer
    permission_classes = [IsSuperAdminOrReadOnly]
    filterset_fields = ["is_active", "parent"]
    search_fields = ["name", "short_name", "ad_ou_dn"]
    ordering_fields = ["name", "short_name"]

    def perform_create(self, serializer):
        obj = serializer.save()
        log_audit_event(
            action="ORG_UNIT_CREATED",
            actor=self.request.user,
            object_type="OrganizationalUnit",
            object_id=str(obj.id),
            metadata={"name": obj.name, "short_name": obj.short_name},
            request=self.request,
        )

    def perform_update(self, serializer):
        obj = serializer.save()
        log_audit_event(
            action="ORG_UNIT_UPDATED",
            actor=self.request.user,
            object_type="OrganizationalUnit",
            object_id=str(obj.id),
            metadata={"name": obj.name, "short_name": obj.short_name, "is_active": obj.is_active},
            request=self.request,
        )
