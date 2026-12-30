import ssl
import uuid
from datetime import timedelta
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import ADIdentity, Role, RoleAssignment, User
from apps.audit.services import log_audit_event
from apps.entitlements.models import Entitlement
from apps.organization.models import OrganizationalUnit
from .models import ADGroupMapping, SyncHistory
from .smtp_service import notify_user

AD_USER_ATTRIBUTES = [
    "objectGUID",
    "sAMAccountName",
    "userPrincipalName",
    "displayName",
    "givenName",
    "sn",
    "mail",
    "department",
    "title",
    "manager",
    "distinguishedName",
    "userAccountControl",
    "memberOf",
    "whenChanged",
]


def _is_uac_enabled(uac_value) -> bool:
    """Flaga ADS_UF_ACCOUNTDISABLE (0x0002) oznacza konto wyłączone."""
    try:
        uac_int = int(uac_value)
        return (uac_int & 0x0002) == 0
    except (TypeError, ValueError):
        return True


def _normalize_guid(raw_guid) -> str:
    if isinstance(raw_guid, bytes):
        try:
            return str(uuid.UUID(bytes_le=raw_guid))
        except ValueError:
            return raw_guid.hex()
    return str(raw_guid).strip("{}").lower()


def _build_ldap_server():
    import ldap3

    if not settings.AD_SERVER_URI:
        raise ValueError("Brak konfiguracji AD_SERVER_URI w zmiennych środowiskowych.")
    if not settings.AD_SERVER_URI.lower().startswith("ldaps://"):
        raise ValueError("Ze względów bezpieczeństwa wymagany jest protokół LDAPS (ldaps://).")

    tls_kwargs = {"validate": ssl.CERT_REQUIRED if settings.AD_VERIFY_TLS else ssl.CERT_NONE}
    if settings.AD_CA_CERT_PATH:
        tls_kwargs["ca_certs_file"] = settings.AD_CA_CERT_PATH
    tls = ldap3.Tls(**tls_kwargs)
    return ldap3.Server(settings.AD_SERVER_URI, use_ssl=True, tls=tls, connect_timeout=10)


def _create_ldap_connection():
    """
    Tworzy połączenie LDAPS z weryfikacją certyfikatu serwera.
    Poświadczenia konta technicznego pobierane są wyłącznie ze zmiennych środowiskowych.
    """
    import ldap3

    server = _build_ldap_server()
    conn = ldap3.Connection(
        server,
        user=settings.AD_BIND_DN or None,
        password=settings.AD_BIND_PASSWORD or None,
        auto_bind=True,
        receive_timeout=15,
    )
    return conn


def authenticate_ad_user(username: str, password: str) -> User | None:
    """
    Uwierzytelnia użytkownika domenowego przez LDAPS bind.
    - Escapuje filtr LDAP (ochrona przed LDAP injection).
    - Sprawdza AD_EXCLUDED_OUS i status aktywności konta.
    - Nigdy nie zapisuje hasła domenowego w bazie ani w logach.
    """
    if not settings.AD_ENABLED or not username or not password:
        return None

    import ldap3
    from ldap3.utils.conv import escape_filter_chars

    raw = username.strip()
    if "\\" in raw:
        sam = raw.split("\\", 1)[1].strip()
    else:
        sam = raw

    escaped = escape_filter_chars(sam)
    search_filter = (
        f"(&(objectCategory=person)(objectClass=user)"
        f"(|(sAMAccountName={escaped})(userPrincipalName={escaped})))"
    )
    search_bases = settings.AD_ALLOWED_OUS or [settings.AD_BASE_DN]
    excluded_patterns = [p.lower() for p in getattr(settings, "AD_EXCLUDED_OUS", []) if p.strip()]

    try:
        conn = _create_ldap_connection()
        found_entry = None
        for base_dn in search_bases:
            conn.search(
                search_base=base_dn,
                search_filter=search_filter,
                attributes=AD_USER_ATTRIBUTES,
                size_limit=1,
            )
            if conn.entries:
                e = conn.entries[0]
                found_entry = {attr: e[attr].value for attr in AD_USER_ATTRIBUTES if attr in e}
                break
        conn.unbind()

        if not found_entry:
            return None

        user_dn = str(found_entry.get("distinguishedName") or "").strip()
        if not user_dn:
            return None
        if excluded_patterns and any(pat in user_dn.lower() for pat in excluded_patterns):
            return None
        if not _is_uac_enabled(found_entry.get("userAccountControl", 512)):
            return None

        # Właściwe uwierzytelnienie hasłem domenowym przez LDAPS bind
        server = _build_ldap_server()
        user_conn = ldap3.Connection(
            server,
            user=user_dn,
            password=password,
            auto_bind=True,
            receive_timeout=10,
        )
        user_conn.unbind()

        # Aktualizacja lokalnego profilu i mapowań OU/grup (bez zapisu hasła!)
        _process_ad_entry(found_entry, settings.AD_SOURCE_DOMAIN)
        norm_sam = (found_entry.get("sAMAccountName") or sam).strip()
        return User.objects.filter(username__iexact=norm_sam, is_active=True).first()
    except Exception:
        return None


