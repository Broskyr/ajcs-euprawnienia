from rest_framework import serializers
from .models import Document


class DocumentSerializer(serializers.ModelSerializer):
    request_number = serializers.CharField(source="request.request_number", read_only=True)
    subject_name = serializers.SerializerMethodField()
    generated_by_name = serializers.SerializerMethodField()

    class Meta:
        model = Document
        fields = [
            "id",
            "request",
            "request_number",
            "subject_name",
            "version_number",
            "document_number",
            "file_size",
            "sha256_hash",
            "verification_token",
            "generated_by",
            "generated_by_name",
            "generated_at",
        ]
        read_only_fields = fields

    def get_subject_name(self, obj):
        return obj.request.subject_user.get_full_display_name()

    def get_generated_by_name(self, obj):
        return obj.generated_by.get_full_display_name() if obj.generated_by else "System"
