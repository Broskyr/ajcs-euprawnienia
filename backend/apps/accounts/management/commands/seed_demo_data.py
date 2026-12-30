from datetime import timedelta
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.accounts.models import Role, RoleAssignment, User
from apps.audit.services import log_audit_event
from apps.core.models import AppSetting, Notification
from apps.documents.services import generate_request_pdf
from apps.entitlements.models import Entitlement, EntitlementHistory
from apps.organization.models import OrganizationalUnit
from apps.requests_workflow.models import AccessRequest, Decision, Fulfillment, RequestItem, RequestVersion
from apps.requests_workflow.state_machine import (
    STATUS_FULFILLED,
    STATUS_PENDING_APPROVAL,
    STATUS_PENDING_FULFILLMENT,
    STATUS_RETURNED,
)
from apps.systems.models import SystemCatalog, SystemRole


class Command(BaseCommand):
    help = "Ładuje fikcyjne dane demonstracyjne KP PSP Oświęcim (wyłącznie tryb deweloperski)."

    def handle(self, *args, **options):
        if not (settings.DEMO_MODE and settings.ENVIRONMENT == "development"):
            raise CommandError(
                "Komenda seed_demo_data jest dozwolona wyłącznie gdy DEMO_MODE=true oraz ENVIRONMENT=development."
            )

        today = timezone.localdate()

        # 1. Role RBAC
        roles = {}
        descriptions = {
            Role.CODE_SUPERADMIN: "Pełne zarządzanie aplikacją, katalogami i ustawieniami.",
            Role.CODE_ORG_MANAGER: "Składanie wniosków i podgląd uprawnień w podległej komórce.",
            Role.CODE_SYSTEM_OWNER: "Akceptacja, odrzucanie i zwrot wniosków dla przypisanych systemów.",
            Role.CODE_SYSTEM_ADMIN: "Realizacja nadania, modyfikacji i odebrania uprawnień.",
            Role.CODE_AUDITOR: "Dostęp wyłącznie do odczytu oraz przegląd dziennika audytowego.",
            Role.CODE_USER: "Podgląd własnych uprawnień i dotyczących użytkownika wniosków.",
        }
        for code, label in Role.ROLE_LABELS.items():
            roles[code], _ = Role.objects.get_or_create(
                code=code, defaults={"name": label, "description": descriptions[code]}
            )

        # 2. Ustawienia domyślne
        default_settings = [
            (
                "sod_block_same_approver_and_admin",
                {"enabled": True},
                "Blokuje sytuację, w której ta sama osoba zatwierdza i realizuje tę samą pozycję wniosku.",
            ),
            (
                "session_inactivity_timeout_seconds",
                {"seconds": settings.SESSION_INACTIVITY_TIMEOUT_SECONDS},
                "Czas bezczynności sesji przed automatycznym wylogowaniem (sekundy).",
            ),
            (
                "expiring_warning_days",
                {"days": 30},
                "Liczba dni przed końcem ważności dostępu, kiedy oznaczany jest jako wygasający.",
            ),
            (
                "review_reminder_days_before",
                {"days": 14},
                "Liczba dni przed terminem przeglądu okresowego, kiedy wysyłane jest przypomnienie e-mail.",
            ),
            (
                "email_notifications_enabled",
                {"enabled": True},
                "Włącza wysyłkę powiadomień e-mail (HTML) dla zdarzeń obiegu wniosków i alertów bezpieczeństwa.",
            ),
        ]
        for key, val, desc in default_settings:
            AppSetting.objects.get_or_create(key=key, defaults={"value": val, "description": desc})

        # 3. Struktura organizacyjna (fikcyjne mapowanie OU)
        root_ou, _ = OrganizationalUnit.objects.get_or_create(
            short_name="KP-OSW",
            defaults={
                "name": "Komenda Powiatowa PSP w Oświęcimiu",
                "ad_ou_dn": "OU=KP-Oswiecim,DC=demo,DC=local",
            },
        )
        ou_op, _ = OrganizationalUnit.objects.get_or_create(
            short_name="PR",
            defaults={
                "name": "Wydział Operacyjny",
                "parent": root_ou,
                "ad_ou_dn": "OU=Operacyjny,OU=KP-Oswiecim,DC=demo,DC=local",
            },
        )
        ou_jrg, _ = OrganizationalUnit.objects.get_or_create(
            short_name="JRG-OSW",
            defaults={
                "name": "Jednostka Ratowniczo-Gaśnicza w Oświęcimiu",
                "parent": root_ou,
                "ad_ou_dn": "OU=JRG,OU=KP-Oswiecim,DC=demo,DC=local",
            },
        )
        ou_skkp, _ = OrganizationalUnit.objects.get_or_create(
            short_name="SKKP",
            defaults={
                "name": "Stanowisko Kierowania Komendanta Powiatowego",
                "parent": ou_op,
                "ad_ou_dn": "OU=SKKP,OU=Operacyjny,OU=KP-Oswiecim,DC=demo,DC=local",
            },
        )
        ou_kwt, _ = OrganizationalUnit.objects.get_or_create(
            short_name="PT",
            defaults={
                "name": "Wydział Kwatermistrzowsko-Techniczny",
                "parent": root_ou,
                "ad_ou_dn": "OU=Kwatermistrzowski,OU=KP-Oswiecim,DC=demo,DC=local",
            },
        )

        # 4. Użytkownicy demonstracyjni (wyłącznie fikcyjne dane!)
        demo_pw = "DemoPass!2026"

        def ensure_user(username, first, last, position, org, active=True, email=None):
            u, created = User.objects.get_or_create(
                username=username,
                defaults={
                    "first_name": first,
                    "last_name": last,
                    "display_name": f"{first} {last}",
                    "position": position,
                    "org_unit": org,
                    "email": email or f"{username}@demo.kppsp-oswiecim.local",
                    "is_active": active,
                    "is_demo_user": True,
                },
            )
            if created:
                u.set_password(demo_pw)
                u.save()
            return u

        u_super = ensure_user("superadmin.demo", "Tomasz", "Wójcik", "Starszy specjalista ds. IT", root_ou)
        u_mgr_jrg = ensure_user("kierownik.jrg", "Marek", "Kowalczyk", "Dowódca JRG", ou_jrg)
        u_mgr_op = ensure_user("kierownik.op", "Katarzyna", "Mazur", "Naczelnik Wydziału Operacyjnego", ou_op)
        u_owner = ensure_user("wlasciciel.it", "Rafał", "Dąbrowski", "Właściciel systemów IT", root_ou)
        u_admin = ensure_user("admin.it", "Łukasz", "Lewandowski", "Administrator systemów IT", root_ou)
        u_audit = ensure_user("audytor.szbi", "Magdalena", "Krawczyk", "Pełnomocnik ds. SZBI", root_ou)
        u_jan = ensure_user("jan.nowak", "Jan", "Nowak", "Dowódca zmiany", ou_jrg)
        u_anna = ensure_user("anna.zielinska", "Anna", "Zielińska", "Dyżurny SKKP", ou_skkp)
        u_kwt = ensure_user("michal.kaczmarek", "Michał", "Kaczmarek", "Starszy inspektor", ou_kwt)
        u_inactive = ensure_user("piotr.kaminski", "Piotr", "Kamiński", "Były pracownik administracyjny", ou_kwt, active=False)

        ou_jrg.manager = u_mgr_jrg
        ou_jrg.save(update_fields=["manager"])
        ou_op.manager = u_mgr_op
        ou_op.save(update_fields=["manager"])
        ou_skkp.manager = u_mgr_op
        ou_skkp.save(update_fields=["manager"])

        # Przypisania ról
        role_links = [
            (u_super, Role.CODE_SUPERADMIN, None, None),
            (u_mgr_jrg, Role.CODE_ORG_MANAGER, ou_jrg, None),
            (u_mgr_op, Role.CODE_ORG_MANAGER, ou_op, None),
            (u_mgr_op, Role.CODE_ORG_MANAGER, ou_skkp, None),
            (u_owner, Role.CODE_SYSTEM_OWNER, None, None),
            (u_admin, Role.CODE_SYSTEM_ADMIN, None, None),
            (u_audit, Role.CODE_AUDITOR, None, None),
            (u_jan, Role.CODE_USER, None, None),
            (u_anna, Role.CODE_USER, None, None),
            (u_kwt, Role.CODE_USER, None, None),
        ]
        for u, rcode, ou, sys in role_links:
            RoleAssignment.objects.get_or_create(user=u, role=roles[rcode], org_unit=ou, system=sys)

        # 5. Katalog systemów przykładowych (edytowalne dane demo)
        systems_def = [
            ("AD", "Active Directory", "Infrastruktura", "CRITICAL", 180, [
                ("USER", "Użytkownik domenowy", False),
                ("HELP_DESK", "Operator pomocy technicznej", True),
                ("DOMAIN_ADMIN", "Administrator domeny", True),
            ]),
            ("SWD-PSP", "SWD PSP", "System operacyjny", "CRITICAL", 90, [
                ("DISPATCHER", "Dyżurny SKKP", False),
                ("VIEWER", "Podgląd zdarzeń", False),
                ("ADMIN_LOCAL", "Administrator lokalny SWD", True),
            ]),
            ("EZD", "EZD", "Obieg dokumentów", "HIGH", 180, [
                ("EMPLOYEE", "Pracownik merytoryczny", False),
                ("MANAGER", "Kierownik / dekretujący", False),
                ("ADMIN", "Administrator EZD", True),
            ]),
            ("MAIL", "Poczta elektroniczna", "Komunikacja", "HIGH", 365, [
                ("MAILBOX", "Skrzynka służbowa", False),
                ("SHARED_ACCESS", "Dostęp do skrzynki funkcyjnej", False),
            ]),
            ("VPN", "VPN", "Sieć i bezpieczeństwo", "CRITICAL", 90, [
                ("REMOTE_USER", "Dostęp zdalny standardowy", False),
                ("ADMIN_VPN", "Dostęp zdalny administracyjny", True),
            ]),
            ("OGIER", "OGiER", "Gospodarka zasobami", "MEDIUM", 180, [
                ("USER", "Użytkownik podstawowy", False),
                ("EDITOR", "Redaktor / kwatermistrz", False),
            ]),
            ("GLPI", "GLPI", "ITSM / Helpdesk", "MEDIUM", 180, [
                ("REQUESTER", "Zgłaszający", False),
                ("TECH", "Technik IT", True),
            ]),
            ("SNIPE-IT", "Snipe-IT", "Ewidencja sprzętu", "MEDIUM", 180, [
                ("VIEWER", "Podgląd zasobów", False),
                ("ASSET_MANAGER", "Zarządzanie majątkiem IT", True),
            ]),
            ("WAZUH", "Wazuh", "Bezpieczeństwo (SIEM)", "CRITICAL", 90, [
                ("ANALYST", "Analityk SOC / SZBI (odczyt)", False),
                ("ADMIN", "Administrator Wazuh", True),
            ]),
            ("FILES", "Zasoby sieciowe", "Infrastruktura", "HIGH", 180, [
                ("RO_PUBLIC", "Odczyt – zasób wspólny", False),
                ("RW_UNIT", "Zapis – katalog komórki", False),
            ]),
        ]

        systems = {}
        sys_roles = {}
        for code, name, cat, crit, rev_days, rlist in systems_def:
            sys_obj, _ = SystemCatalog.objects.get_or_create(
                code=code,
                defaults={
                    "name": name,
                    "description": f"Przykładowy system demonstracyjny: {name} (dane edytowalne).",
                    "category": cat,
                    "owner": u_owner,
                    "criticality": crit,
                    "review_frequency_days": rev_days,
                    "security_requirements": "Dostęp zgodnie z zasadą minimalnych uprawnień." if crit != "CRITICAL" else "Wymagane uzasadnienie służbowe oraz okresowy przegląd co 90–180 dni.",
                },
            )
            sys_obj.administrators.add(u_admin)
            systems[code] = sys_obj
            for rcode, rname, is_priv in rlist:
                sr, _ = SystemRole.objects.get_or_create(
                    system=sys_obj,
                    code=rcode,
                    defaults={"name": rname, "is_privileged": is_priv},
                )
                sys_roles[(code, rcode)] = sr

        # Uzupełnienie przypisań właściciela i administratora do konkretnych systemów
        for sys_obj in systems.values():
            RoleAssignment.objects.get_or_create(
                user=u_owner, role=roles[Role.CODE_SYSTEM_OWNER], system=sys_obj
            )
            RoleAssignment.objects.get_or_create(
                user=u_admin, role=roles[Role.CODE_SYSTEM_ADMIN], system=sys_obj
            )

        # 6. Przykładowe uprawnienia w ewidencji (jeśli brak)
        if not Entitlement.objects.exists():
            sample_ents = [
                (u_jan, "AD", "USER", Entitlement.STATUS_ACTIVE, None, today + timedelta(days=120)),
                (u_jan, "MAIL", "MAILBOX", Entitlement.STATUS_ACTIVE, None, today + timedelta(days=200)),
                (u_jan, "EZD", "EMPLOYEE", Entitlement.STATUS_EXPIRING, today + timedelta(days=14), today + timedelta(days=14)),
                (u_anna, "SWD-PSP", "DISPATCHER", Entitlement.STATUS_ACTIVE, None, today + timedelta(days=60)),
                (u_anna, "AD", "USER", Entitlement.STATUS_ACTIVE, None, today + timedelta(days=140)),
                (u_kwt, "OGIER", "EDITOR", Entitlement.STATUS_EXPIRED_NOT_REVOKED, today - timedelta(days=10), today - timedelta(days=20)),
                (u_inactive, "EZD", "EMPLOYEE", Entitlement.STATUS_TO_VERIFY, None, today - timedelta(days=5)),
                (u_inactive, "VPN", "REMOTE_USER", Entitlement.STATUS_ACTIVE, None, today - timedelta(days=3)),
            ]
            for user, scode, rcode, st, valid_until, next_rev in sample_ents:
                ent = Entitlement.objects.create(
                    user=user,
                    system=systems[scode],
                    system_role=sys_roles[(scode, rcode)],
                    account_identifier=user.username,
                    status=st,
                    granted_at=today - timedelta(days=120),
                    valid_until=valid_until,
                    grant_basis="Dane początkowe środowiska demonstracyjnego (do weryfikacji).",
                    approved_by=u_owner,
                    fulfilled_by=u_admin,
                    last_reviewed_at=today - timedelta(days=120),
                    next_review_at=next_rev,
                    needs_verification=(st == Entitlement.STATUS_TO_VERIFY),
                )
                EntitlementHistory.objects.create(
                    entitlement=ent,
                    actor=u_super,
                    event_type="SEED_DEMO",
                    new_state={"status": st, "role": rcode},
                    reason="Inicjalizacja danych demonstracyjnych",
                )

        # 7. Przykładowe wnioski w różnych stanach (jeśli brak)
        if not AccessRequest.objects.exists():
            year = today.year

            # Wniosek 1: Wielopozycyjny, oczekuje na akceptację
            r1 = AccessRequest.objects.create(
                request_number=f"WN/{year}/000001",
                request_type="GRANT",
                aggregate_status="PENDING_APPROVAL",
                current_version=1,
                requester=u_mgr_jrg,
                subject_user=u_jan,
                org_unit=ou_jrg,
                subject_position=u_jan.position,
                justification="Zastępstwo przy obsłudze zgłoszeń i dostęp zdalny podczas pełnienia dyżurów domowych.",
                submitted_at=timezone.now() - timedelta(hours=5),
            )
            RequestItem.objects.create(
                request=r1,
                version_number=1,
                system=systems["VPN"],
                system_role=sys_roles[("VPN", "REMOTE_USER")],
                operation_type="GRANT",
                status=STATUS_PENDING_APPROVAL,
                valid_from=today,
                valid_until=today + timedelta(days=90),
            )
            RequestItem.objects.create(
                request=r1,
                version_number=1,
                system=systems["GLPI"],
                system_role=sys_roles[("GLPI", "REQUESTER")],
                operation_type="GRANT",
                status=STATUS_PENDING_APPROVAL,
            )
            RequestVersion.objects.create(
                request=r1, version_number=1, created_by=u_mgr_jrg, change_reason="Utworzenie wniosku demo"
            )
            Notification.objects.create(
                recipient=u_owner,
                event_type="NEW_REQUEST_FOR_APPROVAL",
                title=f"Nowy wniosek do akceptacji: {r1.request_number}",
                message="Wniosek wielopozycyjny dla: Jan Nowak (VPN, GLPI).",
                target_url=f"/requests/{r1.id}",
            )

            # Wniosek 2: Zatwierdzony, oczekuje na realizację przez administratora IT
            r2 = AccessRequest.objects.create(
                request_number=f"WN/{year}/000002",
                request_type="GRANT",
                aggregate_status="IN_FULFILLMENT",
                current_version=1,
                requester=u_mgr_op,
                subject_user=u_anna,
                org_unit=ou_skkp,
                subject_position=u_anna.position,
                justification="Rozszerzenie zakresu obowiązków na stanowisku dyżurnego SKKP.",
                submitted_at=timezone.now() - timedelta(days=1),
            )
            i2 = RequestItem.objects.create(
                request=r2,
                version_number=1,
                system=systems["FILES"],
                system_role=sys_roles[("FILES", "RW_UNIT")],
                operation_type="GRANT",
                status=STATUS_PENDING_FULFILLMENT,
                approver=u_owner,
                approved_at=timezone.now() - timedelta(hours=12),
            )
            Decision.objects.create(
                request_item=i2,
                version_number=1,
                actor=u_owner,
                actor_name=u_owner.get_full_display_name(),
                actor_role="SYSTEM_OWNER",
                decision="APPROVE",
                justification="Zasadność służbowa potwierdzona.",
                status_before=STATUS_PENDING_APPROVAL,
                status_after="APPROVED",
            )
            RequestVersion.objects.create(
                request=r2, version_number=1, created_by=u_mgr_op, change_reason="Utworzenie wniosku demo"
            )

            # Wniosek 3: Zwrócony do poprawy
            r3 = AccessRequest.objects.create(
                request_number=f"WN/{year}/000003",
                request_type="MODIFY",
                aggregate_status="RETURNED",
                current_version=1,
                requester=u_mgr_jrg,
                subject_user=u_jan,
                org_unit=ou_jrg,
                subject_position=u_jan.position,
                justification="Dostęp do SWD PSP.",
                submitted_at=timezone.now() - timedelta(days=2),
            )
            i3 = RequestItem.objects.create(
                request=r3,
                version_number=1,
                system=systems["SWD-PSP"],
                system_role=sys_roles[("SWD-PSP", "VIEWER")],
                operation_type="MODIFY",
                status=STATUS_RETURNED,
            )
            Decision.objects.create(
                request_item=i3,
                version_number=1,
                actor=u_owner,
                actor_name=u_owner.get_full_display_name(),
                actor_role="SYSTEM_OWNER",
                decision="RETURN",
                justification="Proszę doprecyzować zakres zmian oraz okres obowiązywania dostępu.",
                status_before=STATUS_PENDING_APPROVAL,
                status_after=STATUS_RETURNED,
            )
            RequestVersion.objects.create(
                request=r3, version_number=1, created_by=u_mgr_jrg, change_reason="Utworzenie wniosku demo"
            )

            # Wniosek 4: Zakończony z wygenerowanym dokumentem PDF
            r4 = AccessRequest.objects.create(
                request_number=f"WN/{year}/000004",
                request_type="GRANT",
                aggregate_status="COMPLETED",
                current_version=1,
                requester=u_mgr_op,
                subject_user=u_anna,
                org_unit=ou_skkp,
                subject_position=u_anna.position,
                justification="Utworzenie dostępu do skrzynki funkcyjnej SKKP.",
                submitted_at=timezone.now() - timedelta(days=5),
                completed_at=timezone.now() - timedelta(days=4),
            )
            i4 = RequestItem.objects.create(
                request=r4,
                version_number=1,
                system=systems["MAIL"],
                system_role=sys_roles[("MAIL", "SHARED_ACCESS")],
                operation_type="GRANT",
                status=STATUS_FULFILLED,
                account_identifier="anna.zielinska",
                approver=u_owner,
                assigned_admin=u_admin,
                approved_at=timezone.now() - timedelta(days=4, hours=4),
                fulfilled_at=timezone.now() - timedelta(days=4),
                technical_notes="Uprawnienia dodane w systemie pocztowym (demo).",
            )
            Decision.objects.create(
                request_item=i4,
                version_number=1,
                actor=u_owner,
                actor_name=u_owner.get_full_display_name(),
                actor_role="SYSTEM_OWNER",
                decision="APPROVE",
                justification="Zatwierdzono zgodnie z zakresem obowiązków.",
                status_before=STATUS_PENDING_APPROVAL,
                status_after="APPROVED",
            )
            Fulfillment.objects.create(
                request_item=i4,
                admin=u_admin,
                action="COMPLETE",
                account_identifier="anna.zielinska",
                technical_notes="Uprawnienia dodane w systemie pocztowym (demo).",
                status_before=STATUS_PENDING_FULFILLMENT,
                status_after=STATUS_FULFILLED,
            )
            RequestVersion.objects.create(
                request=r4, version_number=1, created_by=u_mgr_op, change_reason="Utworzenie wniosku demo"
            )
            try:
                generate_request_pdf(r4, actor=u_admin)
            except Exception as exc:
                self.stderr.write(f"[seed_demo_data] Nie udało się wygenerować przykładowego PDF: {exc}")

            log_audit_event(
                action="DEMO_DATA_SEEDED",
                actor_username="system",
                object_type="System",
                metadata={"users": User.objects.count(), "systems": SystemCatalog.objects.count()},
            )

        # 8. Etap 3: Profile stanowiskowe, przegląd okresowy i zastępstwo (idempotentnie)
        from apps.lifecycle.models import AccessReview, JobProfile, JobProfileItem, Substitution

        if not JobProfile.objects.exists():
            profiles_def = [
                ("Dyżurny SKKP", "Sugerowany zestaw dostępów dla stanowiska dyżurnego SKKP.", [
                    ("AD", "USER"), ("SWD-PSP", "DISPATCHER"), ("MAIL", "MAILBOX"), ("FILES", "RW_UNIT"),
                ]),
                ("Dowódca zmiany", "Sugerowane uprawnienia dla dowódcy zmiany w JRG.", [
                    ("AD", "USER"), ("MAIL", "MAILBOX"), ("EZD", "EMPLOYEE"), ("GLPI", "REQUESTER"),
                ]),
                ("Dowódca JRG", "Rozszerzony zestaw kierowniczy dla dowódcy JRG.", [
                    ("AD", "USER"), ("MAIL", "MAILBOX"), ("EZD", "MANAGER"), ("SWD-PSP", "VIEWER"),
                ]),
                ("Pracownik administracyjny", "Standardowy zestaw biurowy.", [
                    ("AD", "USER"), ("MAIL", "MAILBOX"), ("EZD", "EMPLOYEE"), ("FILES", "RO_PUBLIC"),
                ]),
                ("Pracownik kwatermistrzostwa", "Zestaw dla Wydziału Kwatermistrzowsko-Technicznego.", [
                    ("AD", "USER"), ("MAIL", "MAILBOX"), ("OGIER", "EDITOR"), ("SNIPE-IT", "VIEWER"),
                ]),
                ("Administrator IT", "Sugerowane role techniczne (wymagają pełnej ścieżki akceptacji!).", [
                    ("AD", "HELP_DESK"), ("GLPI", "TECH"), ("SNIPE-IT", "ASSET_MANAGER"), ("WAZUH", "ANALYST"),
                ]),
            ]
            for pname, pdesc, plist in profiles_def:
                jp = JobProfile.objects.create(name=pname, description=pdesc)
                for scode, rcode in plist:
                    if (scode, rcode) in sys_roles:
                        JobProfileItem.objects.create(
                            profile=jp, system=systems[scode], system_role=sys_roles[(scode, rcode)]
                        )

        if not AccessReview.objects.exists():
            AccessReview.objects.create(
                system=systems["SWD-PSP"],
                owner=u_owner,
                title=f"Przegląd okresowy SWD PSP ({today.year})",
                due_date=today + timedelta(days=14),
            )

        if not Substitution.objects.exists():
            Substitution.objects.create(
                principal=u_mgr_jrg,
                deputy=u_mgr_op,
                scope_type="ORG_MANAGER",
                org_unit=ou_jrg,
                start_date=today,
                end_date=today + timedelta(days=14),
                reason="Zastępstwo planowane na czas urlopu (demo)",
                created_by=u_super,
            )

        self.stdout.write(self.style.SUCCESS("[seed_demo_data] Dane demonstracyjne gotowe."))
