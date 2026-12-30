import csv
import io
from datetime import date, datetime
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import Role, RoleAssignment, User
from apps.audit.services import log_audit_event
from apps.entitlements.models import Entitlement, EntitlementHistory
from apps.organization.models import OrganizationalUnit
from apps.systems.models import SystemCatalog, SystemRole
from .models import ImportJob

# Domyślne mapowania kolumn (w tym polskie nagłówki z arkuszy Ewidencja_uprawnien_KP_PSP.xlsx)
DEFAULT_FIELD_ALIASES = {
    "users": {
        "username": ["username", "login", "samaccountname", "użytkownik", "konto"],
        "first_name": ["first_name", "imie", "imię", "givenname"],
        "last_name": ["last_name", "nazwisko", "sn"],
        "email": ["email", "mail", "e-mail", "adres e-mail"],
        "position": ["position", "stanowisko", "title", "funkcja"],
        "org_unit_short": ["org_unit_short", "komorka", "komórka", "skrot_komorki", "wydział", "wydzial", "jrg"],
    },
    "systems": {
        "code": ["code", "kod", "identyfikator", "id_systemu"],
        "name": ["name", "nazwa", "system", "nazwa systemu"],
        "category": ["category", "kategoria"],
        "criticality": ["criticality", "krytyczność", "krytycznosc"],
        "description": ["description", "opis"],
    },
    "system_roles": {
        "system_code": ["system_code", "system", "kod_systemu"],
        "code": ["code", "kod", "kod_roli"],
        "name": ["name", "nazwa", "rola", "nazwa roli"],
        "is_privileged": ["is_privileged", "uprzywilejowana", "admin"],
    },
    "entitlements": {
        "username": ["username", "login", "osoba", "użytkownik", "uzytkownik", "konto_ad"],
        "system_code": ["system_code", "system", "kod_systemu", "nazwa systemu"],
        "role_code": ["role_code", "rola", "zakres", "uprawnienie", "rola_systemowa"],
        "account_identifier": ["account_identifier", "konto", "konto_systemowe", "login_systemowy"],
        "granted_at": ["granted_at", "data_nadania", "data nadania", "od"],
        "valid_until": ["valid_until", "data_waznosci", "data ważności", "wazne_do", "do"],
        "grant_basis": ["grant_basis", "podstawa", "podstawa_nadania", "podstawa nadania", "wniosek"],
    },
}


def _parse_date(val) -> date | None:
    if val is None or val == "":
        return None
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    s = str(val).strip()
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def _parse_bool(val) -> bool:
    return str(val).strip().lower() in ("1", "true", "tak", "yes", "t", "x")


