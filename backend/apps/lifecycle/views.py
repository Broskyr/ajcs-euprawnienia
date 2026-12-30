import csv
import io
from datetime import timedelta
from django.db import transaction
from django.db.models import Count, Q
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.accounts.models import Role, User
from apps.accounts.permissions import IsSuperAdmin, IsSuperAdminOrReadOnly
from apps.audit.services import log_audit_event
from apps.entitlements.models import Entitlement, EntitlementHistory
from apps.integrations.smtp_service import notify_user
from apps.requests_workflow.models import AccessRequest, Decision, RequestItem, RequestVersion
from apps.requests_workflow.state_machine import STATUS_PENDING_FULFILLMENT
from apps.requests_workflow.views import _generate_request_number
from apps.systems.models import SystemCatalog
from .models import AccessReview, JobProfile, JobProfileItem, ReviewDecision, Substitution
from .serializers import (
    AccessReviewSerializer,
    JobProfileItemSerializer,
    JobProfileSerializer,
    ReviewDecisionSerializer,
    SubstitutionSerializer,
)


def _export_table_response(filename: str, headers: list[str], rows: list[list], fmt: str):
    if fmt == "xlsx":
        import openpyxl

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Raport"
        ws.append(headers)
        for r in rows:
            ws.append([str(c) if c is not None else "" for c in r])
        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        resp = HttpResponse(
            buf.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        resp["Content-Disposition"] = f'attachment; filename="{filename}.xlsx"'
        return resp

    # CSV (UTF-8-SIG dla poprawnego otwierania polskich znaków w Excelu)
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=";")
    writer.writerow(headers)
    for r in rows:
        writer.writerow([str(c) if c is not None else "" for c in r])
    resp = HttpResponse(
        buf.getvalue().encode("utf-8-sig"), content_type="text/csv; charset=utf-8"
    )
    resp["Content-Disposition"] = f'attachment; filename="{filename}.csv"'
    return resp


def _build_matrix_data(request):
    user = request.user
    org_unit_id = request.query_params.get("org_unit")
    search = (request.query_params.get("search") or "").strip()
    ent_status = request.query_params.get("status")
    system_id = request.query_params.get("system")

    from django.conf import settings

    users_qs = User.objects.select_related("org_unit", "ad_identity").all()
    excluded_patterns = [p.strip() for p in getattr(settings, "AD_EXCLUDED_OUS", []) if p.strip()]
    if excluded_patterns:
        excl_q = Q()
        for pat in excluded_patterns:
            excl_q |= Q(ad_identity__distinguished_name__icontains=pat)
        users_qs = users_qs.exclude(excl_q)
    if not (user.is_superadmin() or user.has_role(Role.CODE_AUDITOR)):
        managed = user.managed_org_unit_ids()
        if managed:
            users_qs = users_qs.filter(Q(pk=user.pk) | Q(org_unit_id__in=managed))
        else:
            users_qs = users_qs.filter(pk=user.pk)

    if org_unit_id:
        users_qs = users_qs.filter(org_unit_id=org_unit_id)
    if search:
        users_qs = users_qs.filter(
            Q(username__icontains=search)
            | Q(first_name__icontains=search)
            | Q(last_name__icontains=search)
            | Q(display_name__icontains=search)
            | Q(position__icontains=search)
        )

    systems_qs = SystemCatalog.objects.filter(is_active=True).order_by("name")
    if system_id:
        systems_qs = systems_qs.filter(id=system_id)
    systems = list(systems_qs)

    from django.db.models import Case, IntegerField, Value, When
    from django.db.models.functions import Lower

    users = list(
        users_qs.annotate(
            _last_name_empty=Case(
                When(last_name="", then=Value(1)),
                default=Value(0),
                output_field=IntegerField(),
            )
        ).order_by("_last_name_empty", Lower("last_name"), Lower("first_name"), Lower("username"))[:200]
    )
    user_ids = [u.id for u in users]
    sys_ids = [s.id for s in systems]

    ent_qs = Entitlement.objects.select_related(
        "system", "system_role", "source_request_item__request"
    ).filter(user_id__in=user_ids, system_id__in=sys_ids)

    if ent_status:
        ent_qs = ent_qs.filter(status=ent_status)
    else:
        ent_qs = ent_qs.exclude(status=Entitlement.STATUS_REVOKED)

    cell_map: dict[tuple, list[dict]] = {}
    for ent in ent_qs:
        key = (str(ent.user_id), str(ent.system_id))
        cell_map.setdefault(key, []).append(
            {
                "id": str(ent.id),
                "role_id": str(ent.system_role_id),
                "role_name": ent.system_role.name,
                "is_privileged": ent.system_role.is_privileged,
                "status": ent.status,
                "status_display": ent.get_status_display(),
                "account_identifier": ent.account_identifier,
                "granted_at": str(ent.granted_at),
                "valid_until": str(ent.valid_until) if ent.valid_until else None,
                "grant_basis": ent.grant_basis,
                "request_number": ent.source_request_item.request.request_number
                if ent.source_request_item_id
                else None,
            }
        )

    rows = []
    for u in users:
        cells = {}
        for s in systems:
            entries = cell_map.get((str(u.id), str(s.id)), [])
            if entries:
                cells[str(s.id)] = entries
        rows.append(
            {
                "user_id": str(u.id),
                "display_name": u.get_full_display_name(),
                "username": u.username,
                "position": u.position,
                "org_unit_short": u.org_unit.short_name if u.org_unit else "—",
                "is_active": u.is_active,
                "cells": cells,
            }
        )

    return {
        "systems": [{"id": str(s.id), "code": s.code, "name": s.name} for s in systems],
        "rows": rows,
    }


