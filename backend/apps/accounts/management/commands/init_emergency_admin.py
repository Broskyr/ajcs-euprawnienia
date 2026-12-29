import os
from django.core.management.base import BaseCommand
from apps.accounts.models import Role, RoleAssignment, User
from apps.audit.services import log_audit_event


class Command(BaseCommand):
    help = "Bezpiecznie inicjuje awaryjne konto lokalnego administratora (idempotentnie)."

    def handle(self, *args, **options):
        username = os.environ.get("EMERGENCY_ADMIN_USERNAME", "admin.lokalny").strip()
        email = os.environ.get("EMERGENCY_ADMIN_EMAIL", "admin.lokalny@kppsp-oswiecim.local").strip()
        password = os.environ.get("EMERGENCY_ADMIN_PASSWORD", "").strip()

        role, _ = Role.objects.get_or_create(
            code=Role.CODE_SUPERADMIN,
            defaults={
                "name": Role.ROLE_LABELS[Role.CODE_SUPERADMIN],
                "description": "Pełne zarządzanie aplikacją i konfiguracją.",
            },
        )

        if User.objects.filter(username=username).exists():
            self.stdout.write(f"[init_emergency_admin] Konto '{username}' już istnieje.")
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
