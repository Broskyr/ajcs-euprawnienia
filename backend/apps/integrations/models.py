import uuid
from django.conf import settings
from django.db import models


class SyncHistory(models.Model):
    STATUS_CHOICES = [
        ("RUNNING", "W trakcie"),
        ("SUCCESS", "Sukces"),
        ("PARTIAL", "Częściowy sukces"),
        ("FAILED", "Błąd"),
    ]

    SOURCE_CHOICES = [
        ("AD_LDAPS", "Active Directory (LDAPS)"),
        ("AD_DEMO_SIM", "Active Directory (symulacja dev)"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    source = models.CharField(max_length=30, choices=SOURCE_CHOICES, default="AD_LDAPS")
    sync_mode = models.CharField(max_length=20, default="FULL")  # FULL | INCREMENTAL
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="RUNNING")
    triggered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="triggered_syncs",
    )
    created_count = models.PositiveIntegerField(default=0)
    updated_count = models.PositiveIntegerField(default=0)
    disabled_count = models.PositiveIntegerField(default=0)
    error_count = models.PositiveIntegerField(default=0)
    summary = models.JSONField(default=dict, blank=True)
    error_message = models.TextField(blank=True)
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Historia synchronizacji AD"
        verbose_name_plural = "Historia synchronizacji AD"
        ordering = ["-started_at"]

    def __str__(self):
        return f"{self.source} ({self.status}) – {self.started_at}"


class ADGroupMapping(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    ad_group_dn = models.CharField(max_length=500, unique=True)
    role = models.ForeignKey(
        "accounts.Role", on_delete=models.PROTECT, related_name="ad_group_mappings"
    )
    org_unit = models.ForeignKey(
        "organization.OrganizationalUnit",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    system = models.ForeignKey(
        "systems.SystemCatalog",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Mapowanie grupy AD na rolę"
        verbose_name_plural = "Mapowania grup AD na role"
        ordering = ["ad_group_dn"]

    def __str__(self):
        return f"{self.ad_group_dn} -> {self.role.code}"


class ImportJob(models.Model):
    TYPE_CHOICES = [
        ("users", "Osoby"),
        ("systems", "Systemy"),
        ("system_roles", "Role systemowe"),
        ("entitlements", "Uprawnienia (ewidencja)"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    import_type = models.CharField(max_length=30, choices=TYPE_CHOICES)
    filename = models.CharField(max_length=255)
    dry_run = models.BooleanField(default=True)
    total_rows = models.PositiveIntegerField(default=0)
    valid_rows = models.PositiveIntegerField(default=0)
    created_count = models.PositiveIntegerField(default=0)
    updated_count = models.PositiveIntegerField(default=0)
    error_count = models.PositiveIntegerField(default=0)
    errors = models.JSONField(default=list, blank=True)
    imported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.SET_NULL,
        related_name="import_jobs",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Zadanie importu danych"
        verbose_name_plural = "Zadania importu danych"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.import_type} ({self.filename}) – {'dry-run' if self.dry_run else 'commit'}"
