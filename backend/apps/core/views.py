from datetime import timedelta
from django.db import connection
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response

from apps.accounts.models import Role, User
from apps.accounts.permissions import IsSuperAdmin
from apps.audit.models import AuditEvent
from apps.audit.services import log_audit_event
from apps.entitlements.models import Entitlement
from apps.requests_workflow.models import AccessRequest, RequestItem
from apps.requests_workflow.state_machine import (
    STATUS_FULFILLMENT_ISSUE,
    STATUS_IN_PROGRESS,
    STATUS_PENDING_APPROVAL,
    STATUS_PENDING_FULFILLMENT,
)
from apps.systems.models import SystemCatalog
from .models import AppSetting, Notification
from .serializers import AppSettingSerializer, NotificationSerializer


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def health_view(request):
    db_ok = True
    try:
        with connection.cursor() as cur:
            cur.execute("SELECT 1")
    except Exception:
        db_ok = False
    return Response(
        {"status": "ok" if db_ok else "degraded", "database": db_ok},
        status=status.HTTP_200_OK if db_ok else status.HTTP_503_SERVICE_UNAVAILABLE,
    )


@api_view(["GET"])
@permission_classes([permissions.IsAuthenticated])
def dashboard_view(request):
    user = request.user
    today = timezone.localdate()
    is_admin_or_auditor = user.is_superadmin() or user.has_role(Role.CODE_AUDITOR)
    managed_org_ids = user.managed_org_unit_ids()
    owned_sys_ids = user.owned_system_ids()
    admin_sys_ids = user.administered_system_ids()

    # Zakres danych dopasowany do roli
    if is_admin_or_auditor:
        ent_qs = Entitlement.objects.all()
        req_qs = AccessRequest.objects.all()
        users_qs = User.objects.filter(is_active=True)
    elif managed_org_ids:
        ent_qs = Entitlement.objects.filter(
            Q(user=user)
            | Q(user__org_unit_id__in=managed_org_ids)
            | Q(system_id__in=owned_sys_ids)
            | Q(system_id__in=admin_sys_ids)
        )
        req_qs = AccessRequest.objects.filter(
            Q(requester=user)
            | Q(subject_user=user)
            | Q(org_unit_id__in=managed_org_ids)
            | Q(items__system_id__in=owned_sys_ids)
            | Q(items__system_id__in=admin_sys_ids)
        ).distinct()
        users_qs = User.objects.filter(is_active=True, org_unit_id__in=managed_org_ids)
    else:
        ent_qs = Entitlement.objects.filter(
            Q(user=user)
            | Q(system_id__in=owned_sys_ids)
            | Q(system_id__in=admin_sys_ids)
        )
        req_qs = AccessRequest.objects.filter(
            Q(requester=user)
            | Q(subject_user=user)
            | Q(items__system_id__in=owned_sys_ids)
            | Q(items__system_id__in=admin_sys_ids)
        ).distinct()
        users_qs = User.objects.filter(pk=user.pk)

    # Zadania oczekujące na zalogowanego użytkownika
    pending_approvals_qs = RequestItem.objects.filter(status=STATUS_PENDING_APPROVAL)
    if not user.is_superadmin():
        pending_approvals_qs = pending_approvals_qs.filter(system_id__in=owned_sys_ids)
    pending_approvals_qs = pending_approvals_qs.exclude(request__subject_user=user).exclude(
        request__requester=user
    )

    pending_fulfillment_qs = RequestItem.objects.filter(
        status__in=[STATUS_PENDING_FULFILLMENT, STATUS_IN_PROGRESS, STATUS_FULFILLMENT_ISSUE]
    )
    if not user.is_superadmin():
        pending_fulfillment_qs = pending_fulfillment_qs.filter(system_id__in=admin_sys_ids)
    pending_fulfillment_qs = pending_fulfillment_qs.exclude(request__subject_user=user).exclude(
        request__requester=user
    )

    # Statystyki statusów wniosków dla wykresu
    status_counts = (
        req_qs.values("aggregate_status")
        .annotate(count=Count("id"))
        .order_by("-count")
    )
    status_labels = dict(AccessRequest._meta.get_field("aggregate_status").choices)
    chart_data = [
        {
            "status": row["aggregate_status"],
            "label": status_labels.get(row["aggregate_status"], row["aggregate_status"]),
            "count": row["count"],
        }
        for row in status_counts
    ]

    inactive_with_access = (
        ent_qs.filter(user__is_active=False)
        .exclude(status=Entitlement.STATUS_REVOKED)
        .values("user_id")
        .distinct()
        .count()
    )

    overdue_reviews = ent_qs.filter(
        next_review_at__lt=today
    ).exclude(status=Entitlement.STATUS_REVOKED).count()

    # Alerty bezpieczeństwa
    alerts = []
    expired_not_revoked = ent_qs.filter(status=Entitlement.STATUS_EXPIRED_NOT_REVOKED).count()
    if expired_not_revoked:
        alerts.append(
            {
                "severity": "high",
                "title": "Wygasłe, nieodebrane uprawnienia",
                "message": f"Liczba uprawnień po terminie ważności wymagających odebrania: {expired_not_revoked}.",
                "target_url": "/entitlements?status=EXPIRED_NOT_REVOKED",
            }
        )
    if inactive_with_access:
        alerts.append(
            {
                "severity": "critical",
                "title": "Nieaktywne konta posiadające dostępy",
                "message": f"Wykryto {inactive_with_access} nieaktywne konto(a) z nieodebranymi uprawnieniami.",
                "target_url": "/entitlements",
            }
        )
    expiring_count = ent_qs.filter(status=Entitlement.STATUS_EXPIRING).count()
    if expiring_count:
        alerts.append(
            {
                "severity": "medium",
                "title": "Zbliżający się termin ważności",
                "message": f"Liczba uprawnień wygasających w ciągu 30 dni: {expiring_count}.",
                "target_url": "/entitlements?status=EXPIRING",
            }
        )
    if overdue_reviews:
        alerts.append(
            {
                "severity": "medium",
                "title": "Przeglądy po terminie",
                "message": f"Liczba uprawnień z przekroczoną datą przeglądu: {overdue_reviews}.",
                "target_url": "/entitlements",
            }
        )

    # Ostatnie zdarzenia (dla admin/audytor z dziennika audytowego, dla innych własne powiadomienia/wnioski)
    recent_events = []
    if is_admin_or_auditor:
        for ev in AuditEvent.objects.order_by("-created_at")[:8]:
            recent_events.append(
                {
                    "id": str(ev.id),
                    "action": ev.action,
                    "actor": ev.actor_username or "system",
                    "object_type": ev.object_type,
                    "result": ev.result,
                    "created_at": ev.created_at,
                }
            )
    else:
        for r in req_qs.order_by("-updated_at")[:8]:
            recent_events.append(
                {
                    "id": str(r.id),
                    "action": f"Wniosek {r.request_number}",
                    "actor": r.requester.get_full_display_name(),
                    "object_type": r.get_aggregate_status_display(),
                    "result": "SUCCESS",
                    "created_at": r.updated_at,
                }
            )

    # Lista zadań dla użytkownika
    tasks = []
    for item in pending_approvals_qs.select_related("request", "system", "system_role")[:5]:
        tasks.append(
            {
                "id": str(item.id),
                "type": "APPROVAL",
                "title": f"Akceptacja: {item.system.name} – {item.system_role.name}",
                "subtitle": f"{item.request.request_number} • {item.request.subject_user.get_full_display_name()}",
                "target_url": f"/requests/{item.request_id}",
            }
        )
    for item in pending_fulfillment_qs.select_related("request", "system", "system_role")[:5]:
        tasks.append(
            {
                "id": str(item.id),
                "type": "FULFILLMENT",
                "title": f"Realizacja: {item.system.name} – {item.system_role.name}",
                "subtitle": f"{item.request.request_number} • {item.get_status_display()}",
                "target_url": f"/requests/{item.request_id}",
            }
        )

    return Response(
        {
            "kpis": {
                "active_users": users_qs.count(),
                "systems_count": SystemCatalog.objects.filter(is_active=True).count(),
                "active_entitlements": ent_qs.filter(
                    status__in=[Entitlement.STATUS_ACTIVE, Entitlement.STATUS_EXPIRING]
                ).count(),
                "pending_approvals": pending_approvals_qs.count(),
                "pending_fulfillments": pending_fulfillment_qs.count(),
                "expiring_entitlements": expiring_count,
                "expired_not_revoked": expired_not_revoked,
                "overdue_reviews": overdue_reviews,
                "inactive_with_access": inactive_with_access,
            },
            "status_chart": chart_data,
            "alerts": alerts,
            "tasks": tasks,
            "recent_events": recent_events,
        }
    )


class AppSettingViewSet(viewsets.ModelViewSet):
    queryset = AppSetting.objects.all()
    serializer_class = AppSettingSerializer
    permission_classes = [IsSuperAdmin]
    pagination_class = None

    def perform_update(self, serializer):
        obj = serializer.save()
        log_audit_event(
            action="SETTING_UPDATED",
            actor=self.request.user,
            object_type="AppSetting",
            object_id=obj.key,
            metadata={"key": obj.key, "value": obj.value},
            request=self.request,
        )


class NotificationViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = NotificationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Notification.objects.filter(recipient=self.request.user)

    @action(detail=True, methods=["post"])
    def mark_read(self, request, pk=None):
        notif = self.get_object()
        notif.is_read = True
        notif.save(update_fields=["is_read"])
        return Response({"status": "ok"})

    @action(detail=False, methods=["post"])
    def mark_all_read(self, request):
        self.get_queryset().filter(is_read=False).update(is_read=True)
        return Response({"status": "ok"})