@api_view(["GET"])
@permission_classes([permissions.IsAuthenticated])
def matrix_view(request):
    return Response(_build_matrix_data(request))


@api_view(["GET"])
@permission_classes([permissions.IsAuthenticated])
def matrix_export_view(request):
    fmt = (request.query_params.get("export_format") or "xlsx").lower()
    data = _build_matrix_data(request)
    headers = ["Osoba", "Login", "Komórka", "Stanowisko", "Aktywne"] + [
        s["name"] for s in data["systems"]
    ]
    rows = []
    for r in data["rows"]:
        line = [
            r["display_name"],
            r["username"],
            r["org_unit_short"],
            r["position"],
            "Tak" if r["is_active"] else "Nie",
        ]
        for s in data["systems"]:
            ents = r["cells"].get(s["id"], [])
            line.append(
                ", ".join(f"{e['role_name']} ({e['status_display']})" for e in ents)
                if ents
                else ""
            )
        rows.append(line)
    log_audit_event(
        action="MATRIX_EXPORTED",
        actor=request.user,
        object_type="Matrix",
        metadata={"format": fmt, "rows": len(rows)},
        request=request,
    )
    return _export_table_response("macierz_uprawnien_KP_PSP", headers, rows, fmt)


class JobProfileViewSet(viewsets.ModelViewSet):
    queryset = JobProfile.objects.prefetch_related(
        "items__system", "items__system_role"
    ).all()
    serializer_class = JobProfileSerializer
    permission_classes = [IsSuperAdminOrReadOnly]
    pagination_class = None


class JobProfileItemViewSet(viewsets.ModelViewSet):
    queryset = JobProfileItem.objects.select_related("profile", "system", "system_role").all()
    serializer_class = JobProfileItemSerializer
    permission_classes = [IsSuperAdminOrReadOnly]
    filterset_fields = ["profile", "system"]
    pagination_class = None


class SubstitutionViewSet(viewsets.ModelViewSet):
    queryset = Substitution.objects.select_related(
        "principal", "deputy", "org_unit", "system"
    ).all()
    serializer_class = SubstitutionSerializer
    permission_classes = [IsSuperAdminOrReadOnly]
    filterset_fields = ["scope_type", "is_active", "principal", "deputy"]
    pagination_class = None

    def perform_create(self, serializer):
        obj = serializer.save(created_by=self.request.user)
        log_audit_event(
            action="SUBSTITUTION_CREATED",
            actor=self.request.user,
            object_type="Substitution",
            object_id=str(obj.id),
            metadata={
                "principal": obj.principal.username,
                "deputy": obj.deputy.username,
                "scope_type": obj.scope_type,
                "start_date": str(obj.start_date),
                "end_date": str(obj.end_date),
            },
            request=self.request,
        )


