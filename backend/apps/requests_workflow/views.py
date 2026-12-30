from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.accounts.models import Role, User
from apps.accounts.permissions import CanCreateRequest
from apps.audit.services import log_audit_event
from apps.core.models import AppSetting
from apps.documents.services import generate_request_pdf
from apps.entitlements.services import apply_fulfilled_request_item
from apps.integrations.smtp_service import notify_user
from apps.systems.models import SystemCatalog, SystemRole
from .models import AccessRequest, Decision, Fulfillment, RequestItem, RequestVersion
from .serializers import (
    AccessRequestCreateSerializer,
    AccessRequestDetailSerializer,
    AccessRequestListSerializer,
    DecisionInputSerializer,
    FulfillmentInputSerializer,
    RequestItemSerializer,
    ReviseRequestInputSerializer,
)
from .state_machine import (
    COMPLETION_PDF_AGGREGATE_STATUSES,
    STATUS_APPROVED,
    STATUS_CANCELLED,
    STATUS_DRAFT,
    STATUS_FULFILLED,
    STATUS_FULFILLMENT_ISSUE,
    STATUS_IN_PROGRESS,
    STATUS_PENDING_APPROVAL,
    STATUS_PENDING_FULFILLMENT,
    STATUS_REJECTED,
    STATUS_RETURNED,
    calculate_aggregate_status,
    can_transition,
)


def _generate_request_number() -> str:
    year = timezone.localdate().year
    prefix = f"WN/{year}/"
    last = (
        AccessRequest.objects.select_for_update()
        .filter(request_number__startswith=prefix)
        .order_by("-request_number")
        .first()
    )
    seq = 1
    if last:
        try:
            seq = int(last.request_number.split("/")[-1]) + 1
        except (ValueError, IndexError):
            seq = AccessRequest.objects.filter(request_number__startswith=prefix).count() + 1
    return f"{prefix}{seq:06d}"


def _build_snapshot(access_request: AccessRequest) -> dict:
    return {
        "request_number": access_request.request_number,
        "request_type": access_request.request_type,
        "subject_user_id": str(access_request.subject_user_id),
        "org_unit_id": str(access_request.org_unit_id),
        "justification": access_request.justification,
        "notes": access_request.notes,
        "items": [
            {
                "system_id": str(it.system_id),
                "system_name": it.system.name,
                "system_role_id": str(it.system_role_id),
                "system_role_name": it.system_role.name,
                "operation_type": it.operation_type,
                "valid_from": str(it.valid_from) if it.valid_from else None,
                "valid_until": str(it.valid_until) if it.valid_until else None,
                "account_identifier": it.account_identifier,
                "item_notes": it.item_notes,
            }
            for it in access_request.items.select_related("system", "system_role").all()
        ],
    }


def _recalculate_and_maybe_generate_pdf(access_request: AccessRequest, actor, http_request=None):
    statuses = list(access_request.items.values_list("status", flat=True))
    new_agg = calculate_aggregate_status(statuses)
    prev_agg = access_request.aggregate_status
    access_request.aggregate_status = new_agg

    update_fields = ["aggregate_status", "updated_at"]
    became_completed = (
        new_agg in COMPLETION_PDF_AGGREGATE_STATUSES
        and prev_agg not in COMPLETION_PDF_AGGREGATE_STATUSES
    )
    if became_completed:
        access_request.completed_at = timezone.now()
        update_fields.append("completed_at")

    access_request.save(update_fields=update_fields)

    if became_completed:
        generate_request_pdf(access_request, actor=actor, request=http_request)
        items_summary = ", ".join(
            f"{it.system.name} ({it.system_role.name} – {it.get_status_display()})"
            for it in access_request.items.select_related("system", "system_role").all()
        )
        notify_user(
            recipient=access_request.requester,
            event_type="REQUEST_COMPLETED",
            title=f"Wniosek zakończony: {access_request.request_number}",
            headline=f"Wniosek {access_request.request_number} został zakończony",
            message="Wszystkie pozycje wniosku osiągnęły status końcowy. Wygenerowano elektroniczny dokument PDF.",
            target_url=f"/requests/{access_request.id}",
            severity="success",
            badge_label="Zakończono obieg",
            cta_label="Otwórz wniosek i pobierz PDF",
            details=[
                ("Numer wniosku", access_request.request_number),
                ("Typ operacji", access_request.get_request_type_display()),
                ("Osoba objęta wnioskiem", access_request.subject_user.get_full_display_name()),
                ("Komórka organizacyjna", access_request.org_unit.name),
                ("Zakres (system / rola)", items_summary or "—"),
                ("Status zbiorczy", access_request.get_aggregate_status_display()),
            ],
            note_title="Uzasadnienie wniosku" if access_request.justification else "",
            note_text=access_request.justification,
        )


