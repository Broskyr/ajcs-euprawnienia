import uuid
from django.conf import settings
from django.db import models


class SystemCatalog(models.Model):
    CRITICALITY_CHOICES = [
        ("LOW", "Niska"),
        ("MEDIUM", "Średnia"),
        ("HIGH", "Wysoka"),
        ("CRITICAL", "Krytyczna"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=50, unique=True)
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=100, default="System operacyjny / służbowy")
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="owned_systems",
    )
    administrators = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        blank=True,
        related_name="administered_systems",
    )
    criticality = models.CharField(
        max_length=20, choices=CRITICALITY_CHOICES, default="MEDIUM"
    )
    approval_rules = models.TextField(
        blank=True,
        default="Wymagana akceptacja właściciela systemu przed realizacją przez administratora.",
    )
    review_frequency_days = models.PositiveIntegerField(default=180)
    allows_temporary_access = models.BooleanField(default=True)
    max_temporary_days = models.PositiveIntegerField(default=365)
    requires_justification = models.BooleanField(default=True)
    security_requirements = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "System informatyczny"
        verbose_name_plural = "Katalog systemów informatycznych"
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.code})"


class SystemRole(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    system = models.ForeignKey(
        SystemCatalog, on_delete=models.CASCADE, related_name="roles"
    )
    code = models.CharField(max_length=80)
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    is_privileged = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Rola systemowa"
        verbose_name_plural = "Role systemowe"
        ordering = ["system__name", "name"]
        constraints = [
            models.UniqueConstraint(fields=["system", "code"], name="unique_system_role_code")
        ]

    def __str__(self):
        return f"{self.system.name} – {self.name}"
