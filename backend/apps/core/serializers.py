from rest_framework import serializers
from .models import AppSetting, Notification


class AppSettingSerializer(serializers.ModelSerializer):
    class Meta:
        model = AppSetting
        fields = ["key", "value", "description", "updated_at"]
        read_only_fields = ["key", "updated_at"]


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ["id", "event_type", "title", "message", "target_url", "is_read", "created_at"]
        read_only_fields = ["id", "event_type", "title", "message", "target_url", "created_at"]
