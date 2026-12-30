import uuid
from django.conf import settings
from django.db import models


class JobProfile(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=150, unique=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Profil stanowiskowy"
        verbose_name_plural = "Profile stanowiskowe"
        ordering = ["name"]

    def __str__(self):
        return self.name


class JobProfileItem(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    profile = models.ForeignKey(
        JobProfile, on_delete=models.CASCADE, related_name="items"
    )
    system = models.ForeignKey(
        "systems.SystemCatalog", on_delete=models.CASCADE, related_name="profile_items"
    )
    system_role = models.ForeignKey(
        "systems.SystemRole", on_delete=models.CASCADE, related_name="profile_items"
    )

    class Meta:
        verbose_name = "Pozycja profilu stanowiskowego"
        verbose_name_plural = "Pozycje profili stanowiskowych"
        constraints = [
            models.UniqueConstraint(
                fields=["profile", "system", "system_role"],
                name="unique_job_profile_system_role",
            )
        ]

    def __str__(self):
        return f"{self.profile.name}: {self.system.name} / {self.system_role.name}"


class Substitution(models.Model):
    SCOPE_CHOICES = [
        ("ORG_MANAGER", "Kierownik komórki organizacyjnej"),
        ("SYSTEM_OWNER", "Właściciel systemu"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    principal = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="substitutions_given",
    )
    deputy = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="substitutions_received",
    )
    scope_type = models.CharField(max_length=30, choices=SCOPE_CHOICES)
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
    start_date = models.DateField()
    end_date = models.DateField()
    reason = models.CharField(max_length=300, blank=True)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="created_substitutions",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Zastępstwo"
        verbose_name_plural = "Zastępstwa"
        ordering = ["-start_date"]

    def __str__(self):
        return f"{self.deputy} zastępuje {self.principal} ({self.start_date} – {self.end_date})"


class AccessReview(models.Model):
    STATUS_CHOICES = [
        ("OPEN", "Otwarty"),
        ("COMPLETED", "Zakończony"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    system = models.ForeignKey(
        "systems.SystemCatalog", on_delete=models.CASCADE, related_name="access_reviews"
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.SET_NULL,
        related_name="owned_reviews",
    )
    title = models.CharField(max_length=200, blank=True)
    due_date = models.DateField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="OPEN")
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Przegląd uprawnień"
        verbose_name_plural = "Przeglądy uprawnień"
        ordering = ["-created_at"]

    def __str__(self):
        return self.title or f"Przegląd {self.system.name} (do {self.due_date})"


class ReviewDecision(models.Model):
    DECISION_CHOICES = [
        ("CONFIRM", "Potwierdź zasadność dostępu"),
        ("REVOKE", "Skieruj do odebrania"),
        ("MODIFY", "Skieruj do modyfikacji"),
        ("EXTRA_VERIFY", "Skieruj do dodatkowej weryfikacji"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    review = models.ForeignKey(
        AccessReview, on_delete=models.CASCADE, related_name="decisions"
    )
    entitlement = models.ForeignKey(
        "entitlements.Entitlement",
        on_delete=models.PROTECT,
        related_name="review_decisions",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.SET_NULL,
        related_name="performed_review_decisions",
    )
    decision = models.CharField(max_length=20, choices=DECISION_CHOICES)
    comment = models.TextField(blank=True)
    linked_request_number = models.CharField(max_length=40, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Decyzja przeglądowa"
        verbose_name_plural = "Decyzje przeglądowe"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["review", "entitlement"], name="unique_review_entitlement_decision"
            )
        ]
