import os
from django.conf import settings
from django.core.management.base import BaseCommand
from apps.accounts.models import Role, RoleAssignment, User
from apps.audit.services import log_audit_event
from apps.core.models import AppSetting


class Command(BaseCommand):
    help = "Bezpiecznie inicjuje awaryjne konto lokalnego administratora, role RBAC oraz domyślne ustawienia (idempotentnie)."

    def handle(self, *args, **options):
        username = os.environ.get("EMERGENCY_ADMIN_USERNAME", "admin.lokalny").strip()
        email = os.environ.get("EMERGENCY_ADMIN_EMAIL", "admin.lokalny@kppsp-oswiecim.local").strip()
        password = os.environ.get("EMERGENCY_ADMIN_PASSWORD", "").strip()

        default_settings = [
            (
                "sod_block_same_approver_and_admin",
                {"enabled": bool(getattr(settings, "SOD_BLOCK_SAME_APPROVER_AND_ADMIN", True))},
                "Blokuje sytuację, w której ta sama osoba zatwierdza i realizuje tę samą pozycję wniosku.",
            ),
            (
                "session_inactivity_timeout_seconds",
                {"seconds": int(getattr(settings, "SESSION_INACTIVITY_TIMEOUT_SECONDS", 1800))},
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

        descriptions = {
            Role.CODE_SUPERADMIN: "Pełne zarządzanie aplikacją, katalogami i ustawieniami.",
            Role.CODE_ORG_MANAGER: "Składanie wniosków i podgląd uprawnień w podległej komórce.",
            Role.CODE_SYSTEM_OWNER: "Akceptacja, odrzucanie i zwrot wniosków dla przypisanych systemów.",
            Role.CODE_SYSTEM_ADMIN: "Realizacja nadania, modyfikacji i odebrania uprawnień.",
            Role.CODE_AUDITOR: "Dostęp wyłącznie do odczytu oraz przegląd dziennika audytowego.",
            Role.CODE_USER: "Podgląd własnych uprawnień i dotyczących użytkownika wniosków.",
        }
        roles = {}
        for code, label in Role.ROLE_LABELS.items():
            roles[code], _ = Role.objects.get_or_create(
                code=code,
                defaults={"name": label, "description": descriptions.get(code, "")},
            )
        role = roles[Role.CODE_SUPERADMIN]

        if User.objects.filter(username=username).exists():
            self.stdout.write(
                f"[init_emergency_admin] Konto '{username}' już istnieje (role RBAC i domyślne ustawienia zweryfikowane)."
            )
            return

        if not password:
            self.stderr.write(
                "[init_emergency_admin] Brak zmiennej EMERGENCY_ADMIN_PASSWORD – pominięto tworzenie konta."
            )
            return

        user = User.objects.create_superuser(
            username=username,
            email=email,
            password=password,
            first_name="Administrator",
            last_name="Awaryjny",
            display_name="Administrator Awaryjny (lokalny)",
            position="Konto awaryjne IT",
            is_emergency_admin=True,
            is_demo_user=False,
        )
        RoleAssignment.objects.get_or_create(user=user, role=role)
        log_audit_event(
            action="EMERGENCY_ADMIN_CREATED",
            actor_username="system",
            object_type="User",
            object_id=str(user.id),
            metadata={"username": username},
        )
        self.stdout.write(self.style.SUCCESS(f"[init_emergency_admin] Utworzono konto '{username}'."))