def _sod_block_same_approver_and_admin() -> bool:
    setting = AppSetting.objects.filter(key="sod_block_same_approver_and_admin").first()
    if setting and isinstance(setting.value, dict) and "enabled" in setting.value:
        return bool(setting.value["enabled"])
    return bool(getattr(settings, "SOD_BLOCK_SAME_APPROVER_AND_ADMIN", True))


class AccessRequestViewSet(viewsets.ModelViewSet):
    permission_classes = [CanCreateRequest]
    filterset_fields = ["aggregate_status", "request_type", "org_unit", "subject_user", "requester"]
    search_fields = [
        "request_number",
        "justification",
        "subject_user__first_name",
        "subject_user__last_name",
        "subject_user__display_name",
        "requester__username",
    ]
    ordering_fields = ["created_at", "request_number", "aggregate_status"]

    def get_serializer_class(self):
        if self.action == "retrieve":
            return AccessRequestDetailSerializer
        if self.action == "create":
            return AccessRequestCreateSerializer
        return AccessRequestListSerializer

    def get_queryset(self):
        user = self.request.user
        base = (
            AccessRequest.objects.select_related("requester", "subject_user", "org_unit")
            .prefetch_related(
                "items__system",
                "items__system_role",
                "items__approver",
                "items__assigned_admin",
                "items__decisions",
                "items__fulfillments__admin",
                "versions__created_by",
                "documents__generated_by",
            )
            .all()
        )
        if user.is_superadmin() or user.has_role(Role.CODE_AUDITOR):
            return base
        q = Q(requester=user) | Q(subject_user=user)
        managed_org_ids = user.managed_org_unit_ids()
        if managed_org_ids:
            q |= Q(org_unit_id__in=managed_org_ids)
        sys_ids = user.owned_system_ids() | user.administered_system_ids()
        if sys_ids:
            q |= Q(items__system_id__in=sys_ids)
        return base.filter(q).distinct()

    def create(self, request, *args, **kwargs):
        serializer = AccessRequestCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        try:
            subject_user = User.objects.select_related("org_unit").get(pk=data["subject_user"])
        except User.DoesNotExist:
            raise ValidationError({"subject_user": "Nie znaleziono wskazanej osoby."})

        if not subject_user.org_unit_id:
            raise ValidationError(
                {"subject_user": "Wybrana osoba nie ma przypisanej komórki organizacyjnej."}
            )

        # Kontrola zakresu komórki dla Kierownika
        if not request.user.is_superadmin():
            managed_org_ids = request.user.managed_org_unit_ids()
            if subject_user.org_unit_id not in managed_org_ids:
                log_audit_event(
                    action="REQUEST_CREATE_DENIED",
                    actor=request.user,
                    object_type="AccessRequest",
                    result="DENIED",
                    metadata={
                        "reason": "subject_outside_managed_org_unit",
                        "subject_user": subject_user.username,
                    },
                    request=request,
                )
                raise PermissionDenied(
                    "Możesz składać wnioski wyłącznie dla osób z podległej komórki organizacyjnej."
                )

        # Walidacja pozycji i spójności rola-system
        validated_items = []
        for idx, item_data in enumerate(data["items"]):
            try:
                system = SystemCatalog.objects.get(pk=item_data["system"], is_active=True)
            except SystemCatalog.DoesNotExist:
                raise ValidationError({f"items[{idx}].system": "Nieprawidłowy lub nieaktywny system."})
            try:
                role = SystemRole.objects.get(
                    pk=item_data["system_role"], system=system, is_active=True
                )
            except SystemRole.DoesNotExist:
                raise ValidationError(
                    {f"items[{idx}].system_role": "Wybrana rola nie należy do wskazanego systemu."}
                )
            if system.requires_justification and not (data.get("justification") or "").strip():
                raise ValidationError(
                    {"justification": f"System {system.name} wymaga podania uzasadnienia."}
                )
            validated_items.append((system, role, item_data))

        submit_now = data.get("submit_immediately", True)
        initial_status = STATUS_PENDING_APPROVAL if submit_now else STATUS_DRAFT

        with transaction.atomic():
            req_num = _generate_request_number()
            access_request = AccessRequest.objects.create(
                request_number=req_num,
                request_type=data["request_type"],
                aggregate_status="PENDING_APPROVAL" if submit_now else "DRAFT",
                current_version=1,
                requester=request.user,
                subject_user=subject_user,
                org_unit=subject_user.org_unit,
                subject_position=subject_user.position,
                justification=data.get("justification", "").strip(),
                notes=data.get("notes", "").strip(),
                submitted_at=timezone.now() if submit_now else None,
            )

            owners_to_notify = set()
            for system, role, item_data in validated_items:
                RequestItem.objects.create(
                    request=access_request,
                    version_number=1,
                    system=system,
                    system_role=role,
                    operation_type=item_data.get("operation_type") or data["request_type"],
                    status=initial_status,
                    valid_from=item_data.get("valid_from"),
                    valid_until=item_data.get("valid_until"),
                    account_identifier=item_data.get("account_identifier", ""),
                    item_notes=item_data.get("item_notes", ""),
                )
                if submit_now and system.owner_id:
                    owners_to_notify.add(system.owner)

            RequestVersion.objects.create(
                request=access_request,
                version_number=1,
                snapshot=_build_snapshot(access_request),
                created_by=request.user,
                change_reason="Utworzenie wniosku",
            )

            for owner in owners_to_notify:
                owner_items = [
                    f"{system.name} / {role.name}"
                    + (f" (do {item_data['valid_until']})" if item_data.get("valid_until") else " (bezterminowo)")
                    for system, role, item_data in validated_items
                    if system.owner_id == owner.id
                ]
                notify_user(
                    recipient=owner,
                    event_type="NEW_REQUEST_FOR_APPROVAL",
                    title=f"Nowy wniosek do akceptacji: {req_num}",
                    headline=f"Wymagana akceptacja wniosku {req_num}",
                    message=f"Wnioskodawca {request.user.get_full_display_name()} złożył wniosek wymagający Twojej decyzji jako właściciela systemu.",
                    target_url=f"/requests/{access_request.id}",
                    severity="warning",
                    badge_label="Do akceptacji",
                    cta_label="Przejdź do akceptacji",
                    details=[
                        ("Numer wniosku", req_num),
                        ("Typ operacji", access_request.get_request_type_display()),
                        ("Wnioskodawca", request.user.get_full_display_name()),
                        ("Osoba objęta wnioskiem", subject_user.get_full_display_name()),
                        ("Komórka / stanowisko", f"{subject_user.org_unit.name}" + (f" ({subject_user.position})" if subject_user.position else "")),
                        ("Systemy / role (Twój zakres)", "; ".join(owner_items) or "—"),
                    ],
                    note_title="Uzasadnienie (po co)" if access_request.justification else "",
                    note_text=access_request.justification,
                )

            log_audit_event(
                action="REQUEST_CREATED",
                actor=request.user,
                object_type="AccessRequest",
                object_id=str(access_request.id),
                metadata={
                    "request_number": req_num,
                    "subject_user": subject_user.username,
                    "items_count": len(validated_items),
                    "submitted": submit_now,
                },
                request=request,
            )

        out = AccessRequestDetailSerializer(
            AccessRequest.objects.prefetch_related(
                "items__system",
                "items__system_role",
                "items__decisions",
                "items__fulfillments",
                "versions",
                "documents",
            ).get(pk=access_request.pk)
        )
        return Response(out.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="submit")
    def submit(self, request, pk=None):
        access_request = self.get_object()
        if not (request.user.is_superadmin() or access_request.requester_id == request.user.id):
            raise PermissionDenied("Tylko wnioskodawca lub Superadministrator może złożyć wniosek.")

        with transaction.atomic():
            access_request = AccessRequest.objects.select_for_update().get(pk=access_request.pk)
            items = list(access_request.items.select_for_update().select_related("system"))
            changed = 0
            for it in items:
                if it.status in (STATUS_DRAFT, STATUS_RETURNED) and can_transition(
                    it.status, STATUS_PENDING_APPROVAL
                ):
                    it.status = STATUS_PENDING_APPROVAL
                    it.row_version += 1
                    it.save(update_fields=["status", "row_version", "updated_at"])
                    changed += 1
                    if it.system.owner:
                        notify_user(
                            recipient=it.system.owner,
                            event_type="NEW_REQUEST_FOR_APPROVAL",
                            title=f"Wniosek oczekuje na akceptację: {access_request.request_number}",
                            headline=f"Wniosek {access_request.request_number} oczekuje na Twoją akceptację",
                            message=f"Pozycja w systemie {it.system.name} została przekazana do decyzji właściciela systemu.",
                            target_url=f"/requests/{access_request.id}",
                            severity="warning",
                            badge_label="Do akceptacji",
                            cta_label="Przejdź do akceptacji",
                            details=[
                                ("Numer wniosku", access_request.request_number),
                                ("Osoba objęta wnioskiem", access_request.subject_user.get_full_display_name()),
                                ("Komórka organizacyjna", access_request.org_unit.name),
                                ("System", it.system.name),
                                ("Rola / zakres", it.system_role.name),
                                ("Typ operacji", it.get_operation_type_display()),
                                ("Ważne do", str(it.valid_until) if it.valid_until else "Bezterminowo"),
                            ],
                            note_title="Uzasadnienie (po co)" if access_request.justification else "",
                            note_text=access_request.justification,
                        )
            if changed == 0:
                raise ValidationError({"detail": "Brak pozycji roboczych lub zwróconych do złożenia."})
            if not access_request.submitted_at:
                access_request.submitted_at = timezone.now()
                access_request.save(update_fields=["submitted_at"])
            _recalculate_and_maybe_generate_pdf(access_request, request.user, request)

            log_audit_event(
                action="REQUEST_SUBMITTED",
                actor=request.user,
                object_type="AccessRequest",
                object_id=str(access_request.id),
                metadata={"request_number": access_request.request_number, "items_submitted": changed},
                request=request,
            )

        return Response(AccessRequestDetailSerializer(access_request).data)

    @action(detail=True, methods=["post"], url_path="revise")
    def revise(self, request, pk=None):
        """
        Tworzy nową wersję wniosku po zwrocie do poprawy lub zmianie treści.
        Zmodyfikowane / nowe pozycje wracają do statusu Oczekuje na akceptację.
        """
        access_request = self.get_object()
        if not (request.user.is_superadmin() or access_request.requester_id == request.user.id):
            raise PermissionDenied("Tylko wnioskodawca lub Superadministrator może korygować wniosek.")
        if access_request.aggregate_status in ("COMPLETED", "PARTIALLY_COMPLETED", "CANCELLED"):
            raise ValidationError({"detail": "Nie można modyfikować zakończonego lub anulowanego wniosku."})

        serializer = ReviseRequestInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        with transaction.atomic():
            access_request = AccessRequest.objects.select_for_update().get(pk=access_request.pk)
            new_version = access_request.current_version + 1
            access_request.current_version = new_version
            if "justification" in data:
                access_request.justification = data["justification"].strip()
            if "notes" in data:
                access_request.notes = data["notes"].strip()
            access_request.save(update_fields=["current_version", "justification", "notes", "updated_at"])

            # Zwrócone lub robocze pozycje oznaczamy do nowej wersji i ponownej akceptacji
            for old_item in access_request.items.select_for_update().all():
                if old_item.status in (STATUS_RETURNED, STATUS_DRAFT):
                    old_item.status = STATUS_CANCELLED
                    old_item.item_notes = f"{old_item.item_notes} [Zastąpiona przez wersję v{new_version}]".strip()
                    old_item.save(update_fields=["status", "item_notes", "updated_at"])

            for item_data in data["items"]:
                system = SystemCatalog.objects.get(pk=item_data["system"], is_active=True)
                role = SystemRole.objects.get(pk=item_data["system_role"], system=system, is_active=True)
                RequestItem.objects.create(
                    request=access_request,
                    version_number=new_version,
                    system=system,
                    system_role=role,
                    operation_type=item_data.get("operation_type") or access_request.request_type,
                    status=STATUS_PENDING_APPROVAL,
                    valid_from=item_data.get("valid_from"),
                    valid_until=item_data.get("valid_until"),
                    account_identifier=item_data.get("account_identifier", ""),
                    item_notes=item_data.get("item_notes", ""),
                )

            RequestVersion.objects.create(
                request=access_request,
                version_number=new_version,
                snapshot=_build_snapshot(access_request),
                created_by=request.user,
                change_reason=data.get("change_reason") or "Korekta i utworzenie nowej wersji wniosku",
            )
            _recalculate_and_maybe_generate_pdf(access_request, request.user, request)

            log_audit_event(
                action="REQUEST_REVISED",
                actor=request.user,
                object_type="AccessRequest",
                object_id=str(access_request.id),
                metadata={
                    "request_number": access_request.request_number,
                    "new_version": new_version,
                    "change_reason": data.get("change_reason", ""),
                },
                request=request,
            )

        return Response(AccessRequestDetailSerializer(access_request).data)


class RequestItemViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = RequestItemSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["status", "system", "operation_type", "request"]

    def get_queryset(self):
        user = self.request.user
        base = RequestItem.objects.select_related(
            "request",
            "request__org_unit",
            "request__subject_user",
            "request__requester",
            "system",
            "system_role",
            "approver",
            "assigned_admin",
        ).prefetch_related("decisions", "fulfillments__admin")

        if user.is_superadmin() or user.has_role(Role.CODE_AUDITOR):
            return base
        q = Q(request__requester=user) | Q(request__subject_user=user)
        managed_org_ids = user.managed_org_unit_ids()
        if managed_org_ids:
            q |= Q(request__org_unit_id__in=managed_org_ids)
        sys_ids = user.owned_system_ids() | user.administered_system_ids()
        if sys_ids:
            q |= Q(system_id__in=sys_ids)
        return base.filter(q).distinct()

    @action(detail=False, methods=["get"], url_path="pending-approvals")
    def pending_approvals(self, request):
        user = request.user
        qs = self.get_queryset().filter(status=STATUS_PENDING_APPROVAL)
        if not user.is_superadmin():
            qs = qs.filter(system_id__in=user.owned_system_ids())
        qs = qs.exclude(request__requester=user).exclude(request__subject_user=user)
        return Response(self.get_serializer(qs, many=True).data)

    @action(detail=False, methods=["get"], url_path="pending-fulfillments")
    def pending_fulfillments(self, request):
        user = request.user
        qs = self.get_queryset().filter(
            status__in=[STATUS_PENDING_FULFILLMENT, STATUS_IN_PROGRESS, STATUS_FULFILLMENT_ISSUE]
        )
        if not user.is_superadmin():
            qs = qs.filter(system_id__in=user.administered_system_ids())
        qs = qs.exclude(request__requester=user).exclude(request__subject_user=user)
        return Response(self.get_serializer(qs, many=True).data)

    def _check_approver_permission(self, user, item: RequestItem):
        if item.request.requester_id == user.id or item.request.subject_user_id == user.id:
            raise PermissionDenied("Nie możesz podejmować decyzji w sprawie własnego wniosku.")
        if user.is_superadmin():
            return "SUPERADMIN"
        if item.system_id in user.owned_system_ids():
            return "SYSTEM_OWNER"
        raise PermissionDenied("Nie masz uprawnień właściciela dla tego systemu.")

    def _check_admin_permission(self, user, item: RequestItem):
        if item.request.requester_id == user.id or item.request.subject_user_id == user.id:
            raise PermissionDenied("Nie możesz realizować własnego wniosku.")
        if _sod_block_same_approver_and_admin() and item.approver_id == user.id:
            raise PermissionDenied(
                "Zasada rozdzielenia obowiązków (SoD): osoba zatwierdzająca pozycję nie może jej samodzielnie zrealizować."
            )
        if user.is_superadmin():
            return "SUPERADMIN"
        if item.system_id in user.administered_system_ids():
            return "SYSTEM_ADMIN"
        raise PermissionDenied("Nie masz uprawnień administratora dla tego systemu.")

    def _perform_decision(self, request, pk, decision_type: str, target_status: str, require_reason: bool):
        inp = DecisionInputSerializer(data=request.data)
        inp.is_valid(raise_exception=True)
        reason = (inp.validated_data.get("justification") or "").strip()
        if require_reason and not reason:
            raise ValidationError({"justification": "Ta decyzja wymaga podania uzasadnienia."})

        with transaction.atomic():
            item = (
                RequestItem.objects.select_for_update(of=("self",))
                .select_related("request", "system", "system_role", "request__requester")
                .get(pk=pk)
            )
            actor_role = self._check_approver_permission(request.user, item)
            status_before = item.status
            if not can_transition(status_before, target_status):
                log_audit_event(
                    action="INVALID_STATE_TRANSITION",
                    actor=request.user,
                    object_type="RequestItem",
                    object_id=str(item.id),
                    result="DENIED",
                    metadata={"before": status_before, "target": target_status},
                    request=request,
                )
                raise ValidationError(
                    {"detail": f"Niedozwolone przejście statusu z '{item.get_status_display()}'."}
                )

            item.status = target_status
            item.row_version += 1
            if decision_type == "APPROVE":
                item.approver = request.user
                item.approved_at = timezone.now()
            item.save()

            Decision.objects.create(
                request_item=item,
                version_number=item.version_number,
                actor=request.user,
                actor_name=request.user.get_full_display_name(),
                actor_role=actor_role,
                decision=decision_type,
                justification=reason,
                status_before=status_before,
                status_after=target_status,
            )

            # Po zatwierdzeniu pozycja automatycznie przechodzi do kolejki realizacji administratora
            # UWAGA: Ewidencja uprawnień NIE jest tutaj jeszcze aktualizowana!
            if decision_type == "APPROVE" and can_transition(STATUS_APPROVED, STATUS_PENDING_FULFILLMENT):
                item.status = STATUS_PENDING_FULFILLMENT
                item.row_version += 1
                item.save(update_fields=["status", "row_version", "updated_at"])
                for admin in item.system.administrators.all():
                    notify_user(
                        recipient=admin,
                        event_type="ITEM_READY_FOR_FULFILLMENT",
                        title=f"Pozycja do realizacji: {item.request.request_number}",
                        headline=f"Zadanie dla administratora: {item.request.request_number}",
                        message=f"Właściciel systemu {request.user.get_full_display_name()} zatwierdził pozycję. Wymagana jest realizacja w systemie docelowym.",
                        target_url=f"/requests/{item.request_id}",
                        severity="info",
                        badge_label="Do realizacji",
                        cta_label="Otwórz zadanie do realizacji",
                        details=[
                            ("Numer wniosku", item.request.request_number),
                            ("Osoba (komu)", item.request.subject_user.get_full_display_name()),
                            ("Komórka organizacyjna", item.request.org_unit.name),
                            ("System", item.system.name),
                            ("Rola / zakres (na co)", item.system_role.name),
                            ("Operacja", item.get_operation_type_display()),
                            ("Ważne do", str(item.valid_until) if item.valid_until else "Bezterminowo"),
                            ("Zatwierdził", request.user.get_full_display_name()),
                        ],
                        note_title="Uwagi właściciela" if reason else "",
                        note_text=reason,
                    )
            elif decision_type in ("RETURN", "REJECT"):
                is_reject = decision_type == "REJECT"
                notify_user(
                    recipient=item.request.requester,
                    event_type=f"ITEM_{decision_type}ED",
                    title=f"Decyzja w sprawie wniosku {item.request.request_number}",
                    headline=(
                        f"Pozycja została odrzucona: {item.request.request_number}"
                        if is_reject
                        else f"Wniosek zwrócony do poprawy: {item.request.request_number}"
                    ),
                    message=f"Właściciel systemu ({request.user.get_full_display_name()}) podjął decyzję dla pozycji w systemie {item.system.name}.",
                    target_url=f"/requests/{item.request_id}",
                    severity="danger" if is_reject else "warning",
                    badge_label="Odrzucono" if is_reject else "Do poprawy",
                    cta_label="Otwórz wniosek",
                    details=[
                        ("Numer wniosku", item.request.request_number),
                        ("Osoba objęta wnioskiem", item.request.subject_user.get_full_display_name()),
                        ("System / rola", f"{item.system.name} / {item.system_role.name}"),
                        ("Decyzja", "Odrzucono" if is_reject else "Zwrócono do poprawy"),
                        ("Osoba decyzyjna", request.user.get_full_display_name()),
                    ],
                    note_title="Uzasadnienie decyzji",
                    note_text=reason,
                )

            _recalculate_and_maybe_generate_pdf(item.request, request.user, request)

            log_audit_event(
                action=f"REQUEST_ITEM_{decision_type}",
                actor=request.user,
                object_type="RequestItem",
                object_id=str(item.id),
                metadata={
                    "request_number": item.request.request_number,
                    "system": item.system.code,
                    "status_before": status_before,
                    "status_after": item.status,
                    "justification": reason,
                },
                request=request,
            )

        return Response(self.get_serializer(item).data)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        return self._perform_decision(request, pk, "APPROVE", STATUS_APPROVED, require_reason=False)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        return self._perform_decision(request, pk, "REJECT", STATUS_REJECTED, require_reason=True)

    @action(detail=True, methods=["post"], url_path="return-for-revision")
    def return_for_revision(self, request, pk=None):
        return self._perform_decision(request, pk, "RETURN", STATUS_RETURNED, require_reason=True)

    @action(detail=True, methods=["post"])
    def start(self, request, pk=None):
        inp = FulfillmentInputSerializer(data=request.data)
        inp.is_valid(raise_exception=True)
        with transaction.atomic():
            item = RequestItem.objects.select_for_update(of=("self",)).select_related("request", "system", "system_role").get(pk=pk)
            self._check_admin_permission(request.user, item)
            status_before = item.status
            if not can_transition(status_before, STATUS_IN_PROGRESS):
                raise ValidationError(
                    {"detail": f"Nie można przyjąć pozycji do realizacji ze statusu '{item.get_status_display()}'."}
                )
            item.status = STATUS_IN_PROGRESS
            item.assigned_admin = request.user
            item.row_version += 1
            if inp.validated_data.get("technical_notes"):
                item.technical_notes = inp.validated_data["technical_notes"]
            item.save()

            Fulfillment.objects.create(
                request_item=item,
                admin=request.user,
                action="START",
                account_identifier=inp.validated_data.get("account_identifier", item.account_identifier),
                technical_notes=inp.validated_data.get("technical_notes", ""),
                status_before=status_before,
                status_after=STATUS_IN_PROGRESS,
            )
            _recalculate_and_maybe_generate_pdf(item.request, request.user, request)
            log_audit_event(
                action="REQUEST_ITEM_FULFILLMENT_STARTED",
                actor=request.user,
                object_type="RequestItem",
                object_id=str(item.id),
                metadata={"request_number": item.request.request_number, "system": item.system.code},
                request=request,
            )
        return Response(self.get_serializer(item).data)

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        inp = FulfillmentInputSerializer(data=request.data)
        inp.is_valid(raise_exception=True)
        with transaction.atomic():
            item = (
                RequestItem.objects.select_for_update(of=("self",))
                .select_related("request", "request__subject_user", "system", "system_role", "approver")
                .get(pk=pk)
            )
            self._check_admin_permission(request.user, item)
            status_before = item.status
            if status_before == STATUS_FULFILLED:
                raise ValidationError({"detail": "Ta pozycja została już zrealizowana."})
            if not can_transition(status_before, STATUS_FULFILLED):
                raise ValidationError(
                    {"detail": f"Nie można potwierdzić realizacji ze statusu '{item.get_status_display()}'."}
                )

            acct_id = inp.validated_data.get("account_identifier") or item.account_identifier
            tech_notes = inp.validated_data.get("technical_notes", "")

            item.status = STATUS_FULFILLED
            item.assigned_admin = request.user
            item.fulfilled_at = timezone.now()
            item.account_identifier = acct_id
            if tech_notes:
                item.technical_notes = tech_notes
            item.row_version += 1
            item.save()

            Fulfillment.objects.create(
                request_item=item,
                admin=request.user,
                action="COMPLETE",
                account_identifier=acct_id,
                technical_notes=tech_notes,
                status_before=status_before,
                status_after=STATUS_FULFILLED,
            )

            # Aktualizacja centralnej ewidencji uprawnień dopiero po potwierdzeniu realizacji!
            apply_fulfilled_request_item(item, request.user, acct_id)
            _recalculate_and_maybe_generate_pdf(item.request, request.user, request)

            log_audit_event(
                action="REQUEST_ITEM_FULFILLED",
                actor=request.user,
                object_type="RequestItem",
                object_id=str(item.id),
                metadata={
                    "request_number": item.request.request_number,
                    "system": item.system.code,
                    "role": item.system_role.code,
                    "account_identifier": acct_id,
                },
                request=request,
            )
        return Response(self.get_serializer(item).data)

    @action(detail=True, methods=["post"])
    def issue(self, request, pk=None):
        inp = FulfillmentInputSerializer(data=request.data)
        inp.is_valid(raise_exception=True)
        tech_notes = (inp.validated_data.get("technical_notes") or "").strip()
        if not tech_notes:
            raise ValidationError({"technical_notes": "Zgłoszenie problemu wymaga opisu."})

        with transaction.atomic():
            item = RequestItem.objects.select_for_update(of=("self",)).select_related("request", "system", "system_role").get(pk=pk)
            self._check_admin_permission(request.user, item)
            status_before = item.status
            if not can_transition(status_before, STATUS_FULFILLMENT_ISSUE):
                raise ValidationError(
                    {"detail": f"Nie można zgłosić problemu ze statusu '{item.get_status_display()}'."}
                )
            item.status = STATUS_FULFILLMENT_ISSUE
            item.assigned_admin = request.user
            item.technical_notes = tech_notes
            item.row_version += 1
            item.save()

            Fulfillment.objects.create(
                request_item=item,
                admin=request.user,
                action="ISSUE",
                account_identifier=inp.validated_data.get("account_identifier", item.account_identifier),
                technical_notes=tech_notes,
                status_before=status_before,
                status_after=STATUS_FULFILLMENT_ISSUE,
            )
            _recalculate_and_maybe_generate_pdf(item.request, request.user, request)
            log_audit_event(
                action="REQUEST_ITEM_FULFILLMENT_ISSUE",
                actor=request.user,
                object_type="RequestItem",
                object_id=str(item.id),
                metadata={"request_number": item.request.request_number, "issue": tech_notes},
                request=request,
            )
        return Response(self.get_serializer(item).data)
