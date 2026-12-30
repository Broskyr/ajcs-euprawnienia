from rest_framework import serializers
from .models import AuditEvent


class AuditEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditEvent
        fields = [
            "id",
            "actor",
            "actor_username",
            "action",
            "object_type",
            "object_id",
            "result",
            "correlation_id",
            "ip_address",
            "metadata",
            "prev_hash",
            "entry_hash",
            "created_at",
        ]
        read_only_fields = fields
