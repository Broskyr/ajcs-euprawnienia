from rest_framework import serializers
from apps.documents.serializers import DocumentSerializer
from .models import AccessRequest, Decision, Fulfillment, RequestItem, RequestVersion


class DecisionSerializer(serializers.ModelSerializer):
    decision_display = serializers.CharField(source="get_decision_display", read_only=True)

    class Meta:
        model = Decision
        fields = [
            "id",
            "version_number",
            "actor",
            "actor_name",
            "actor_role",
            "acting_for",
            "decision",
            "decision_display",
            "justification",
            "status_before",
            "status_after",
            "created_at",
        ]


class FulfillmentSerializer(serializers.ModelSerializer):
    action_display = serializers.CharField(source="get_action_display", read_only=True)
    admin_name = serializers.SerializerMethodField()

    class Meta:
        model = Fulfillment
        fields = [
            "id",
            "admin",
            "admin_name",
            "action",
            "action_display",
            "account_identifier",
            "technical_notes",
            "status_before",
            "status_after",
            "created_at",
        ]

    def get_admin_name(self, obj):
        return obj.admin.get_full_display_name() if obj.admin else "—"


class RequestItemSerializer(serializers.ModelSerializer):
    system_name = serializers.CharField(source="system.name", read_only=True)
    system_code = serializers.CharField(source="system.code", read_only=True)
    system_role_name = serializers.CharField(source="system_role.name", read_only=True)
    is_privileged = serializers.BooleanField(source="system_role.is_privileged", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    operation_type_display = serializers.CharField(source="get_operation_type_display", read_only=True)
    approver_name = serializers.SerializerMethodField()
    assigned_admin_name = serializers.SerializerMethodField()
    decisions = DecisionSerializer(many=True, read_only=True)
    fulfillments = FulfillmentSerializer(many=True, read_only=True)
    request_number = serializers.CharField(source="request.request_number", read_only=True)
    subject_user_name = serializers.SerializerMethodField()
    org_unit_short = serializers.CharField(source="request.org_unit.short_name", read_only=True)

    class Meta:
        model = RequestItem
        fields = [
            "id",
            "request",
            "request_number",
            "subject_user_name",
            "org_unit_short",
            "version_number",
            "system",
            "system_code",
            "system_name",
            "system_role",
            "system_role_name",
            "is_privileged",
            "operation_type",
            "operation_type_display",
            "status",
            "status_display",
            "valid_from",
            "valid_until",
            "account_identifier",
            "item_notes",
            "technical_notes",
            "approver",
            "approver_name",
            "assigned_admin",
            "assigned_admin_name",
            "approved_at",
            "fulfilled_at",
            "row_version",
            "decisions",
            "fulfillments",
            "created_at",
            "updated_at",
        ]

    def get_approver_name(self, obj):
        return obj.approver.get_full_display_name() if obj.approver else None

    def get_assigned_admin_name(self, obj):
        return obj.assigned_admin.get_full_display_name() if obj.assigned_admin else None

    def get_subject_user_name(self, obj):
        return obj.request.subject_user.get_full_display_name()


class RequestVersionSerializer(serializers.ModelSerializer):
    created_by_name = serializers.SerializerMethodField()

    class Meta:
        model = RequestVersion
        fields = ["id", "version_number", "snapshot", "created_by", "created_by_name", "change_reason", "created_at"]

    def get_created_by_name(self, obj):
        return obj.created_by.get_full_display_name() if obj.created_by else "System"


class AccessRequestListSerializer(serializers.ModelSerializer):
    requester_name = serializers.SerializerMethodField()
    subject_user_name = serializers.SerializerMethodField()
    org_unit_name = serializers.CharField(source="org_unit.name", read_only=True)
    org_unit_short = serializers.CharField(source="org_unit.short_name", read_only=True)
    request_type_display = serializers.CharField(source="get_request_type_display", read_only=True)
    aggregate_status_display = serializers.CharField(source="get_aggregate_status_display", read_only=True)
    items_count = serializers.SerializerMethodField()
    documents_count = serializers.SerializerMethodField()

    class Meta:
        model = AccessRequest
        fields = [
            "id",
            "request_number",
            "request_type",
            "request_type_display",
            "aggregate_status",
            "aggregate_status_display",
            "current_version",
            "requester",
            "requester_name",
            "subject_user",
            "subject_user_name",
            "org_unit",
            "org_unit_name",
            "org_unit_short",
            "subject_position",
            "items_count",
            "documents_count",
            "created_at",
            "submitted_at",
            "completed_at",
            "updated_at",
        ]

    def get_requester_name(self, obj):
        return obj.requester.get_full_display_name()

    def get_subject_user_name(self, obj):
        return obj.subject_user.get_full_display_name()

    def get_items_count(self, obj):
        return obj.items.count()

    def get_documents_count(self, obj):
        return obj.documents.count()


class AccessRequestDetailSerializer(AccessRequestListSerializer):
    items = RequestItemSerializer(many=True, read_only=True)
    versions = RequestVersionSerializer(many=True, read_only=True)
    documents = DocumentSerializer(many=True, read_only=True)

    class Meta(AccessRequestListSerializer.Meta):
        fields = AccessRequestListSerializer.Meta.fields + [
            "justification",
            "notes",
            "items",
            "versions",
            "documents",
        ]


class RequestItemCreateInputSerializer(serializers.Serializer):
    system = serializers.UUIDField()
    system_role = serializers.UUIDField()
    operation_type = serializers.ChoiceField(
        choices=AccessRequest.REQUEST_TYPE_CHOICES, required=False
    )
    valid_from = serializers.DateField(required=False, allow_null=True)
    valid_until = serializers.DateField(required=False, allow_null=True)
    account_identifier = serializers.CharField(max_length=150, required=False, allow_blank=True)
    item_notes = serializers.CharField(required=False, allow_blank=True)


class AccessRequestCreateSerializer(serializers.Serializer):
    subject_user = serializers.UUIDField()
    request_type = serializers.ChoiceField(
        choices=AccessRequest.REQUEST_TYPE_CHOICES, default=AccessRequest.TYPE_GRANT
    )
    justification = serializers.CharField(allow_blank=True, required=False)
    notes = serializers.CharField(allow_blank=True, required=False)
    submit_immediately = serializers.BooleanField(default=True)
    items = RequestItemCreateInputSerializer(many=True, min_length=1)


class DecisionInputSerializer(serializers.Serializer):
    justification = serializers.CharField(required=False, allow_blank=True)


class FulfillmentInputSerializer(serializers.Serializer):
    account_identifier = serializers.CharField(max_length=150, required=False, allow_blank=True)
    technical_notes = serializers.CharField(required=False, allow_blank=True)


class ReviseRequestInputSerializer(serializers.Serializer):
    justification = serializers.CharField(required=False, allow_blank=True)
    notes = serializers.CharField(required=False, allow_blank=True)
    change_reason = serializers.CharField(max_length=300, required=False, allow_blank=True)
    items = RequestItemCreateInputSerializer(many=True, min_length=1)
