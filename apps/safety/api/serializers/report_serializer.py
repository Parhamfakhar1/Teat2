from rest_framework import serializers

from apps.safety.models import Report
from apps.users.models import User


class CreateReportSerializer(serializers.Serializer):
    reported_user_id = serializers.PrimaryKeyRelatedField(
        source="reported",
        queryset=User.objects.filter(is_active=True),
    )
    reason = serializers.ChoiceField(choices=Report.Reason.choices)
    description = serializers.CharField(required=False, allow_blank=True, max_length=2000)

    def validate_reported_user_id(self, value):
        if value.pk == self.context["request"].user.pk:
            raise serializers.ValidationError("You cannot report your own account.")
        return value


class ReportCreatedResponseSerializer(serializers.Serializer):
    message = serializers.CharField()
    report_id = serializers.IntegerField()
