import uuid
from django.conf import settings
from django.db import models


class AuditEvent(models.Model):
    RESULT_CHOICES = [
        ("SUCCESS", "Sukces"),
        ("FAILURE", "Błąd"),
        ("DENIED", "Odmowa dostępu"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="audit_events",
    )
    actor_username = models.CharField(max_length=150, blank=True)
    action = models.CharField(max_length=100, db_index=True)
    object_type = models.CharField(max_length=100, blank=True, db_index=True)
    object_id = models.CharField(max_length=128, blank=True, db_index=True)
    result = models.CharField(max_length=20, choices=RESULT_CHOICES, default="SUCCESS")
    correlation_id = models.CharField(max_length=100, blank=True, db_index=True)
    ip_address = models.CharField(max_length=64, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    prev_hash = models.CharField(max_length=64, blank=True)
    entry_hash = models.CharField(max_length=64, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "Zdarzenie audytowe"
        verbose_name_plural = "Dziennik audytowy"
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["action", "-created_at"]),
            models.Index(fields=["object_type", "object_id"]),
        ]

    def __str__(self):
        return f"[{self.created_at}] {self.action} ({self.result}) by {self.actor_username}"

    def delete(self, *args, **kwargs):
        raise ValueError("Zdarzenia audytowe są nieusuwalne (append-only).")
