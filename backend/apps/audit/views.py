from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from apps.accounts.permissions import CanViewAudit
from .models import AuditEvent
from .serializers import AuditEventSerializer
from .services import verify_audit_chain


class AuditEventViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AuditEvent.objects.select_related("actor").all()
    serializer_class = AuditEventSerializer
    permission_classes = [CanViewAudit]
    filterset_fields = ["action", "result", "object_type", "actor_username"]
    search_fields = ["action", "actor_username", "object_type", "object_id", "correlation_id"]
    ordering_fields = ["created_at", "action"]

    @action(detail=False, methods=["get"], url_path="verify")
    def verify_integrity(self, request):
        return Response(verify_audit_chain())
