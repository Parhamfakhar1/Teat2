from rest_framework import serializers

from apps.utils.upload_validation import validate_identity_video
from apps.users.models import User


class IdentityVideoUploadSerializer(serializers.Serializer):
    video = serializers.FileField(write_only=True)

    def validate_video(self, value):
        try:
            validate_identity_video(value)
        except ValueError as exc:
            raise serializers.ValidationError(str(exc))
        return value


class IdentityVerificationStatusSerializer(serializers.ModelSerializer):
    status = serializers.ChoiceField(source="identity_verification_status", choices=User.IdentityVerificationStatus.choices, required=False)
    reason = serializers.CharField(source="identity_verification_reason", required=False, allow_blank=True)
    submitted_at = serializers.DateTimeField(source="identity_verification_submitted_at", read_only=True, allow_null=True)
    is_verified = serializers.BooleanField(required=False)

    class Meta:
        model = User
        fields = ["status", "reason", "submitted_at", "is_verified"]
        read_only_fields = ["submitted_at"]

    def to_internal_value(self, data):
        extra_fields = set(data.keys()) - {"status", "reason", "is_verified"}
        if extra_fields:
            raise serializers.ValidationError({field: "Unexpected field." for field in extra_fields})
        return super().to_internal_value(data)

    def update(self, instance, validated_data):
        status_value = validated_data.get("identity_verification_status")
        if status_value:
            instance.is_verified = status_value == User.IdentityVerificationStatus.APPROVED
        elif "is_verified" in validated_data:
            instance.is_verified = validated_data["is_verified"]
            instance.identity_verification_status = (
                User.IdentityVerificationStatus.APPROVED
                if instance.is_verified
                else User.IdentityVerificationStatus.REJECTED
            )
        return super().update(instance, validated_data)


class IdentityVerificationReadSerializer(serializers.ModelSerializer):
    status = serializers.CharField(source="identity_verification_status", read_only=True)
    reason = serializers.CharField(source="identity_verification_reason", read_only=True)
    submitted_at = serializers.DateTimeField(source="identity_verification_submitted_at", read_only=True, allow_null=True)
    is_verified = serializers.BooleanField(read_only=True)

    class Meta:
        model = User
        fields = ["status", "reason", "submitted_at", "is_verified"]
