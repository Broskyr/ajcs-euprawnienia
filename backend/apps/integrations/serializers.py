from rest_framework import serializers
from .models import ADGroupMapping, ImportJob, SyncHistory


class SyncHistorySerializer(serializers.ModelSerializer):
    triggered_by_name = serializers.SerializerMethodField()
    source_display = serializers.CharField(source="get_source_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = SyncHistory
        fields = [
            "id",
            "source",
            "source_display",
            "sync_mode",
            "status",
            "status_display",
            "triggered_by",
            "triggered_by_name",
            "created_count",
            "updated_count",
            "disabled_count",
            "error_count",
            "summary",
            "error_message",
            "started_at",
            "finished_at",
        ]

    def get_triggered_by_name(self, obj):
        return obj.triggered_by.get_full_display_name() if obj.triggered_by else "Harmonogram"


class ADGroupMappingSerializer(serializers.ModelSerializer):
    role_code = serializers.CharField(source="role.code", read_only=True)
    role_name = serializers.CharField(source="role.name", read_only=True)
    org_unit_short = serializers.CharField(source="org_unit.short_name", read_only=True, default=None)
    system_name = serializers.CharField(source="system.name", read_only=True, default=None)

    class Meta:
        model = ADGroupMapping
        fields = [
            "id",
            "ad_group_dn",
            "role",
            "role_code",
            "role_name",
            "org_unit",
            "org_unit_short",
            "system",
            "system_name",
            "is_active",
            "created_at",
        ]


class ImportJobSerializer(serializers.ModelSerializer):
    imported_by_name = serializers.SerializerMethodField()
    import_type_display = serializers.CharField(source="get_import_type_display", read_only=True)

    class Meta:
        model = ImportJob
        fields = [
            "id",
            "import_type",
            "import_type_display",
            "filename",
            "dry_run",
            "total_rows",
            "valid_rows",
            "created_count",
            "updated_count",
            "error_count",
            "errors",
            "imported_by",
            "imported_by_name",
            "created_at",
        ]

    def get_imported_by_name(self, obj):
        return obj.imported_by.get_full_display_name() if obj.imported_by else "—"
