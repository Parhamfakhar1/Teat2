from rest_framework import serializers
from apps.users.models import User, Interest
from django.utils import timezone
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from apps.users.models import City, Province


class EmailRegistrationSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(min_length=8, write_only=True, style={'input_type': 'password'})

    def validate_email(self, value):
        return value.strip().lower()

    def validate(self, attrs):
        candidate = User(email=attrs['email'])
        try:
            validate_password(attrs['password'], user=candidate)
        except ValidationError as exc:
            raise serializers.ValidationError({'password': list(exc.messages)})
        return attrs


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True, style={'input_type': 'password'})
    new_password = serializers.CharField(min_length=8, write_only=True, style={'input_type': 'password'})

    def validate(self, attrs):
        user = self.context['request'].user
        if not user.check_password(attrs['current_password']):
            raise serializers.ValidationError({'current_password': "The current password is incorrect."})
        if user.check_password(attrs['new_password']):
            raise serializers.ValidationError({'new_password': "The new password must be different from the current password."})
        try:
            validate_password(attrs['new_password'], user=user)
        except ValidationError as exc:
            raise serializers.ValidationError({'new_password': list(exc.messages)})
        return attrs


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()


class PasswordResetConfirmSerializer(serializers.Serializer):
    email = serializers.EmailField()
    token = serializers.CharField(max_length=128)
    new_password = serializers.CharField(min_length=8, write_only=True, style={"input_type": "password"})

    def validate_email(self, value):
        return value.strip().lower()

    def validate(self, attrs):
        user = User.objects.filter(email__iexact=attrs["email"], is_active=True).first()
        try:
            validate_password(attrs["new_password"], user=user)
        except ValidationError as exc:
            raise serializers.ValidationError({"new_password": list(exc.messages)})
        return attrs


class ChangeEmailRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()

    def validate_email(self, value):
        return value.strip().lower()


class ChangeEmailConfirmSerializer(serializers.Serializer):
    email = serializers.EmailField()
    token = serializers.CharField(max_length=128)

    def validate_email(self, value):
        return value.strip().lower()


class ChangePhoneRequestSerializer(serializers.Serializer):
    phone_number = serializers.CharField(max_length=11)

    def validate_phone_number(self, value):
        try:
            User.validation_iran_phone_number(value)
        except ValidationError as exc:
            raise serializers.ValidationError(exc.messages)
        return value


class ChangePhoneConfirmSerializer(ChangePhoneRequestSerializer):
    code = serializers.RegexField(r"^\d{6}$")


class LogoutRequestSerializer(serializers.Serializer):
    refresh = serializers.CharField(help_text="Refresh token to blacklist")

class LogoutResponseSerializer(serializers.Serializer):
    message = serializers.CharField()



class UserSerializer(serializers.ModelSerializer):
    is_online = serializers.BooleanField(read_only=True)
    interests = serializers.PrimaryKeyRelatedField(
        queryset=Interest.objects.all(),
        many=True,
        required=False
    )
    city = serializers.PrimaryKeyRelatedField(read_only=True)
    province = serializers.PrimaryKeyRelatedField(read_only=True)
    city_id = serializers.PrimaryKeyRelatedField(source="city", queryset=City.objects.all(), required=False, allow_null=True)
    province_id = serializers.PrimaryKeyRelatedField(source="province", queryset=Province.objects.all(), required=False, allow_null=True)

    class Meta:
        model = User
        fields = [
            'id', 'email', 'phone_number', 'phone_verified', 'first_name', 'last_name',
            'date_of_birth', 'profile_picture', 'age', 'gender', 'city', 'province', 'city_id', 'province_id', 'bio',
            'interests', 'is_active', 'date_joined', 'is_online', 'last_seen_at'
        ]
        read_only_fields = [
            'id', 'email', 'phone_number', 'phone_verified', 'date_joined',
            'is_active', 'age', 'is_online', 'last_seen_at',
        ]

    def to_internal_value(self, data):
        data = data.copy()
        for legacy_field, id_field in (("city", "city_id"), ("province", "province_id")):
            if legacy_field in data:
                if id_field in data:
                    raise serializers.ValidationError({id_field: "Provide this location field only once."})
                data[id_field] = data.pop(legacy_field)
        credential_fields = {'email', 'phone_number', 'phone_verified', 'password', 'is_verified', 'identity_video'}
        attempted_changes = credential_fields.intersection(data.keys())
        if attempted_changes:
            field = sorted(attempted_changes)[0]
            raise serializers.ValidationError({field: "Account credentials can only be changed through a verification flow."})
        return super().to_internal_value(data)

    def validate_date_of_birth(self, value):
        if value and value > timezone.localdate():
            raise serializers.ValidationError("Date of birth cannot be in the future.")
        return value

    def validate(self, attrs):
        city = attrs.get("city", getattr(self.instance, "city", None))
        province = attrs.get("province", getattr(self.instance, "province", None))
        if city and province and city.province_id != province.pk:
            raise serializers.ValidationError({"city_id": "The selected city does not belong to the selected province."})
        if city and "province" not in attrs:
            attrs["province"] = city.province
        return attrs

    def create(self, validated_data):
        raise NotImplementedError("Use the dedicated registration endpoint to create an account.")

    def update(self, instance, validated_data):
        interests = validated_data.pop('interests', None)
        profile_picture_changed = "profile_picture" in validated_data
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        with transaction.atomic():
            instance.save()
            if interests is not None:
                instance.interests.set(interests)
            if profile_picture_changed:
                from apps.users.models import ProfilePhoto
                ProfilePhoto.objects.filter(user=instance, is_primary=True).update(is_primary=False)
                if instance.profile_picture:
                    photo, _ = ProfilePhoto.objects.get_or_create(
                        user=instance,
                        image=instance.profile_picture.name,
                        defaults={"is_primary": True},
                    )
                    if not photo.is_primary:
                        photo.is_primary = True
                        photo.save(update_fields=["is_primary"])
        return instance
