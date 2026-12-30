from rest_framework import serializers
from .models import SystemCatalog, SystemRole


class SystemRoleSerializer(serializers.ModelSerializer):
    system_name = serializers.CharField(source="system.name", read_only=True)

    class Meta:
        model = SystemRole
        fields = [
            "id",
            "system",
            "system_name",
            "code",
            "name",
            "description",
            "is_privileged",
            "is_active",
        ]


class SystemCatalogSerializer(serializers.ModelSerializer):
    owner_name = serializers.SerializerMethodField()
    administrators_names = serializers.SerializerMethodField()
    roles = SystemRoleSerializer(many=True, read_only=True)
    active_entitlements_count = serializers.SerializerMethodField()

    class Meta:
        model = SystemCatalog
        fields = [
            "id",
            "code",
            "name",
            "description",
            "category",
            "owner",
            "owner_name",
            "administrators",
            "administrators_names",
            "criticality",
            "approval_rules",
            "review_frequency_days",
            "allows_temporary_access",
            "max_temporary_days",
            "requires_justification",
            "security_requirements",
            "is_active",
            "roles",
            "active_entitlements_count",
            "created_at",
            "updated_at",
        ]

    def get_owner_name(self, obj):
        return obj.owner.get_full_display_name() if obj.owner else None

    def get_administrators_names(self, obj):
        return [a.get_full_display_name() for a in obj.administrators.all()]

    def get_active_entitlements_count(self, obj):
        return obj.entitlements.exclude(status="REVOKED").count()
