from rest_framework import serializers

from apps.notification.models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    actor_id = serializers.IntegerField(read_only=True, allow_null=True)

    class Meta:
        model = Notification
        fields = [
            "id",
            "actor_id",
            "notification_type",
            "message",
            "is_read",
            "created_at",
        ]


class ReadUnreadNotificationsResponseSerializer(serializers.Serializer):
    message = serializers.CharField()
    count = serializers.IntegerField()
    data = NotificationSerializer(many=True)


class NotificationListQuerySerializer(serializers.Serializer):
    page = serializers.IntegerField(min_value=1, required=False, default=1)
    is_read = serializers.BooleanField(required=False)


class NotificationListResponseSerializer(serializers.Serializer):
    message = serializers.CharField()
    data = NotificationSerializer(many=True)
    count = serializers.IntegerField()
    page = serializers.IntegerField()
    total_pages = serializers.IntegerField()


class NotificationActionResponseSerializer(serializers.Serializer):
    message = serializers.CharField()
    data = NotificationSerializer(required=False)


class NotificationReadAllResponseSerializer(serializers.Serializer):
    message = serializers.CharField()
    updated_count = serializers.IntegerField()
