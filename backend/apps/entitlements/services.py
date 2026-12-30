from datetime import date, timedelta
from django.utils import timezone
from .models import Entitlement, EntitlementHistory


def refresh_entitlement_expiry_statuses(warning_days: int = 30) -> int:
    """
    Aktualizuje statusy czasowe na podstawie daty ważności.
    UWAGA: Upływ terminu nigdy nie oznacza automatycznego odebrania (REVOKED)!
    """
    today = timezone.localdate()
    warn_limit = today + timedelta(days=warning_days)
    updated = 0

    for ent in Entitlement.objects.filter(
        status__in=[
            Entitlement.STATUS_ACTIVE,
            Entitlement.STATUS_EXPIRING,
        ],
        valid_until__isnull=False,
    ):
        new_status = ent.status
        if ent.valid_until < today:
            new_status = Entitlement.STATUS_EXPIRED_NOT_REVOKED
        elif ent.valid_until <= warn_limit:
            new_status = Entitlement.STATUS_EXPIRING
        else:
            new_status = Entitlement.STATUS_ACTIVE

        if new_status != ent.status:
            prev = {"status": ent.status}
            ent.status = new_status
            ent.save(update_fields=["status", "updated_at"])
            EntitlementHistory.objects.create(
                entitlement=ent,
                actor=None,
                event_type="EXPIRY_STATUS_CHANGE",
                previous_state=prev,
                new_state={"status": new_status, "valid_until": str(ent.valid_until)},
                reason="Automatyczna zmiana statusu terminu ważności (bez odebrania dostępu w systemie).",
            )
            updated += 1
    return updated


def apply_fulfilled_request_item(item, admin_user, account_identifier: str = ""):
    """
    Aktualizuje centralną ewidencję uprawnień wyłącznie po potwierdzeniu realizacji
    przez administratora systemu.
    """
    today = timezone.localdate()
    req = item.request
    system = item.system
    next_review = today + timedelta(days=system.review_frequency_days or 180)
    acct_id = account_identifier or item.account_identifier or req.subject_user.username

    op = item.operation_type

    if op == "GRANT":
        status = Entitlement.STATUS_ACTIVE
        if item.valid_until and item.valid_until < today:
            status = Entitlement.STATUS_EXPIRED_NOT_REVOKED
        elif item.valid_until and item.valid_until <= today + timedelta(days=30):
            status = Entitlement.STATUS_EXPIRING

        ent = Entitlement.objects.create(
            user=req.subject_user,
            system=system,
            system_role=item.system_role,
            account_identifier=acct_id,
            status=status,
            granted_at=today,
            valid_until=item.valid_until,
            grant_basis=f"Wniosek {req.request_number} (v{req.current_version}): {req.justification}",
            source_request_item=item,
            approved_by=item.approver,
            fulfilled_by=admin_user,
            last_reviewed_at=today,
            next_review_at=next_review,
            needs_verification=False,
        )
        EntitlementHistory.objects.create(
            entitlement=ent,
            actor=admin_user,
            event_type="GRANTED",
            previous_state={},
            new_state={
                "status": ent.status,
                "system_role": item.system_role.name,
                "valid_until": str(ent.valid_until) if ent.valid_until else None,
                "account_identifier": acct_id,
            },
            reason=f"Realizacja wniosku {req.request_number}",
            request_item=item,
        )
        return ent

    if op in ("REVOKE", "BULK_REVOKE"):
        qs = Entitlement.objects.filter(
            user=req.subject_user,
            system=system,
            system_role=item.system_role,
        ).exclude(status=Entitlement.STATUS_REVOKED)
        if not qs.exists():
            # Jeśli nie było wcześniejszego wpisu (np. dane historyczne), zachowujemy ślad jako odebrany
            ent = Entitlement.objects.create(
                user=req.subject_user,
                system=system,
                system_role=item.system_role,
                account_identifier=acct_id,
                status=Entitlement.STATUS_REVOKED,
                granted_at=today,
                revoked_at=today,
                grant_basis="Brak wcześniejszego wpisu w ewidencji (odebranie udokumentowane wnioskiem).",
                revoke_basis=f"Wniosek {req.request_number} (v{req.current_version})",
                source_request_item=item,
                approved_by=item.approver,
                fulfilled_by=admin_user,
                needs_verification=False,
            )
            EntitlementHistory.objects.create(
                entitlement=ent,
                actor=admin_user,
                event_type="REVOKED",
                previous_state={},
                new_state={"status": Entitlement.STATUS_REVOKED, "revoked_at": str(today)},
                reason=f"Odebranie na podstawie wniosku {req.request_number}",
                request_item=item,
            )
            return ent

        last_ent = None
        for ent in qs:
            prev = {
                "status": ent.status,
                "valid_until": str(ent.valid_until) if ent.valid_until else None,
            }
            ent.status = Entitlement.STATUS_REVOKED
            ent.revoked_at = today
            ent.revoke_basis = f"Wniosek {req.request_number} (v{req.current_version}): {req.justification}"
            ent.fulfilled_by = admin_user
            ent.save(
                update_fields=[
                    "status",
                    "revoked_at",
                    "revoke_basis",
                    "fulfilled_by",
                    "updated_at",
                ]
            )
            EntitlementHistory.objects.create(
                entitlement=ent,
                actor=admin_user,
                event_type="REVOKED",
                previous_state=prev,
                new_state={"status": ent.status, "revoked_at": str(today)},
                reason=f"Odebranie na podstawie wniosku {req.request_number}",
                request_item=item,
            )
            last_ent = ent
        return last_ent

    if op in ("MODIFY", "EXTEND"):
        ent = (
            Entitlement.objects.filter(user=req.subject_user, system=system)
            .exclude(status=Entitlement.STATUS_REVOKED)
            .order_by("-granted_at")
            .first()
        )
        if ent:
            prev = {
                "system_role": ent.system_role.name,
                "status": ent.status,
                "valid_until": str(ent.valid_until) if ent.valid_until else None,
                "account_identifier": ent.account_identifier,
            }
            if op == "MODIFY":
                ent.system_role = item.system_role
            if item.valid_until is not None:
                ent.valid_until = item.valid_until
            ent.account_identifier = acct_id
            ent.status = (
                Entitlement.STATUS_EXPIRING
                if ent.valid_until and ent.valid_until <= today + timedelta(days=30)
                else Entitlement.STATUS_ACTIVE
            )
            ent.grant_basis = f"Zmiana wnioskiem {req.request_number} (v{req.current_version}): {req.justification}"
            ent.source_request_item = item
            ent.approved_by = item.approver
            ent.fulfilled_by = admin_user
            ent.last_reviewed_at = today
            ent.next_review_at = next_review
            ent.save()
            EntitlementHistory.objects.create(
                entitlement=ent,
                actor=admin_user,
                event_type="MODIFIED" if op == "MODIFY" else "EXTENDED",
                previous_state=prev,
                new_state={
                    "system_role": ent.system_role.name,
                    "status": ent.status,
                    "valid_until": str(ent.valid_until) if ent.valid_until else None,
                    "account_identifier": ent.account_identifier,
                },
                reason=f"Realizacja wniosku {req.request_number}",
                request_item=item,
            )
            return ent

        # Jeśli brak aktywnego wpisu przy modyfikacji/przedłużeniu, utwórz nowy
        return apply_fulfilled_request_item(
            type("TmpItem", (), {**item.__dict__, "operation_type": "GRANT", "request": req, "system": system, "system_role": item.system_role, "approver": item.approver})(),
            admin_user,
            acct_id,
        )

    return None
