import json
from rest_framework import status, viewsets
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response

from apps.accounts.permissions import IsSuperAdmin
from apps.audit.services import log_audit_event
from .ad_service import get_ad_config_status, run_ad_sync, test_ad_connection
from .importer_service import process_import
from .models import ADGroupMapping, ImportJob, SyncHistory
from .serializers import ADGroupMappingSerializer, ImportJobSerializer, SyncHistorySerializer
from .smtp_service import get_smtp_status, send_deadline_reminders, send_notification_email


@api_view(["GET"])
@permission_classes([IsSuperAdmin])
def ad_status_view(request):
    return Response(get_ad_config_status())


@api_view(["POST"])
@permission_classes([IsSuperAdmin])
def ad_test_view(request):
    return Response(test_ad_connection(actor=request.user, request=request))


@api_view(["POST"])
@permission_classes([IsSuperAdmin])
def ad_sync_view(request):
    mode = (request.data.get("mode") or "FULL").upper()
    if mode not in ("FULL", "INCREMENTAL"):
        mode = "FULL"
    sync = run_ad_sync(actor=request.user, mode=mode, request=request)
    return Response(SyncHistorySerializer(sync).data)


class SyncHistoryViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = SyncHistory.objects.select_related("triggered_by").all()
    serializer_class = SyncHistorySerializer
    permission_classes = [IsSuperAdmin]


class ADGroupMappingViewSet(viewsets.ModelViewSet):
    queryset = ADGroupMapping.objects.select_related("role", "org_unit", "system").all()
    serializer_class = ADGroupMappingSerializer
    permission_classes = [IsSuperAdmin]
    pagination_class = None

    def perform_create(self, serializer):
        obj = serializer.save()
        log_audit_event(
            action="AD_GROUP_MAPPING_CREATED",
            actor=self.request.user,
            object_type="ADGroupMapping",
            object_id=str(obj.id),
            metadata={"ad_group_dn": obj.ad_group_dn, "role": obj.role.code},
            request=self.request,
        )


@api_view(["GET"])
@permission_classes([IsSuperAdmin])
def smtp_status_view(request):
    return Response(get_smtp_status())


@api_view(["POST"])
@permission_classes([IsSuperAdmin])
def smtp_test_view(request):
    recipient = (request.data.get("recipient") or request.user.email or "").strip()
    ok, msg = send_notification_email(
        subject="Test konfiguracji SMTP",
        message=(
            "To jest wiadomość testowa potwierdzająca poprawne działanie powiadomień "
            "e-mail w systemie eUprawnienia (KP PSP Oświęcim)."
        ),
        recipients=[recipient],
        details=[
            ("Wywołane przez", request.user.get_full_display_name()),
            ("Odbiorca testowy", recipient or "—"),
            ("Szablon", "HTML (KP PSP Oświęcim) + wersja tekstowa"),
            ("Status integracji", "Konfiguracja SMTP odpowiada poprawnie"),
        ],
        cta_label="Otwórz system eUprawnienia",
        cta_url="/integrations",
        severity="success",
        force=True,
    )
    log_audit_event(
        action="SMTP_TEST_SENT",
        actor=request.user,
        object_type="SMTP",
        result="SUCCESS" if ok else "FAILURE",
        metadata={"recipient": recipient, "message": msg},
        request=request,
    )
    return Response({"ok": ok, "message": msg}, status=status.HTTP_200_OK if ok else status.HTTP_502_BAD_GATEWAY)


@api_view(["POST"])
@permission_classes([IsSuperAdmin])
def smtp_send_reminders_view(request):
    dry_run = bool(request.data.get("dry_run", False))
    result = send_deadline_reminders(dry_run=dry_run, actor=request.user, request=request)
    return Response(result)


@api_view(["POST"])
@permission_classes([IsSuperAdmin])
@parser_classes([MultiPartParser, FormParser])
def data_import_view(request):
    file_obj = request.FILES.get("file")
    if not file_obj:
        return Response({"detail": "Nie przesłano pliku CSV lub XLSX."}, status=status.HTTP_400_BAD_REQUEST)
    import_type = (request.data.get("import_type") or "entitlements").strip()
    dry_run = str(request.data.get("dry_run", "true")).lower() in ("1", "true", "yes")
    raw_mapping = request.data.get("column_mapping")
    mapping = None
    if raw_mapping:
        try:
            mapping = json.loads(raw_mapping) if isinstance(raw_mapping, str) else raw_mapping
        except ValueError:
            return Response({"detail": "Nieprawidłowy format JSON w column_mapping."}, status=status.HTTP_400_BAD_REQUEST)

    try:
        result = process_import(
            import_type=import_type,
            file_obj=file_obj,
            dry_run=dry_run,
            column_mapping=mapping,
            actor=request.user,
            request=request,
        )
        return Response(result)
    except Exception as exc:
        return Response({"detail": f"Błąd przetwarzania pliku: {exc}"}, status=status.HTTP_400_BAD_REQUEST)


class ImportJobViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = ImportJob.objects.select_related("imported_by").all()
    serializer_class = ImportJobSerializer
    permission_classes = [IsSuperAdmin]