class AccessReviewViewSet(viewsets.ModelViewSet):
    serializer_class = AccessReviewSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["status", "system"]
    pagination_class = None

    def get_queryset(self):
        user = self.request.user
        base = AccessReview.objects.select_related("system", "owner").prefetch_related(
            "decisions__actor", "decisions__entitlement__user", "decisions__entitlement__system_role"
        )
        if user.is_superadmin() or user.has_role(Role.CODE_AUDITOR):
            return base
        return base.filter(Q(owner=user) | Q(system_id__in=user.owned_system_ids())).distinct()

    def perform_create(self, serializer):
        user = self.request.user
        system = serializer.validated_data["system"]
        if not (user.is_superadmin() or system.id in user.owned_system_ids()):
            raise PermissionDenied("Tylko Superadministrator lub właściciel systemu może uruchomić przegląd.")
        obj = serializer.save(owner=serializer.validated_data.get("owner") or system.owner or user)
        active_count = Entitlement.objects.filter(system=system).exclude(status=Entitlement.STATUS_REVOKED).count()
        if obj.owner:
            notify_user(
                recipient=obj.owner,
                event_type="ACCESS_REVIEW_CREATED",
                title=f"Nowy przegląd uprawnień: {system.name}",
                headline=f"Zaplanowano przegląd uprawnień dla systemu {system.name}",
                message="Prosimy o przeprowadzenie okresowej weryfikacji (recertyfikacji) aktywnych dostępów przed wskazanym terminem.",
                target_url="/reviews",
                severity="warning",
                badge_label="Przegląd okresowy",
                cta_label="Przejdź do przeglądów",
                details=[
                    ("System", system.name),
                    ("Tytuł przeglądu", obj.title or f"Przegląd {system.name}"),
                    ("Termin realizacji", str(obj.due_date)),
                    ("Liczba dostępów do weryfikacji", str(active_count)),
                    ("Utworzył", user.get_full_display_name()),
                ],
            )
        log_audit_event(
            action="ACCESS_REVIEW_CREATED",
            actor=user,
            object_type="AccessReview",
            object_id=str(obj.id),
            metadata={"system": system.code, "due_date": str(obj.due_date)},
            request=self.request,
        )

    @action(detail=True, methods=["get"], url_path="entitlements")
    def review_entitlements(self, request, pk=None):
        review = self.get_object()
        ents = (
            Entitlement.objects.filter(system=review.system)
            .exclude(status=Entitlement.STATUS_REVOKED)
            .select_related("user", "user__org_unit", "system_role")
        )
        decided = {str(d.entitlement_id): d for d in review.decisions.all()}
        data = []
        for e in ents:
            dec = decided.get(str(e.id))
            data.append(
                {
                    "id": str(e.id),
                    "user_display_name": e.user.get_full_display_name(),
                    "user_is_active": e.user.is_active,
                    "org_unit_short": e.user.org_unit.short_name if e.user.org_unit else "—",
                    "system_role_name": e.system_role.name,
                    "status": e.status,
                    "status_display": e.get_status_display(),
                    "granted_at": str(e.granted_at),
                    "valid_until": str(e.valid_until) if e.valid_until else None,
                    "last_reviewed_at": str(e.last_reviewed_at) if e.last_reviewed_at else None,
                    "decision": ReviewDecisionSerializer(dec).data if dec else None,
                }
            )
        return Response(data)

    @action(detail=True, methods=["post"], url_path="decide")
    def decide(self, request, pk=None):
        review = self.get_object()
        user = request.user
        if not (user.is_superadmin() or review.system_id in user.owned_system_ids()):
            raise PermissionDenied("Nie masz uprawnień do podejmowania decyzji w tym przeglądzie.")

        ent_id = request.data.get("entitlement")
        decision_val = (request.data.get("decision") or "").upper()
        comment = (request.data.get("comment") or "").strip()
        if decision_val not in ("CONFIRM", "REVOKE", "MODIFY", "EXTRA_VERIFY"):
            raise ValidationError({"decision": "Nieprawidłowa decyzja przeglądowa."})

        today = timezone.localdate()
        linked_req_num = ""

        with transaction.atomic():
            ent = Entitlement.objects.select_related("user", "system", "system_role").get(
                pk=ent_id, system=review.system
            )
            if decision_val == "CONFIRM":
                ent.last_reviewed_at = today
                ent.next_review_at = today + timedelta(days=review.system.review_frequency_days or 180)
                if ent.status == Entitlement.STATUS_TO_VERIFY:
                    ent.status = Entitlement.STATUS_ACTIVE
                ent.needs_verification = False
                ent.save()
                EntitlementHistory.objects.create(
                    entitlement=ent,
                    actor=user,
                    event_type="REVIEW_CONFIRMED",
                    new_state={"last_reviewed_at": str(today), "next_review_at": str(ent.next_review_at)},
                    reason=comment or f"Potwierdzono podczas przeglądu {review.title or review.system.name}",
                )
            elif decision_val == "REVOKE":
                ent.status = Entitlement.STATUS_PENDING_REVOCATION
                ent.save(update_fields=["status", "updated_at"])
                org_unit = ent.user.org_unit or review.owner.org_unit
                if org_unit:
                    req_num = _generate_request_number()
                    ar = AccessRequest.objects.create(
                        request_number=req_num,
                        request_type=AccessRequest.TYPE_REVOKE,
                        aggregate_status="IN_FULFILLMENT",
                        current_version=1,
                        requester=user,
                        subject_user=ent.user,
                        org_unit=org_unit,
                        subject_position=ent.user.position,
                        justification=comment or f"Odebranie wynikające z okresowego przeglądu ({review.system.name}).",
                        submitted_at=timezone.now(),
                    )
                    RequestItem.objects.create(
                        request=ar,
                        version_number=1,
                        system=ent.system,
                        system_role=ent.system_role,
                        operation_type=AccessRequest.TYPE_REVOKE,
                        status=STATUS_PENDING_FULFILLMENT,
                        account_identifier=ent.account_identifier,
                        approver=user,
                        approved_at=timezone.now(),
                    )
                    RequestVersion.objects.create(
                        request=ar, version_number=1, created_by=user, change_reason="Wniosek z przeglądu okresowego"
                    )
                    linked_req_num = req_num
            elif decision_val == "EXTRA_VERIFY":
                ent.status = Entitlement.STATUS_TO_VERIFY
                ent.needs_verification = True
                ent.save(update_fields=["status", "needs_verification", "updated_at"])

            rd, _ = ReviewDecision.objects.update_or_create(
                review=review,
                entitlement=ent,
                defaults={
                    "actor": user,
                    "decision": decision_val,
                    "comment": comment,
                    "linked_request_number": linked_req_num,
                },
            )
            log_audit_event(
                action="REVIEW_DECISION_RECORDED",
                actor=user,
                object_type="ReviewDecision",
                object_id=str(rd.id),
                metadata={
                    "review": str(review.id),
                    "entitlement": str(ent.id),
                    "decision": decision_val,
                    "linked_request": linked_req_num,
                },
                request=request,
            )

        return Response(ReviewDecisionSerializer(rd).data)

    @action(detail=True, methods=["post"], url_path="complete")
    def complete_review(self, request, pk=None):
        review = self.get_object()
        if not (request.user.is_superadmin() or review.system_id in request.user.owned_system_ids()):
            raise PermissionDenied("Brak uprawnień do zakończenia tego przeglądu.")
        review.status = "COMPLETED"
        review.completed_at = timezone.now()
        review.save(update_fields=["status", "completed_at"])
        return Response(self.get_serializer(review).data)


