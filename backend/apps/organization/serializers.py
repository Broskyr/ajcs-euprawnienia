from rest_framework import serializers
from .models import OrganizationalUnit


class OrganizationalUnitSerializer(serializers.ModelSerializer):
    parent_name = serializers.CharField(source="parent.name", read_only=True, default=None)
    manager_name = serializers.SerializerMethodField()
    members_count = serializers.SerializerMethodField()
    deputies_names = serializers.SerializerMethodField()

    class Meta:
        model = OrganizationalUnit
        fields = [
            "id",
            "name",
            "short_name",
            "parent",
            "parent_name",
            "manager",
            "manager_name",
            "deputies",
            "deputies_names",
            "ad_ou_dn",
            "is_active",
            "members_count",
            "created_at",
            "updated_at",
        ]

    def get_manager_name(self, obj):
        return obj.manager.get_full_display_name() if obj.manager else None

    def get_members_count(self, obj):
        return obj.members.filter(is_active=True).count()

    def get_deputies_names(self, obj):
        return [u.get_full_display_name() for u in obj.deputies.all()]