def get_ad_config_status() -> dict:
    return {
        "enabled": bool(settings.AD_ENABLED),
        "demo_simulation_available": bool(settings.DEMO_MODE and settings.ENVIRONMENT == "development"),
        "server_uri": settings.AD_SERVER_URI or "(nie skonfigurowano)",
        "base_dn": settings.AD_BASE_DN or "(nie skonfigurowano)",
        "source_domain": settings.AD_SOURCE_DOMAIN,
        "allowed_ous": settings.AD_ALLOWED_OUS,
        "excluded_ous": settings.AD_EXCLUDED_OUS,
        "verify_tls": bool(settings.AD_VERIFY_TLS),
        "has_ca_cert": bool(settings.AD_CA_CERT_PATH),
        "has_bind_credentials": bool(settings.AD_BIND_DN and settings.AD_BIND_PASSWORD),
        "sync_interval_minutes": settings.AD_SYNC_INTERVAL_MINUTES,
    }


def test_ad_connection(actor=None, request=None) -> dict:
    if not settings.AD_ENABLED:
        if settings.DEMO_MODE and settings.ENVIRONMENT == "development":
            return {
                "ok": True,
                "mode": "AD_DEMO_SIM",
                "message": "Tryb demonstracyjny (dev): symulacja połączenia LDAPS zakończona pomyślnie. Produkcyjne AD nie jest włączone (AD_ENABLED=false).",
            }
        return {
            "ok": False,
            "mode": "AD_LDAPS",
            "message": "Integracja z Active Directory jest wyłączona (AD_ENABLED=false).",
        }

    try:
        conn = _create_ldap_connection()
        who = conn.extend.standard.who_am_i()
        conn.unbind()
        log_audit_event(
            action="AD_CONNECTION_TEST",
            actor=actor,
            object_type="ActiveDirectory",
            result="SUCCESS",
            metadata={"server_uri": settings.AD_SERVER_URI, "who_am_i": str(who)},
            request=request,
        )
        return {
            "ok": True,
            "mode": "AD_LDAPS",
            "message": f"Połączenie LDAPS zweryfikowane pomyślnie ({settings.AD_SERVER_URI}).",
        }
    except Exception as exc:
        log_audit_event(
            action="AD_CONNECTION_TEST",
            actor=actor,
            object_type="ActiveDirectory",
            result="FAILURE",
            metadata={"server_uri": settings.AD_SERVER_URI, "error": str(exc)},
            request=request,
        )
        return {"ok": False, "mode": "AD_LDAPS", "message": f"Błąd połączenia LDAPS: {exc}"}


