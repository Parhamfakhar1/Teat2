from rest_framework import serializers
from drf_spectacular.utils import extend_schema_field

from apps.users.models import ProfilePhoto


class ProfilePhotoSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()

    class Meta:
        model = ProfilePhoto
        fields = ["id", "url", "is_primary", "created_at"]
        read_only_fields = fields

    @extend_schema_field(serializers.URLField(allow_null=True))
    def get_url(self, obj):
        return obj.image.url if obj.image else None


class ProfilePhotoUploadSerializer(serializers.Serializer):
    image = serializers.ImageField(write_only=True)

    def validate_image(self, value):
        max_size = getattr(__import__("django.conf", fromlist=["settings"]).settings, "MAX_PROFILE_PHOTO_SIZE", 10 * 1024 * 1024)
        if value.size > max_size:
            raise serializers.ValidationError(f"Image must be no larger than {max_size} bytes.")
        return value


class ProfilePhotosResponseSerializer(serializers.Serializer):
    message = serializers.CharField()
    data = ProfilePhotoSerializer(many=True)


class ProfilePhotoActionResponseSerializer(serializers.Serializer):
    message = serializers.CharField()
    data = ProfilePhotoSerializer(required=False)
