import hashlib
from pathlib import Path
from django.db.models import Q
from django.http import FileResponse
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.models import Role
from apps.audit.services import log_audit_event
from .models import Document
from .serializers import DocumentSerializer


class DocumentViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = DocumentSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["request", "version_number"]
    search_fields = ["document_number", "request__request_number", "sha256_hash"]

    def get_queryset(self):
        user = self.request.user
        base = Document.objects.select_related("request", "request__subject_user", "generated_by")
        if user.is_superadmin() or user.has_role(Role.CODE_AUDITOR):
            return base
        q = Q(request__requester=user) | Q(request__subject_user=user)
        managed_org_ids = user.managed_org_unit_ids()
        if managed_org_ids:
            q |= Q(request__org_unit_id__in=managed_org_ids)
        sys_ids = user.owned_system_ids() | user.administered_system_ids()
        if sys_ids:
            q |= Q(request__items__system_id__in=sys_ids)
        return base.filter(q).distinct()

    @action(detail=True, methods=["get"], url_path="download")
    def download(self, request, pk=None):
        doc = self.get_object()
        path = Path(doc.file_path)
        if not path.exists():
            return Response(
                {"detail": "Plik dokumentu nie istnieje w magazynie plików."},
                status=status.HTTP_404_NOT_FOUND,
            )
        log_audit_event(
            action="DOCUMENT_DOWNLOADED",
            actor=request.user,
            object_type="Document",
            object_id=str(doc.id),
            metadata={"document_number": doc.document_number},
            request=request,
        )
        return FileResponse(
            open(path, "rb"),
            content_type="application/pdf",
            as_attachment=True,
            filename=f"{doc.document_number}.pdf",
        )

    @action(detail=False, methods=["get"], url_path=r"verify/(?P<token>[0-9a-f-]+)")
    def verify_by_token(self, request, token=None):
        try:
            doc = self.get_queryset().get(verification_token=token)
        except Document.DoesNotExist:
            return Response(
                {"valid": False, "detail": "Dokument nie został odnaleziony lub brak uprawnień do jego weryfikacji."},
                status=status.HTTP_404_NOT_FOUND,
            )
        path = Path(doc.file_path)
        file_exists = path.exists()
        hash_matches = False
        if file_exists:
            actual_hash = hashlib.sha256(path.read_bytes()).hexdigest()
            hash_matches = actual_hash == doc.sha256_hash

        return Response(
            {
                "valid": file_exists and hash_matches,
                "document_number": doc.document_number,
                "request_number": doc.request.request_number,
                "version_number": doc.version_number,
                "generated_at": doc.generated_at,
                "sha256_hash": doc.sha256_hash,
                "file_exists": file_exists,
                "hash_matches": hash_matches,
            }
        )
