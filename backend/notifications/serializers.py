from rest_framework import serializers

from .models import ApplicationNotification


class NotificationSerializer(serializers.ModelSerializer):
    application = serializers.IntegerField(source="application_id", read_only=True)
    read = serializers.SerializerMethodField()

    class Meta:
        model = ApplicationNotification
        fields = ["id", "application", "event_key", "title", "message", "read", "read_at", "created_at"]
        read_only_fields = fields

    def get_read(self, notification) -> bool:
        return notification.read_at is not None


class NotificationFilterSerializer(serializers.Serializer):
    unread = serializers.BooleanField(required=False)
