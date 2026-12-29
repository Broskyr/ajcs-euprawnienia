from rest_framework import serializers
from .models import Role, RoleAssignment, User


class RoleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Role
        fields = ["id", "code", "name", "description"]


class RoleAssignmentSerializer(serializers.ModelSerializer):
    role_code = serializers.CharField(source="role.code", read_only=True)
    role_name = serializers.CharField(source="role.name", read_only=True)
    org_unit_name = serializers.CharField(source="org_unit.name", read_only=True, default=None)
    system_name = serializers.CharField(source="system.name", read_only=True, default=None)
    user_display_name = serializers.SerializerMethodField()

    class Meta:
        model = RoleAssignment
        fields = [
            "id",
            "user",
            "user_display_name",
            "role",
            "role_code",
            "role_name",
            "org_unit",
            "org_unit_name",
            "system",
            "system_name",
            "is_active",
            "assigned_at",
        ]

    def get_user_display_name(self, obj):
        return obj.user.get_full_display_name()


class UserSummarySerializer(serializers.ModelSerializer):
    full_display_name = serializers.SerializerMethodField()
    org_unit_name = serializers.CharField(source="org_unit.name", read_only=True, default=None)
    org_unit_short = serializers.CharField(source="org_unit.short_name", read_only=True, default=None)
    role_codes = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "display_name",
            "full_display_name",
            "position",
            "org_unit",
            "org_unit_name",
            "org_unit_short",
            "is_active",
            "is_emergency_admin",
            "is_ad_user",
            "is_demo_user",
            "role_codes",
            "last_login",
        ]

    def get_full_display_name(self, obj):
        return obj.get_full_display_name()

    def get_role_codes(self, obj):
        return sorted(obj.get_role_codes())


class UserMeSerializer(UserSummarySerializer):
    managed_org_unit_ids = serializers.SerializerMethodField()
    owned_system_ids = serializers.SerializerMethodField()
    administered_system_ids = serializers.SerializerMethodField()
    is_superadmin = serializers.SerializerMethodField()
    role_assignments = RoleAssignmentSerializer(many=True, read_only=True)

    class Meta(UserSummarySerializer.Meta):
        fields = UserSummarySerializer.Meta.fields + [
            "is_superadmin",
            "managed_org_unit_ids",
            "owned_system_ids",
            "administered_system_ids",
            "role_assignments",
        ]

    def get_is_superadmin(self, obj):
        return obj.is_superadmin()

    def get_managed_org_unit_ids(self, obj):
        return [str(x) for x in obj.managed_org_unit_ids()]

    def get_owned_system_ids(self, obj):
        return [str(x) for x in obj.owned_system_ids()]

    def get_administered_system_ids(self, obj):
        return [str(x) for x in obj.administered_system_ids()]


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(max_length=256, trim_whitespace=False)
