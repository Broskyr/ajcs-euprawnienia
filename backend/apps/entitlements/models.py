import uuid
from django.conf import settings
from django.db import models


class Entitlement(models.Model):
    STATUS_ACTIVE = "ACTIVE"
    STATUS_EXPIRING = "EXPIRING"
    STATUS_EXPIRED_NOT_REVOKED = "EXPIRED_NOT_REVOKED"
    STATUS_TO_VERIFY = "TO_VERIFY"
    STATUS_PENDING_REVOCATION = "PENDING_REVOCATION"
    STATUS_REVOKED = "REVOKED"

    STATUS_CHOICES = [
        (STATUS_ACTIVE, "Aktywne"),
        (STATUS_EXPIRING, "Wygasające"),
        (STATUS_EXPIRED_NOT_REVOKED, "Wygasłe – nieodebrane"),
        (STATUS_TO_VERIFY, "Do weryfikacji"),
        (STATUS_PENDING_REVOCATION, "Oczekujące na odebranie"),
        (STATUS_REVOKED, "Odebrane"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="entitlements",
    )
    system = models.ForeignKey(
        "systems.SystemCatalog",
        on_delete=models.PROTECT,
        related_name="entitlements",
    )
    system_role = models.ForeignKey(
        "systems.SystemRole",
        on_delete=models.PROTECT,
        related_name="entitlements",
    )
    account_identifier = models.CharField(max_length=150, blank=True)
    status = models.CharField(
        max_length=30, choices=STATUS_CHOICES, default=STATUS_ACTIVE, db_index=True
    )
    granted_at = models.DateField()
    valid_until = models.DateField(null=True, blank=True)
    grant_basis = models.TextField(blank=True)
    source_request_item = models.ForeignKey(
        "requests_workflow.RequestItem",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="resulting_entitlements",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="entitlements_approved",
    )
    fulfilled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="entitlements_fulfilled",
    )
    last_reviewed_at = models.DateField(null=True, blank=True)
    next_review_at = models.DateField(null=True, blank=True)
    revoked_at = models.DateField(null=True, blank=True)
    revoke_basis = models.TextField(blank=True)
    needs_verification = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Wpis ewidencji uprawnień"
        verbose_name_plural = "Ewidencja uprawnień"
        ordering = ["-granted_at", "user__last_name", "system__name"]
        indexes = [
            models.Index(fields=["user", "system", "status"]),
            models.Index(fields=["valid_until"]),
            models.Index(fields=["next_review_at"]),
        ]

    def __str__(self):
        return f"{self.user} – {self.system.name} / {self.system_role.name} ({self.status})"


class EntitlementHistory(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    entitlement = models.ForeignKey(
        Entitlement, on_delete=models.PROTECT, related_name="history"
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.SET_NULL,
        related_name="entitlement_history_events",
    )
    event_type = models.CharField(max_length=50)
    previous_state = models.JSONField(default=dict, blank=True)
    new_state = models.JSONField(default=dict, blank=True)
    reason = models.TextField(blank=True)
    request_item = models.ForeignKey(
        "requests_workflow.RequestItem",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Historia uprawnienia"
        verbose_name_plural = "Historia uprawnień"
        ordering = ["-created_at"]
