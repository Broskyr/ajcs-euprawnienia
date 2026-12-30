from django.db.models import ProtectedError
from rest_framework import status, viewsets
from rest_framework.response import Response
from apps.accounts.permissions import IsSuperAdminOrReadOnly
from apps.audit.services import log_audit_event
from .models import SystemCatalog, SystemRole
from .serializers import SystemCatalogSerializer, SystemRoleSerializer


class SystemCatalogViewSet(viewsets.ModelViewSet):
    queryset = (
        SystemCatalog.objects.select_related("owner")
        .prefetch_related("administrators", "roles", "entitlements")
        .all()
    )
    serializer_class = SystemCatalogSerializer
    permission_classes = [IsSuperAdminOrReadOnly]
    filterset_fields = ["is_active", "criticality", "category", "owner"]
    search_fields = ["code", "name", "description", "category"]
    ordering_fields = ["name", "code", "criticality"]

    def perform_create(self, serializer):
        obj = serializer.save()
        log_audit_event(
            action="SYSTEM_CREATED",
            actor=self.request.user,
            object_type="SystemCatalog",
            object_id=str(obj.id),
            metadata={"code": obj.code, "name": obj.name},
            request=self.request,
        )

    def perform_update(self, serializer):
        obj = serializer.save()
        log_audit_event(
            action="SYSTEM_UPDATED",
            actor=self.request.user,
            object_type="SystemCatalog",
            object_id=str(obj.id),
            metadata={"code": obj.code, "name": obj.name, "is_active": obj.is_active},
            request=self.request,
        )

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        code, name, obj_id = instance.code, instance.name, str(instance.id)
        try:
            instance.delete()
        except ProtectedError:
            return Response(
                {
                    "detail": (
                        "Nie można usunąć systemu, ponieważ posiada powiązane wnioski "
                        "lub wpisy w ewidencji uprawnień. Zamiast tego dezaktywuj go w edycji."
                    )
                },
                status=status.HTTP_409_CONFLICT,
            )
        log_audit_event(
            action="SYSTEM_DELETED",
            actor=request.user,
            object_type="SystemCatalog",
            object_id=obj_id,
            metadata={"code": code, "name": name},
            request=request,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class SystemRoleViewSet(viewsets.ModelViewSet):
    queryset = SystemRole.objects.select_related("system").all()
    serializer_class = SystemRoleSerializer
    permission_classes = [IsSuperAdminOrReadOnly]
    filterset_fields = ["system", "is_privileged", "is_active"]
    search_fields = ["code", "name", "system__name"]