def _alert_admins_about_disabled_user(user: User, reason: str):
    superadmins = User.objects.filter(
        role_assignments__role__code=Role.CODE_SUPERADMIN,
        role_assignments__is_active=True,
        is_active=True,
    ).distinct()
    active_ents = Entitlement.objects.filter(user=user).exclude(status=Entitlement.STATUS_REVOKED)
    count = active_ents.count()
    if count:
        active_ents.update(needs_verification=True, status=Entitlement.STATUS_TO_VERIFY)
    for admin in superadmins:
        notify_user(
            recipient=admin,
            event_type="AD_ACCOUNT_DISABLED",
            title=f"Konto AD wyłączone: {user.get_full_display_name()}",
            headline=f"Wykryto wyłączone konto domenowe: {user.get_full_display_name()}",
            message="Active Directory zgłosiło wyłączenie konta użytkownika. Dostępy zostały oznaczone jako Do weryfikacji, a historia została zachowana.",
            target_url="/entitlements?status=TO_VERIFY",
            severity="danger",
            badge_label="Alert bezpieczeństwa AD",
            cta_label="Sprawdź dostępy do weryfikacji",
            details=[
                ("Osoba", user.get_full_display_name()),
                ("Login", user.username),
                ("Komórka organizacyjna", user.org_unit.name if user.org_unit else "—"),
                ("Nieodebrane dostępy do weryfikacji", str(count)),
                ("Wymagane działanie", "Uruchom offboarding lub potwierdź odebranie dostępów"),
            ],
            note_title="Szczegóły zdarzenia AD",
            note_text=reason,
        )


def _make_unique_short_name(ou_name: str, ou_dn: str) -> str:
    import hashlib
    import re

    clean = re.sub(r"[^A-Za-z0-9ĄĆĘŁŃÓŚŹŻąćęłńóśźż_-]+", "-", ou_name.strip()).strip("-").upper()
    if not clean:
        clean = "OU"
    candidate = clean[:50]
    existing = OrganizationalUnit.objects.filter(short_name=candidate).first()
    if not existing or existing.ad_ou_dn.lower() == ou_dn.lower():
        return candidate
    suffix = hashlib.sha1(ou_dn.lower().encode("utf-8")).hexdigest()[:6].upper()
    return f"{clean[:43]}-{suffix}"


def _sync_org_units(conn, search_bases: list[str], excluded_patterns: list[str]) -> int:
    """
    Pobiera OU z Active Directory pod wskazanymi search_bases (np. PJ, PT, PO, PR -> SKKP, PZ),
    pomija wykluczone OU (np. OU=Emeryci) i buduje hierarchię OrganizationalUnit.
    Nie nadpisuje ręcznie zmienionych nazw komórek.
    """
    found: dict[str, dict] = {}
    for base_dn in search_bases:
        if not base_dn:
            continue
        conn.search(
            search_base=base_dn,
            search_filter="(objectClass=organizationalUnit)",
            attributes=["ou", "name", "distinguishedName"],
            paged_size=500,
        )
        for e in conn.entries:
            ou_dn = str(e["distinguishedName"].value or "").strip() if "distinguishedName" in e else ""
            if not ou_dn:
                continue
            dn_lower = ou_dn.lower()
            if excluded_patterns and any(pat in dn_lower for pat in excluded_patterns):
                continue
            # Pomijamy sam węzeł bazowy (search_base), aby komórki tego samego poziomu (PJ, PT, PO, PR, PZ)
            # były bezpośrednio jako korzenie lub pod jedną nadrzędną komórką jeśli ją dodasz ręcznie.
            if dn_lower == base_dn.lower():
                continue
            ou_name = ""
            if "ou" in e and e["ou"].value:
                val = e["ou"].value
                ou_name = str(val[0] if isinstance(val, list) else val).strip()
            elif "name" in e and e["name"].value:
                ou_name = str(e["name"].value).strip()
            if not ou_name:
                first = ou_dn.split(",", 1)[0]
                ou_name = first.split("=", 1)[1].strip() if "=" in first else first.strip()
            found[dn_lower] = {"dn": ou_dn, "name": ou_name}

    # Sortowanie od najpłytszych (najkrótsze DN) do najgłębszych (np. PR przed SKKP)
    sorted_ous = sorted(found.values(), key=lambda x: len(x["dn"]))
    dn_to_obj: dict[str, OrganizationalUnit] = {
        ou.ad_ou_dn.lower(): ou
        for ou in OrganizationalUnit.objects.exclude(ad_ou_dn="")
    }
    created_count = 0

    for item in sorted_ous:
        ou_dn = item["dn"]
        dn_lower = ou_dn.lower()
        parts = ou_dn.split(",", 1)
        parent_dn_lower = parts[1].strip().lower() if len(parts) > 1 else ""
        parent_obj = dn_to_obj.get(parent_dn_lower)

        existing = dn_to_obj.get(dn_lower)
        if existing:
            changed = False
            if parent_obj and existing.parent_id != parent_obj.id:
                existing.parent = parent_obj
                changed = True
            if changed:
                existing.save(update_fields=["parent", "updated_at"])
            continue

        short_name = _make_unique_short_name(item["name"], ou_dn)
        obj = OrganizationalUnit.objects.create(
            name=item["name"][:200],
            short_name=short_name,
            parent=parent_obj,
            ad_ou_dn=ou_dn[:500],
            is_active=True,
        )
        dn_to_obj[dn_lower] = obj
        created_count += 1

    return created_count