def parse_uploaded_table(file_obj) -> tuple[list[str], list[dict]]:
    filename = (getattr(file_obj, "name", "") or "").lower()
    raw = file_obj.read()

    if filename.endswith(".xlsx"):
        import openpyxl

        wb = openpyxl.load_workbook(io.BytesIO(raw), data_only=True)
        ws = wb.active
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            return [], []
        headers = [str(h).strip() if h is not None else f"col_{i}" for i, h in enumerate(rows[0])]
        data_rows = []
        for r in rows[1:]:
            if all(c is None or str(c).strip() == "" for c in r):
                continue
            data_rows.append(
                {headers[i]: (r[i] if i < len(r) else "") for i in range(len(headers))}
            )
        return headers, data_rows

    # CSV z automatyczną detekcją kodowania i separatora
    text = None
    for enc in ("utf-8-sig", "utf-8", "cp1250", "latin-1"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise ValueError("Nie udało się odczytać kodowania pliku CSV.")

    sample = text[:2048]
    delimiter = ";" if sample.count(";") >= sample.count(",") else ","
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    headers = [h.strip() for h in (reader.fieldnames or []) if h]
    data_rows = []
    for row in reader:
        cleaned = {k.strip(): (v.strip() if isinstance(v, str) else v) for k, v in row.items() if k}
        if any(str(v).strip() for v in cleaned.values()):
            data_rows.append(cleaned)
    return headers, data_rows


def _resolve_field(row: dict, field: str, import_type: str, custom_mapping: dict | None):
    if custom_mapping and custom_mapping.get(field):
        col = custom_mapping[field]
        return row.get(col, "")
    aliases = DEFAULT_FIELD_ALIASES.get(import_type, {}).get(field, [])
    row_lower = {k.lower().strip(): v for k, v in row.items()}
    for a in aliases:
        if a.lower() in row_lower:
            return row_lower[a.lower()]
    return ""


def process_import(
    *,
    import_type: str,
    file_obj,
    dry_run: bool = True,
    column_mapping: dict | None = None,
    actor=None,
    request=None,
) -> dict:
    headers, rows = parse_uploaded_table(file_obj)
    filename = getattr(file_obj, "name", "import")
    errors = []
    created = 0
    updated = 0
    valid_rows = 0
    today = timezone.localdate()

    def run_rows():
        nonlocal created, updated, valid_rows

        for idx, row in enumerate(rows, start=2):  # wiersz 1 to nagłówek
            try:
                if import_type == "users":
                    username = str(_resolve_field(row, "username", import_type, column_mapping)).strip()
                    if not username:
                        raise ValueError("Brak wartości 'username' / login.")
                    first = str(_resolve_field(row, "first_name", import_type, column_mapping)).strip()
                    last = str(_resolve_field(row, "last_name", import_type, column_mapping)).strip()
                    email = str(_resolve_field(row, "email", import_type, column_mapping)).strip()
                    position = str(_resolve_field(row, "position", import_type, column_mapping)).strip()
                    org_short = str(_resolve_field(row, "org_unit_short", import_type, column_mapping)).strip()
                    org = OrganizationalUnit.objects.filter(short_name__iexact=org_short).first() if org_short else None
                    valid_rows += 1
                    if not dry_run:
                        u, is_new = User.objects.get_or_create(
                            username=username,
                            defaults={
                                "first_name": first,
                                "last_name": last,
                                "display_name": f"{first} {last}".strip() or username,
                                "email": email,
                                "position": position,
                                "org_unit": org,
                                "is_active": True,
                            },
                        )
                        if is_new:
                            u.set_unusable_password()
                            u.save()
                            role_u = Role.objects.filter(code=Role.CODE_USER).first()
                            if role_u:
                                RoleAssignment.objects.get_or_create(user=u, role=role_u)
                            created += 1
                        else:
                            if first:
                                u.first_name = first
                            if last:
                                u.last_name = last
                            if email:
                                u.email = email
                            if position:
                                u.position = position
                            if org:
                                u.org_unit = org
                            u.save()
                            updated += 1

                elif import_type == "systems":
                    code = str(_resolve_field(row, "code", import_type, column_mapping)).strip().upper()
                    name = str(_resolve_field(row, "name", import_type, column_mapping)).strip()
                    if not code or not name:
                        raise ValueError("Wymagane kolumny: code i name.")
                    cat = str(_resolve_field(row, "category", import_type, column_mapping)).strip() or "System służbowy"
                    crit = str(_resolve_field(row, "criticality", import_type, column_mapping)).strip().upper() or "MEDIUM"
                    if crit not in ("LOW", "MEDIUM", "HIGH", "CRITICAL"):
                        crit = "MEDIUM"
                    desc = str(_resolve_field(row, "description", import_type, column_mapping)).strip()
                    valid_rows += 1
                    if not dry_run:
                        _, is_new = SystemCatalog.objects.update_or_create(
                            code=code,
                            defaults={"name": name, "category": cat, "criticality": crit, "description": desc},
                        )
                        if is_new:
                            created += 1
                        else:
                            updated += 1

                elif import_type == "system_roles":
                    sys_code = str(_resolve_field(row, "system_code", import_type, column_mapping)).strip()
                    code = str(_resolve_field(row, "code", import_type, column_mapping)).strip().upper()
                    name = str(_resolve_field(row, "name", import_type, column_mapping)).strip()
                    if not sys_code or not code or not name:
                        raise ValueError("Wymagane: system_code, code, name.")
                    system = SystemCatalog.objects.filter(code__iexact=sys_code).first() or SystemCatalog.objects.filter(name__iexact=sys_code).first()
                    if not system:
                        raise ValueError(f"Nie znaleziono systemu '{sys_code}'.")
                    is_priv = _parse_bool(_resolve_field(row, "is_privileged", import_type, column_mapping))
                    valid_rows += 1
                    if not dry_run:
                        _, is_new = SystemRole.objects.update_or_create(
                            system=system,
                            code=code,
                            defaults={"name": name, "is_privileged": is_priv},
                        )
                        if is_new:
                            created += 1
                        else:
                            updated += 1

                elif import_type == "entitlements":
                    username = str(_resolve_field(row, "username", import_type, column_mapping)).strip()
                    sys_ref = str(_resolve_field(row, "system_code", import_type, column_mapping)).strip()
                    role_ref = str(_resolve_field(row, "role_code", import_type, column_mapping)).strip()
                    if not username or not sys_ref or not role_ref:
                        raise ValueError("Wymagane: username/login, system, rola.")
                    user = User.objects.filter(username__iexact=username).first()
                    if not user:
                        raise ValueError(f"Nie znaleziono użytkownika '{username}'.")
                    system = (
                        SystemCatalog.objects.filter(code__iexact=sys_ref).first()
                        or SystemCatalog.objects.filter(name__iexact=sys_ref).first()
                    )
                    if not system:
                        raise ValueError(f"Nie znaleziono systemu '{sys_ref}'.")
                    role = (
                        SystemRole.objects.filter(system=system, code__iexact=role_ref).first()
                        or SystemRole.objects.filter(system=system, name__iexact=role_ref).first()
                    )
                    if not role:
                        raise ValueError(f"Nie znaleziono roli '{role_ref}' w systemie '{system.name}'.")

                    acct = str(_resolve_field(row, "account_identifier", import_type, column_mapping)).strip() or user.username
                    granted_at = _parse_date(_resolve_field(row, "granted_at", import_type, column_mapping)) or today
                    valid_until = _parse_date(_resolve_field(row, "valid_until", import_type, column_mapping))
                    basis = str(_resolve_field(row, "grant_basis", import_type, column_mapping)).strip()
                    missing_basis = not bool(basis)
                    valid_rows += 1

                    if not dry_run:
                        # Wykrywanie duplikatów aktywnych wpisów
                        dup = Entitlement.objects.filter(
                            user=user, system=system, system_role=role
                        ).exclude(status=Entitlement.STATUS_REVOKED).first()
                        if dup:
                            updated += 1
                            continue
                        status_val = Entitlement.STATUS_TO_VERIFY if missing_basis else Entitlement.STATUS_ACTIVE
                        ent = Entitlement.objects.create(
                            user=user,
                            system=system,
                            system_role=role,
                            account_identifier=acct,
                            status=status_val,
                            granted_at=granted_at,
                            valid_until=valid_until,
                            grant_basis=basis or "Import historyczny bez udokumentowanej podstawy nadania (do weryfikacji).",
                            needs_verification=missing_basis,
                        )
                        EntitlementHistory.objects.create(
                            entitlement=ent,
                            actor=actor,
                            event_type="IMPORTED",
                            new_state={"status": status_val, "filename": filename, "missing_basis": missing_basis},
                            reason=f"Import z pliku {filename} (nie utworzono fikcyjnego zatwierdzenia).",
                        )
                        created += 1
                else:
                    raise ValueError(f"Nieobsługiwany typ importu: {import_type}")
            except Exception as exc:
                errors.append({"row": idx, "error": str(exc)})

    if dry_run:
        run_rows()
    else:
        with transaction.atomic():
            run_rows()

    job = ImportJob.objects.create(
        import_type=import_type,
        filename=filename,
        dry_run=dry_run,
        total_rows=len(rows),
        valid_rows=valid_rows,
        created_count=created,
        updated_count=updated,
        error_count=len(errors),
        errors=errors[:200],
        imported_by=actor,
    )

    log_audit_event(
        action="DATA_IMPORT_DRY_RUN" if dry_run else "DATA_IMPORT_COMMITTED",
        actor=actor,
        object_type="ImportJob",
        object_id=str(job.id),
        metadata={
            "import_type": import_type,
            "filename": filename,
            "total_rows": len(rows),
            "valid_rows": valid_rows,
            "created": created,
            "updated": updated,
            "errors": len(errors),
        },
        request=request,
    )

    return {
        "job_id": str(job.id),
        "import_type": import_type,
        "filename": filename,
        "dry_run": dry_run,
        "headers": headers,
        "preview": [{k: str(v) if v is not None else "" for k, v in r.items()} for r in rows[:10]],
        "total_rows": len(rows),
        "valid_rows": valid_rows,
        "created_count": created,
        "updated_count": updated,
        "error_count": len(errors),
        "errors": errors[:100],
    }