@api_view(["GET"])
@permission_classes([permissions.IsAuthenticated])
def offboarding_candidates_view(request):
    user = request.user
    if not (user.is_superadmin() or user.has_role(Role.CODE_AUDITOR) or user.managed_org_unit_ids()):
        raise PermissionDenied("Brak uprawnień do modułu offboardingu.")

    users_qs = (
        User.objects.select_related("org_unit")
        .annotate(
            active_entitlements=Count(
                "entitlements", filter=~Q(entitlements__status=Entitlement.STATUS_REVOKED)
            )
        )
        .filter(active_entitlements__gt=0)
        .order_by("is_active", "last_name", "first_name")
    )
    if not (user.is_superadmin() or user.has_role(Role.CODE_AUDITOR)):
        users_qs = users_qs.filter(org_unit_id__in=user.managed_org_unit_ids())

    data = [
        {
            "id": str(u.id),
            "display_name": u.get_full_display_name(),
            "username": u.username,
            "org_unit_short": u.org_unit.short_name if u.org_unit else "—",
            "position": u.position,
            "is_active": u.is_active,
            "active_entitlements_count": u.active_entitlements,
        }
        for u in users_qs
    ]
    return Response(data)


@api_view(["POST"])
@permission_classes([permissions.IsAuthenticated])
def offboarding_initiate_view(request, user_id):
    actor = request.user
    target = User.objects.select_related("org_unit").get(pk=user_id)
    if not (actor.is_superadmin() or (target.org_unit_id in actor.managed_org_unit_ids())):
        raise PermissionDenied("Możesz zainicjować offboarding wyłącznie dla podległej osoby lub jako Superadministrator.")

    ents = list(
        Entitlement.objects.filter(user=target)
        .exclude(status=Entitlement.STATUS_REVOKED)
        .select_related("system", "system_role")
    )
    if not ents:
        raise ValidationError({"detail": "Ta osoba nie posiada żadnych nieodebranych uprawnień."})

    reason = (request.data.get("reason") or "Zakończenie służby / zatrudnienia (offboarding)").strip()
    org_unit = target.org_unit or actor.org_unit
    if not org_unit:
        raise ValidationError({"detail": "Osoba nie ma przypisanej komórki organizacyjnej."})

    with transaction.atomic():
        req_num = _generate_request_number()
        ar = AccessRequest.objects.create(
            request_number=req_num,
            request_type=AccessRequest.TYPE_BULK_REVOKE,
            aggregate_status="IN_FULFILLMENT",
            current_version=1,
            requester=actor,
            subject_user=target,
            org_unit=org_unit,
            subject_position=target.position,
            justification=reason,
            submitted_at=timezone.now(),
        )
        for ent in ents:
            ent.status = Entitlement.STATUS_PENDING_REVOCATION
            ent.save(update_fields=["status", "updated_at"])
            RequestItem.objects.create(
                request=ar,
                version_number=1,
                system=ent.system,
                system_role=ent.system_role,
                operation_type=AccessRequest.TYPE_BULK_REVOKE,
                status=STATUS_PENDING_FULFILLMENT,
                account_identifier=ent.account_identifier,
                approver=actor,
                approved_at=timezone.now(),
            )
            for adm in ent.system.administrators.all():
                notify_user(
                    recipient=adm,
                    event_type="OFFBOARDING_TASK",
                    title=f"Offboarding: {target.get_full_display_name()} ({req_num})",
                    headline=f"Pilne odebranie dostępu (offboarding): {ent.system.name}",
                    message="Zainicjowano procedurę offboardingu. Prosimy o niezwłoczne odebranie dostępu w systemie docelowym i potwierdzenie w aplikacji.",
                    target_url=f"/requests/{ar.id}",
                    severity="danger",
                    badge_label="Offboarding",
                    cta_label="Przejdź do zadania offboardingu",
                    details=[
                        ("Numer wniosku", req_num),
                        ("Osoba (komu odebrać)", target.get_full_display_name()),
                        ("Komórka organizacyjna", org_unit.name),
                        ("System", ent.system.name),
                        ("Rola / zakres", ent.system_role.name),
                        ("Konto w systemie", ent.account_identifier or target.username),
                        ("Zlecił", actor.get_full_display_name()),
                    ],
                    note_title="Powód (po co)" if reason else "",
                    note_text=reason,
                )
        RequestVersion.objects.create(
            request=ar, version_number=1, created_by=actor, change_reason="Inicjacja procedury offboardingu"
        )
        log_audit_event(
            action="OFFBOARDING_INITIATED",
            actor=actor,
            object_type="AccessRequest",
            object_id=str(ar.id),
            metadata={"target_user": target.username, "request_number": req_num, "items_count": len(ents)},
            request=request,
        )

    return Response(
        {"request_id": str(ar.id), "request_number": req_num, "items_created": len(ents)},
        status=status.HTTP_201_CREATED,
    )