def _map_ou_by_dn(dn: str):
    """Dopasowuje najgłębsze (najdłuższe) pasujące ad_ou_dn (np. SKKP przed PR)."""
    dn_lower = (dn or "").lower()
    candidates = list(
        OrganizationalUnit.objects.filter(is_active=True).exclude(ad_ou_dn="")
    )
    candidates.sort(key=lambda o: len(o.ad_ou_dn), reverse=True)
    for ou in candidates:
        if ou.ad_ou_dn.lower() in dn_lower:
            return ou
    return None


def _apply_group_mappings(user: User, member_of: list[str]):
    if not member_of:
        return
    member_lower = {g.lower() for g in member_of}
    for mapping in ADGroupMapping.objects.filter(is_active=True).select_related("role"):
        if mapping.ad_group_dn.lower() in member_lower:
            RoleAssignment.objects.get_or_create(
                user=user,
                role=mapping.role,
                org_unit=mapping.org_unit,
                system=mapping.system,
                defaults={"is_active": True},
            )


def _process_ad_entry(entry_dict: dict, source_domain: str) -> str:
    """
    Przetwarza pojedynczy rekord z AD.
    Zwraca: 'created' | 'updated' | 'disabled' | 'skipped'.
    Nigdy nie usuwa historii ani ewidencji uprawnień!
    """
    raw_guid = entry_dict.get("objectGUID")
    sam = (entry_dict.get("sAMAccountName") or "").strip()
    if not raw_guid or not sam:
        return "skipped"

    guid = _normalize_guid(raw_guid)
    upn = (entry_dict.get("userPrincipalName") or "").strip()
    dn = (entry_dict.get("distinguishedName") or "").strip()
    display = (entry_dict.get("displayName") or "").strip()
    given = (entry_dict.get("givenName") or "").strip()
    sn = (entry_dict.get("sn") or "").strip()
    mail = (entry_dict.get("mail") or "").strip()
    dept = (entry_dict.get("department") or "").strip()
    title = (entry_dict.get("title") or "").strip()
    manager_dn = (entry_dict.get("manager") or "").strip()
    enabled = _is_uac_enabled(entry_dict.get("userAccountControl", 512))
    member_of = entry_dict.get("memberOf") or []
    if isinstance(member_of, str):
        member_of = [member_of]

    full_name = f"{given} {sn}".strip()
    computed_display = full_name or display or sam
    mapped_ou = _map_ou_by_dn(dn)
    now = timezone.now()

    with transaction.atomic():
        identity = ADIdentity.objects.select_related("user").filter(
            source_domain=source_domain, object_guid=guid
        ).first()

        if identity:
            user = identity.user
            was_active = user.is_active
            user.first_name = given or user.first_name
            user.last_name = sn or user.last_name
            existing_full = f"{user.first_name} {user.last_name}".strip()
            user.display_name = existing_full or display or user.display_name
            user.email = mail or user.email
            user.position = title or user.position
            if mapped_ou and not user.org_unit_id:
                user.org_unit = mapped_ou
            user.is_active = enabled
            user.is_ad_user = True
            user.save()

            identity.sam_account_name = sam
            identity.user_principal_name = upn
            identity.distinguished_name = dn
            identity.department = dept
            identity.manager_dn = manager_dn
            identity.ad_enabled = enabled
            identity.last_synced_at = now
            identity.save()

            _apply_group_mappings(user, member_of)

            if was_active and not enabled:
                _alert_admins_about_disabled_user(
                    user, f"Konto domenowe {sam} zostało wyłączone w AD ({source_domain})"
                )
                return "disabled"
            return "updated"

        # Nowy użytkownik z AD (nie zapisujemy hasła domenowego!)
        user = User.objects.filter(username=sam).first()
        is_new = user is None
        if is_new:
            user = User(
                username=sam,
                first_name=given,
                last_name=sn,
                display_name=computed_display,
                email=mail,
                position=title,
                org_unit=mapped_ou,
                is_active=enabled,
                is_ad_user=True,
                is_demo_user=False,
            )
            user.set_unusable_password()
            user.save()
            default_role = Role.objects.filter(code=Role.CODE_USER).first()
            if default_role:
                RoleAssignment.objects.get_or_create(user=user, role=default_role)
        else:
            user.is_ad_user = True
            user.is_active = enabled
            user.save(update_fields=["is_ad_user", "is_active"])

        ADIdentity.objects.create(
            user=user,
            source_domain=source_domain,
            object_guid=guid,
            sam_account_name=sam,
            user_principal_name=upn,
            distinguished_name=dn,
            department=dept,
            manager_dn=manager_dn,
            ad_enabled=enabled,
            last_synced_at=now,
        )
        _apply_group_mappings(user, member_of)
        if not enabled:
            _alert_admins_about_disabled_user(
                user, f"Zaimportowane konto {sam} jest wyłączone w AD"
            )
            return "disabled"
        return "created" if is_new else "updated"


