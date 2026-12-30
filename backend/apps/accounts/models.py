import uuid
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    display_name = models.CharField(max_length=255, blank=True)
    position = models.CharField(max_length=200, blank=True)
    org_unit = models.ForeignKey(
        "organization.OrganizationalUnit",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="members",
    )
    is_emergency_admin = models.BooleanField(default=False)
    is_ad_user = models.BooleanField(default=False)
    is_demo_user = models.BooleanField(default=False)

    class Meta:
        verbose_name = "Użytkownik"
        verbose_name_plural = "Użytkownicy"
        ordering = ["last_name", "first_name", "username"]

    def get_full_display_name(self) -> str:
        full = f"{self.first_name} {self.last_name}".strip()
        if full:
            return full
        if self.display_name:
            return self.display_name
        return self.username

    def __str__(self):
        return self.get_full_display_name()

    def get_role_codes(self) -> set[str]:
        return set(
            self.role_assignments.filter(is_active=True).values_list("role__code", flat=True)
        )

    def has_role(self, code: str) -> bool:
        return self.role_assignments.filter(is_active=True, role__code=code).exists()

    def is_superadmin(self) -> bool:
        return self.is_superuser or self.has_role(Role.CODE_SUPERADMIN)

    def managed_org_unit_ids(self) -> set:
        ids = set(
            self.role_assignments.filter(
                is_active=True,
                role__code=Role.CODE_ORG_MANAGER,
                org_unit__isnull=False,
            ).values_list("org_unit_id", flat=True)
        )
        ids.update(self.managed_org_units.filter(is_active=True).values_list("id", flat=True))
        ids.update(self.deputy_org_units.filter(is_active=True).values_list("id", flat=True))
        return ids

    def owned_system_ids(self) -> set:
        from apps.systems.models import SystemCatalog

        ids = set(
            SystemCatalog.objects.filter(owner=self, is_active=True).values_list("id", flat=True)
        )
        ids.update(
            self.role_assignments.filter(
                is_active=True,
                role__code=Role.CODE_SYSTEM_OWNER,
                system__isnull=False,
            ).values_list("system_id", flat=True)
        )
        return ids

    def administered_system_ids(self) -> set:
        from apps.systems.models import SystemCatalog

        ids = set(
            SystemCatalog.objects.filter(administrators=self, is_active=True).values_list(
                "id", flat=True
            )
        )
        ids.update(
            self.role_assignments.filter(
                is_active=True,
                role__code=Role.CODE_SYSTEM_ADMIN,
                system__isnull=False,
            ).values_list("system_id", flat=True)
        )
        return ids


class ADIdentity(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="ad_identity")
    source_domain = models.CharField(max_length=150)
    object_guid = models.CharField(max_length=64)
    sam_account_name = models.CharField(max_length=150)
    user_principal_name = models.CharField(max_length=255, blank=True)
    distinguished_name = models.CharField(max_length=500, blank=True)
    department = models.CharField(max_length=200, blank=True)
    manager_dn = models.CharField(max_length=500, blank=True)
    ad_enabled = models.BooleanField(default=True)
    last_synced_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Tożsamość Active Directory"
        verbose_name_plural = "Tożsamości Active Directory"
        constraints = [
            models.UniqueConstraint(
                fields=["source_domain", "object_guid"], name="unique_ad_domain_guid"
            )
        ]

    def __str__(self):
        return f"{self.source_domain}\\{self.sam_account_name}"


class Role(models.Model):
    CODE_SUPERADMIN = "SUPERADMIN"
    CODE_ORG_MANAGER = "ORG_MANAGER"
    CODE_SYSTEM_OWNER = "SYSTEM_OWNER"
    CODE_SYSTEM_ADMIN = "SYSTEM_ADMIN"
    CODE_AUDITOR = "AUDITOR"
    CODE_USER = "USER"

    ROLE_LABELS = {
        CODE_SUPERADMIN: "Superadministrator",
        CODE_ORG_MANAGER: "Kierownik komórki organizacyjnej",
        CODE_SYSTEM_OWNER: "Właściciel systemu",
        CODE_SYSTEM_ADMIN: "Administrator systemu",
        CODE_AUDITOR: "Audytor",
        CODE_USER: "Użytkownik",
    }

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=50, unique=True)
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)

    class Meta:
        verbose_name = "Rola aplikacyjna"
        verbose_name_plural = "Role aplikacyjne"
        ordering = ["name"]

    def __str__(self):
        return self.name


class RoleAssignment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="role_assignments")
    role = models.ForeignKey(Role, on_delete=models.PROTECT, related_name="assignments")
    org_unit = models.ForeignKey(
        "organization.OrganizationalUnit",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="role_assignments",
    )
    system = models.ForeignKey(
        "systems.SystemCatalog",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="role_assignments",
    )
    is_active = models.BooleanField(default=True)
    assigned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Przypisanie roli"
        verbose_name_plural = "Przypisania ról"
        indexes = [
            models.Index(fields=["user", "is_active"]),
        ]

    def __str__(self):
        return f"{self.user} -> {self.role.code}"