REPORT_CATALOG = [
    ("privileged_access", "Uprawnienia administracyjne / uprzywilejowane"),
    ("inactive_with_access", "Dostępy osób nieaktywnych"),
    ("expiring_and_expired", "Dostępy czasowe, wygasające i wygasłe"),
    ("unverified_no_basis", "Dostępy bez udokumentowanej podstawy nadania"),
    ("open_requests", "Niezrealizowane wnioski"),
    ("decisions_history", "Historia decyzji właścicieli systemów"),
    ("review_results", "Wyniki okresowych przeglądów"),
    ("all_entitlements", "Pełna ewidencja uprawnień"),
]


@api_view(["GET"])
@permission_classes([permissions.IsAuthenticated])
def reports_catalog_view(request):
    return Response([{"code": c, "label": l} for c, l in REPORT_CATALOG])


@api_view(["GET"])
@permission_classes([permissions.IsAuthenticated])
def report_run_view(request, report_type: str):
    user = request.user
    if not (
        user.is_superadmin()
        or user.has_role(Role.CODE_AUDITOR)
        or user.has_role(Role.CODE_SYSTEM_OWNER)
        or user.has_role(Role.CODE_ORG_MANAGER)
    ):
        raise PermissionDenied("Brak uprawnień do generowania raportów.")

    fmt = (request.query_params.get("export_format") or "json").lower()

    if report_type in (
        "privileged_access",
        "inactive_with_access",
        "expiring_and_expired",
        "unverified_no_basis",
        "all_entitlements",
    ):
        qs = Entitlement.objects.select_related("user", "user__org_unit", "system", "system_role")
        if report_type == "privileged_access":
            qs = qs.filter(system_role__is_privileged=True).exclude(status=Entitlement.STATUS_REVOKED)
        elif report_type == "inactive_with_access":
            qs = qs.filter(user__is_active=False).exclude(status=Entitlement.STATUS_REVOKED)
        elif report_type == "expiring_and_expired":
            qs = qs.filter(status__in=[Entitlement.STATUS_EXPIRING, Entitlement.STATUS_EXPIRED_NOT_REVOKED])
        elif report_type == "unverified_no_basis":
            qs = qs.filter(needs_verification=True)

        headers = ["Osoba", "Login", "Aktywne konto", "Komórka", "System", "Rola", "Status", "Nadano", "Ważne do", "Podstawa"]
        rows = [
            [
                e.user.get_full_display_name(),
                e.user.username,
                "Tak" if e.user.is_active else "Nie",
                e.user.org_unit.short_name if e.user.org_unit else "—",
                e.system.name,
                e.system_role.name,
                e.get_status_display(),
                str(e.granted_at),
                str(e.valid_until) if e.valid_until else "Bezterminowo",
                e.grant_basis,
            ]
            for e in qs[:500]
        ]
    elif report_type == "open_requests":
        qs = AccessRequest.objects.exclude(
            aggregate_status__in=["COMPLETED", "PARTIALLY_COMPLETED", "REJECTED", "CANCELLED"]
        ).select_related("requester", "subject_user", "org_unit")
        headers = ["Numer", "Typ", "Status", "Osoba", "Wnioskodawca", "Komórka", "Data utworzenia"]
        rows = [
            [
                r.request_number,
                r.get_request_type_display(),
                r.get_aggregate_status_display(),
                r.subject_user.get_full_display_name(),
                r.requester.get_full_display_name(),
                r.org_unit.short_name,
                r.created_at.strftime("%Y-%m-%d %H:%M"),
            ]
            for r in qs[:500]
        ]
    elif report_type == "decisions_history":
        qs = Decision.objects.select_related("request_item__request", "request_item__system").order_by("-created_at")
        headers = ["Data", "Wniosek", "System", "Osoba decyzyjna", "Rola", "Decyzja", "Uzasadnienie"]
        rows = [
            [
                d.created_at.strftime("%Y-%m-%d %H:%M"),
                d.request_item.request.request_number,
                d.request_item.system.name,
                d.actor_name,
                d.actor_role,
                d.get_decision_display(),
                d.justification,
            ]
            for d in qs[:500]
        ]
    elif report_type == "review_results":
        qs = ReviewDecision.objects.select_related("review__system", "entitlement__user", "actor").order_by("-created_at")
        headers = ["Data", "System", "Osoba", "Decyzja", "Wykonał", "Wniosek powiązany", "Komentarz"]
        rows = [
            [
                rd.created_at.strftime("%Y-%m-%d %H:%M"),
                rd.review.system.name,
                rd.entitlement.user.get_full_display_name(),
                rd.get_decision_display(),
                rd.actor.get_full_display_name() if rd.actor else "System",
                rd.linked_request_number or "—",
                rd.comment,
            ]
            for rd in qs[:500]
        ]
    else:
        return Response({"detail": "Nieznany typ raportu."}, status=404)

    log_audit_event(
        action="REPORT_GENERATED",
        actor=user,
        object_type="Report",
        object_id=report_type,
        metadata={"format": fmt, "rows": len(rows)},
        request=request,
    )

    if fmt in ("csv", "xlsx"):
        return _export_table_response(f"raport_{report_type}", headers, rows, fmt)
    return Response({"report_type": report_type, "headers": headers, "rows": rows, "count": len(rows)})