def run_ad_sync(*, actor=None, mode: str = "FULL", request=None) -> SyncHistory:
    """
    Wykonuje synchronizację użytkowników z Active Directory (LDAPS) lub
    bezpieczną symulację w środowisku deweloperskim.
    Błąd synchronizacji nigdy nie usuwa istniejących użytkowników!
    """
    use_demo_sim = (not settings.AD_ENABLED) and settings.DEMO_MODE and settings.ENVIRONMENT == "development"
    source = "AD_DEMO_SIM" if use_demo_sim else "AD_LDAPS"

    sync = SyncHistory.objects.create(
        source=source,
        sync_mode=mode,
        status="RUNNING",
        triggered_by=actor,
    )

    try:
        excluded_patterns = [p.lower() for p in getattr(settings, "AD_EXCLUDED_OUS", []) if p.strip()]
        org_units_created = 0
        entries: list[dict] = []
        if use_demo_sim:
            # Fikcyjne dane testowe wyłącznie do demonstracji działania synchronizacji w dev
            entries = [
                {
                    "objectGUID": "11111111-2222-3333-4444-555555555501",
                    "sAMAccountName": "tomasz.nowicki.ad",
                    "userPrincipalName": "tomasz.nowicki.ad@demo.local",
                    "displayName": "Tomasz Nowicki (AD demo)",
                    "givenName": "Tomasz",
                    "sn": "Nowicki",
                    "mail": "tomasz.nowicki@demo.kppsp-oswiecim.local",
                    "department": "JRG Oświęcim",
                    "title": "Starszy ratownik",
                    "distinguishedName": "CN=Tomasz Nowicki,OU=JRG,OU=KP-Oswiecim,DC=demo,DC=local",
                    "userAccountControl": 512,  # aktywne
                    "memberOf": [],
                },
                {
                    "objectGUID": "11111111-2222-3333-4444-555555555502",
                    "sAMAccountName": "piotr.kaminski",
                    "userPrincipalName": "piotr.kaminski@demo.local",
                    "displayName": "Piotr Kamiński",
                    "givenName": "Piotr",
                    "sn": "Kamiński",
                    "mail": "piotr.kaminski@demo.kppsp-oswiecim.local",
                    "department": "Wydział Kwatermistrzowsko-Techniczny",
                    "title": "Były pracownik administracyjny",
                    "distinguishedName": "CN=Piotr Kaminski,OU=Kwatermistrzowski,OU=KP-Oswiecim,DC=demo,DC=local",
                    "userAccountControl": 514,  # wyłączone (512 + 2)
                    "memberOf": [],
                },
            ]
        else:
            if not settings.AD_ENABLED:
                raise RuntimeError("Integracja Active Directory jest wyłączona (AD_ENABLED=false).")
            conn = _create_ldap_connection()
            search_bases = settings.AD_ALLOWED_OUS or [settings.AD_BASE_DN]

            # Automatyczna synchronizacja struktury organizacyjnej z OU
            if getattr(settings, "AD_SYNC_ORG_UNITS", True):
                org_base = getattr(settings, "AD_ORG_BASE_OU", "").strip()
                ou_bases = [org_base] if org_base else search_bases
                org_units_created = _sync_org_units(conn, ou_bases, excluded_patterns)

            ldap_filter = "(&(objectCategory=person)(objectClass=user))"
            if mode == "INCREMENTAL":
                last_ok = (
                    SyncHistory.objects.filter(source="AD_LDAPS", status__in=["SUCCESS", "PARTIAL"])
                    .order_by("-finished_at")
                    .first()
                )
                if last_ok and last_ok.finished_at:
                    ts = (last_ok.finished_at - timedelta(minutes=5)).strftime("%Y%m%d%H%M%S.0Z")
                    ldap_filter = f"(&(objectCategory=person)(objectClass=user)(whenChanged>={ts}))"

            for base_dn in search_bases:
                conn.search(
                    search_base=base_dn,
                    search_filter=ldap_filter,
                    attributes=AD_USER_ATTRIBUTES,
                    paged_size=500,
                )
                for e in conn.entries:
                    d = {}
                    for attr in AD_USER_ATTRIBUTES:
                        if attr in e:
                            val = e[attr].value
                            d[attr] = val
                    entries.append(d)
            conn.unbind()

        created = updated = disabled = excluded = errors = 0
        for ent in entries:
            dn_lower = str(ent.get("distinguishedName") or "").lower()
            if excluded_patterns and any(pat in dn_lower for pat in excluded_patterns):
                excluded += 1
                continue
            try:
                res = _process_ad_entry(ent, settings.AD_SOURCE_DOMAIN)
                if res == "created":
                    created += 1
                elif res == "updated":
                    updated += 1
                elif res == "disabled":
                    disabled += 1
            except Exception:
                errors += 1

        sync.created_count = created
        sync.updated_count = updated
        sync.disabled_count = disabled
        sync.error_count = errors
        sync.status = "PARTIAL" if errors else "SUCCESS"
        sync.summary = {
            "processed": len(entries),
            "created": created,
            "updated": updated,
            "disabled": disabled,
            "excluded": excluded,
            "org_units_created": org_units_created,
            "errors": errors,
        }
        sync.finished_at = timezone.now()
        sync.save()

        log_audit_event(
            action="AD_SYNC_COMPLETED",
            actor=actor,
            object_type="SyncHistory",
            object_id=str(sync.id),
            result="SUCCESS" if not errors else "FAILURE",
            metadata={"source": source, "mode": mode, **sync.summary},
            request=request,
        )
    except Exception as exc:
        sync.status = "FAILED"
        sync.error_message = str(exc)
        sync.finished_at = timezone.now()
        sync.save()
        log_audit_event(
            action="AD_SYNC_FAILED",
            actor=actor,
            object_type="SyncHistory",
            object_id=str(sync.id),
            result="FAILURE",
            metadata={"source": source, "mode": mode, "error": str(exc)},
            request=request,
        )
        superadmins = User.objects.filter(
            role_assignments__role__code=Role.CODE_SUPERADMIN,
            role_assignments__is_active=True,
            is_active=True,
        ).distinct()
        for sa in superadmins:
            notify_user(
                recipient=sa,
                event_type="AD_SYNC_FAILED",
                title=f"Błąd synchronizacji Active Directory ({mode})",
                headline="Synchronizacja użytkowników z Active Directory nie powiodła się",
                message="Żadne istniejące konta ani uprawnienia nie zostały usunięte. Sprawdź konfigurację LDAPS oraz historię synchronizacji.",
                target_url="/integrations",
                severity="danger",
                badge_label="Błąd integracji AD",
                cta_label="Sprawdź integrację AD",
                details=[
                    ("Źródło", source),
                    ("Tryb synchronizacji", mode),
                    ("Data błędu", sync.finished_at.strftime("%Y-%m-%d %H:%M") if sync.finished_at else "—"),
                ],
                note_title="Komunikat błędu",
                note_text=str(exc),
            )

    return sync
