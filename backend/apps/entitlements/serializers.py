from rest_framework import serializers
from .models import Entitlement, EntitlementHistory


class EntitlementHistorySerializer(serializers.ModelSerializer):
    actor_name = serializers.SerializerMethodField()

    class Meta:
        model = EntitlementHistory
        fields = [
            "id",
            "actor",
            "actor_name",
            "event_type",
            "previous_state",
            "new_state",
            "reason",
            "request_item",
            "created_at",
        ]

    def get_actor_name(self, obj):
        return obj.actor.get_full_display_name() if obj.actor else "System"


class EntitlementSerializer(serializers.ModelSerializer):
    user_display_name = serializers.SerializerMethodField()
    user_username = serializers.CharField(source="user.username", read_only=True)
    user_is_active = serializers.BooleanField(source="user.is_active", read_only=True)
    org_unit_name = serializers.CharField(source="user.org_unit.name", read_only=True, default=None)
    org_unit_short = serializers.CharField(source="user.org_unit.short_name", read_only=True, default=None)
    system_name = serializers.CharField(source="system.name", read_only=True)
    system_code = serializers.CharField(source="system.code", read_only=True)
    system_role_name = serializers.CharField(source="system_role.name", read_only=True)
    is_privileged = serializers.BooleanField(source="system_role.is_privileged", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    approved_by_name = serializers.SerializerMethodField()
    fulfilled_by_name = serializers.SerializerMethodField()
    request_number = serializers.CharField(
        source="source_request_item.request.request_number", read_only=True, default=None
    )
    history = EntitlementHistorySerializer(many=True, read_only=True)

    class Meta:
        model = Entitlement
        fields = [
            "id",
            "user",
            "user_username",
            "user_display_name",
            "user_is_active",
            "org_unit_name",
            "org_unit_short",
            "system",
            "system_code",
            "system_name",
            "system_role",
            "system_role_name",
            "is_privileged",
            "account_identifier",
            "status",
            "status_display",
            "granted_at",
            "valid_until",
            "grant_basis",
            "source_request_item",
            "request_number",
            "approved_by",
            "approved_by_name",
            "fulfilled_by",
            "fulfilled_by_name",
            "last_reviewed_at",
            "next_review_at",
            "revoked_at",
            "revoke_basis",
            "needs_verification",
            "history",
            "created_at",
            "updated_at",
        ]

    def get_user_display_name(self, obj):
        return obj.user.get_full_display_name()

    def get_approved_by_name(self, obj):
        return obj.approved_by.get_full_display_name() if obj.approved_by else None

    def get_fulfilled_by_name(self, obj):
        return obj.fulfilled_by.get_full_display_name() if obj.fulfilled_by else None
