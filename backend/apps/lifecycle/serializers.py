from rest_framework import serializers
from .models import AccessReview, JobProfile, JobProfileItem, ReviewDecision, Substitution


class JobProfileItemSerializer(serializers.ModelSerializer):
    system_name = serializers.CharField(source="system.name", read_only=True)
    system_code = serializers.CharField(source="system.code", read_only=True)
    system_role_name = serializers.CharField(source="system_role.name", read_only=True)
    is_privileged = serializers.BooleanField(source="system_role.is_privileged", read_only=True)

    class Meta:
        model = JobProfileItem
        fields = ["id", "profile", "system", "system_code", "system_name", "system_role", "system_role_name", "is_privileged"]


class JobProfileSerializer(serializers.ModelSerializer):
    items = JobProfileItemSerializer(many=True, read_only=True)

    class Meta:
        model = JobProfile
        fields = ["id", "name", "description", "is_active", "items", "created_at", "updated_at"]


class SubstitutionSerializer(serializers.ModelSerializer):
    principal_name = serializers.SerializerMethodField()
    deputy_name = serializers.SerializerMethodField()
    scope_type_display = serializers.CharField(source="get_scope_type_display", read_only=True)
    org_unit_short = serializers.CharField(source="org_unit.short_name", read_only=True, default=None)
    system_name = serializers.CharField(source="system.name", read_only=True, default=None)

    class Meta:
        model = Substitution
        fields = [
            "id",
            "principal",
            "principal_name",
            "deputy",
            "deputy_name",
            "scope_type",
            "scope_type_display",
            "org_unit",
            "org_unit_short",
            "system",
            "system_name",
            "start_date",
            "end_date",
            "reason",
            "is_active",
            "created_at",
        ]

    def get_principal_name(self, obj):
        return obj.principal.get_full_display_name()

    def get_deputy_name(self, obj):
        return obj.deputy.get_full_display_name()


class ReviewDecisionSerializer(serializers.ModelSerializer):
    actor_name = serializers.SerializerMethodField()
    decision_display = serializers.CharField(source="get_decision_display", read_only=True)
    user_display_name = serializers.SerializerMethodField()
    system_role_name = serializers.CharField(source="entitlement.system_role.name", read_only=True)

    class Meta:
        model = ReviewDecision
        fields = [
            "id",
            "review",
            "entitlement",
            "user_display_name",
            "system_role_name",
            "actor",
            "actor_name",
            "decision",
            "decision_display",
            "comment",
            "linked_request_number",
            "created_at",
        ]

    def get_actor_name(self, obj):
        return obj.actor.get_full_display_name() if obj.actor else "System"

    def get_user_display_name(self, obj):
        return obj.entitlement.user.get_full_display_name()


class AccessReviewSerializer(serializers.ModelSerializer):
    system_name = serializers.CharField(source="system.name", read_only=True)
    system_code = serializers.CharField(source="system.code", read_only=True)
    owner_name = serializers.SerializerMethodField()
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    decisions = ReviewDecisionSerializer(many=True, read_only=True)
    total_entitlements = serializers.SerializerMethodField()
    decided_count = serializers.SerializerMethodField()

    class Meta:
        model = AccessReview
        fields = [
            "id",
            "system",
            "system_code",
            "system_name",
            "owner",
            "owner_name",
            "title",
            "due_date",
            "status",
            "status_display",
            "total_entitlements",
            "decided_count",
            "decisions",
            "created_at",
            "completed_at",
        ]

    def get_owner_name(self, obj):
        return obj.owner.get_full_display_name() if obj.owner else None

    def get_total_entitlements(self, obj):
        return obj.system.entitlements.exclude(status="REVOKED").count()

    def get_decided_count(self, obj):
        return obj.decisions.count()
