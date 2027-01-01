from django.contrib.auth import get_user_model
from rest_framework_simplejwt.exceptions import AuthenticationFailed, InvalidToken, TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer, TokenVerifySerializer
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.tokens import RefreshToken, UntypedToken
from rest_framework_simplejwt.utils import get_md5_hash_password
from django.utils import timezone

from apps.users.models import UserSession


class UserTokenRefreshSerializer(TokenRefreshSerializer):
    """Reject refresh tokens for inactive, deleted, or password-changed accounts."""

    def validate(self, attrs):
        try:
            refresh = RefreshToken(attrs['refresh'])
        except TokenError as exc:
            raise InvalidToken(str(exc))

        user_id = refresh.get(api_settings.USER_ID_CLAIM)
        if user_id is None:
            raise InvalidToken("The refresh token does not contain a user identifier.")

        user_model = get_user_model()
        try:
            user = user_model.objects.get(**{api_settings.USER_ID_FIELD: user_id})
        except (user_model.DoesNotExist, ValueError, TypeError) as exc:
            raise AuthenticationFailed("The account associated with this token no longer exists.", code="account_not_found") from exc

        if not user.is_active:
            raise AuthenticationFailed("This account is inactive. Sign in again after it has been reactivated.", code="account_inactive")

        if refresh.get("token_version") != user.token_version:
            raise AuthenticationFailed("This refresh token was revoked. Sign in again.", code="token_revoked")

        session_id = refresh.get("session_id")
        if not session_id:
            raise AuthenticationFailed("This refresh token has no active device session. Sign in again.", code="session_revoked")
        session = UserSession.objects.filter(
            pk=session_id,
            user=user,
            revoked_at__isnull=True,
            expires_at__gt=timezone.now(),
        ).first()
        if session is None:
            raise AuthenticationFailed("This device session is no longer active. Sign in again.", code="session_revoked")

        expected_hash = get_md5_hash_password(user.password)
        if refresh.get(api_settings.REVOKE_TOKEN_CLAIM) != expected_hash:
            raise AuthenticationFailed("This refresh token was revoked because the account password changed.", code="token_revoked")

        data = super().validate(attrs)
        try:
            rotated_refresh = RefreshToken(data["refresh"])
        except (KeyError, TokenError):
            rotated_refresh = refresh
        session.current_refresh_jti = rotated_refresh["jti"]
        session.expires_at = timezone.datetime.fromtimestamp(rotated_refresh["exp"], tz=timezone.get_current_timezone())
        session.last_active_at = timezone.now()
        session.save(update_fields=["current_refresh_jti", "expires_at", "last_active_at"])
        return data


class UserTokenVerifySerializer(TokenVerifySerializer):
    """Only report a token valid while its account and device session remain active."""

    def validate(self, attrs):
        data = super().validate(attrs)
        token = UntypedToken(attrs["token"])
        user_id = token.get(api_settings.USER_ID_CLAIM)
        user_model = get_user_model()
        try:
            user = user_model.objects.get(**{api_settings.USER_ID_FIELD: user_id})
        except (user_model.DoesNotExist, ValueError, TypeError) as exc:
            raise AuthenticationFailed("The account associated with this token no longer exists.", code="account_not_found") from exc
        if not user.is_active or token.get("token_version") != user.token_version:
            raise AuthenticationFailed("This token was revoked or the account is inactive.", code="token_revoked")
        session_id = token.get("session_id")
        if not session_id or not UserSession.objects.filter(
            pk=session_id,
            user=user,
            revoked_at__isnull=True,
            expires_at__gt=timezone.now(),
        ).exists():
            raise AuthenticationFailed("This device session is no longer active.", code="session_revoked")
        return data
