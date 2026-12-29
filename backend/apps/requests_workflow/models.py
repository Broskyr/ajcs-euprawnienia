import uuid
from django.conf import settings
from django.db import models
from .state_machine import (
    AGGREGATE_STATUS_CHOICES,
    ITEM_STATUS_CHOICES,
    STATUS_DRAFT,
)


class AccessRequest(models.Model):
    TYPE_GRANT = "GRANT"
    TYPE_MODIFY = "MODIFY"
    TYPE_REVOKE = "REVOKE"
    TYPE_EXTEND = "EXTEND"
    TYPE_BULK_REVOKE = "BULK_REVOKE"

    REQUEST_TYPE_CHOICES = [
        (TYPE_GRANT, "Nadanie uprawnień"),
        (TYPE_MODIFY, "Modyfikacja uprawnień"),
        (TYPE_REVOKE, "Odebranie uprawnień"),
        (TYPE_EXTEND, "Przedłużenie uprawnień czasowych"),
        (TYPE_BULK_REVOKE, "Zbiorcze odebranie uprawnień"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    request_number = models.CharField(max_length=40, unique=True, db_index=True)
    request_type = models.CharField(
        max_length=30, choices=REQUEST_TYPE_CHOICES, default=TYPE_GRANT
    )
    aggregate_status = models.CharField(
        max_length=30,
        choices=AGGREGATE_STATUS_CHOICES,
        default="DRAFT",
        db_index=True,
    )
    current_version = models.PositiveIntegerField(default=1)
    requester = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="submitted_requests",
    )
    subject_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="subject_requests",
    )
    org_unit = models.ForeignKey(
        "organization.OrganizationalUnit",
        on_delete=models.PROTECT,
        related_name="requests",
    )
    subject_position = models.CharField(max_length=200, blank=True)
    justification = models.TextField(blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Wniosek o uprawnienia"
        verbose_name_plural = "Wnioski o uprawnienia"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.request_number} ({self.get_aggregate_status_display()})"


class RequestVersion(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    request = models.ForeignKey(
        AccessRequest, on_delete=models.CASCADE, related_name="versions"
    )
    version_number = models.PositiveIntegerField()
    snapshot = models.JSONField(default=dict)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.SET_NULL,
        related_name="created_request_versions",
    )
    change_reason = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Wersja wniosku"
        verbose_name_plural = "Wersje wniosków"
        ordering = ["-version_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["request", "version_number"], name="unique_request_version"
            )
        ]


class RequestItem(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    request = models.ForeignKey(
        AccessRequest, on_delete=models.CASCADE, related_name="items"
    )
    version_number = models.PositiveIntegerField(default=1)
    system = models.ForeignKey(
        "systems.SystemCatalog",
        on_delete=models.PROTECT,
        related_name="request_items",
    )
    system_role = models.ForeignKey(
        "systems.SystemRole",
        on_delete=models.PROTECT,
        related_name="request_items",
    )
    operation_type = models.CharField(
        max_length=30,
        choices=AccessRequest.REQUEST_TYPE_CHOICES,
        default=AccessRequest.TYPE_GRANT,
    )
    status = models.CharField(
        max_length=30,
        choices=ITEM_STATUS_CHOICES,
        default=STATUS_DRAFT,
        db_index=True,
    )
    valid_from = models.DateField(null=True, blank=True)
    valid_until = models.DateField(null=True, blank=True)
    account_identifier = models.CharField(max_length=150, blank=True)
    item_notes = models.TextField(blank=True)
    technical_notes = models.TextField(blank=True)
    approver = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="approved_request_items",
    )
    assigned_admin = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="assigned_request_items",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    fulfilled_at = models.DateTimeField(null=True, blank=True)
    row_version = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Pozycja wniosku"
        verbose_name_plural = "Pozycje wniosków"
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["status", "system"]),
        ]

    def __str__(self):
        return f"{self.request.request_number} – {self.system.name} / {self.system_role.name}"


class Decision(models.Model):
    DECISION_CHOICES = [
        ("APPROVE", "Zatwierdzenie"),
        ("REJECT", "Odrzucenie"),
        ("RETURN", "Zwrot do poprawy"),
        ("CANCEL", "Anulowanie"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    request_item = models.ForeignKey(
        RequestItem, on_delete=models.PROTECT, related_name="decisions"
    )
    version_number = models.PositiveIntegerField()
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.SET_NULL,
        related_name="workflow_decisions",
    )
    actor_name = models.CharField(max_length=255)
    actor_role = models.CharField(max_length=100)
    acting_for = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="deputy_decisions",
    )
    decision = models.CharField(max_length=20, choices=DECISION_CHOICES)
    justification = models.TextField(blank=True)
    status_before = models.CharField(max_length=30)
    status_after = models.CharField(max_length=30)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Decyzja"
        verbose_name_plural = "Decyzje"
        ordering = ["-created_at"]


class Fulfillment(models.Model):
    ACTION_CHOICES = [
        ("START", "Przyjęcie do realizacji"),
        ("COMPLETE", "Potwierdzenie wykonania"),
        ("ISSUE", "Zgłoszenie problemu"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    request_item = models.ForeignKey(
        RequestItem, on_delete=models.PROTECT, related_name="fulfillments"
    )
    admin = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.SET_NULL,
        related_name="performed_fulfillments",
    )
    action = models.CharField(max_length=20, choices=ACTION_CHOICES)
    account_identifier = models.CharField(max_length=150, blank=True)
    technical_notes = models.TextField(blank=True)
    status_before = models.CharField(max_length=30)
    status_after = models.CharField(max_length=30)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Realizacja"
        verbose_name_plural = "Realizacje"
        ordering = ["-created_at"]
