from rest_framework import serializers
from drf_spectacular.utils import extend_schema_field

from apps.users.models import UserSession


class UserSessionSerializer(serializers.ModelSerializer):
    current = serializers.SerializerMethodField()
    device = serializers.SerializerMethodField()
    last_active = serializers.DateTimeField(source="last_active_at", read_only=True)

    class Meta:
        model = UserSession
        fields = ["id", "device", "ip_address", "last_active", "created_at", "expires_at", "current"]
        read_only_fields = fields

    @extend_schema_field(serializers.BooleanField())
    def get_current(self, obj):
        request = self.context["request"]
        auth = request.auth or {}
        return str(auth.get("session_id")) == str(obj.pk)

    @extend_schema_field(serializers.CharField())
    def get_device(self, obj):
        return obj.device_name or "Unknown device"


class UserSessionsResponseSerializer(serializers.Serializer):
    message = serializers.CharField()
    data = UserSessionSerializer(many=True)


class SessionActionResponseSerializer(serializers.Serializer):
    message = serializers.CharField()
