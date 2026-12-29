import uuid
from django.conf import settings
from django.db import models


class Document(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    request = models.ForeignKey(
        "requests_workflow.AccessRequest",
        on_delete=models.PROTECT,
        related_name="documents",
    )
    version_number = models.PositiveIntegerField(default=1)
    document_number = models.CharField(max_length=80, unique=True)
    file_path = models.CharField(max_length=500)
    file_size = models.PositiveIntegerField(default=0)
    sha256_hash = models.CharField(max_length=64)
    verification_token = models.UUIDField(default=uuid.uuid4, unique=True, db_index=True)
    generated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="generated_documents",
    )
    generated_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Dokument PDF"
        verbose_name_plural = "Dokumenty PDF"
        ordering = ["-generated_at"]

    def __str__(self):
        return f"{self.document_number} (SHA-256: {self.sha256_hash[:12]}...)"
