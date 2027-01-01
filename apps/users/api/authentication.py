from django.utils import timezone
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication
from drf_spectacular.extensions import OpenApiAuthenticationExtension

from apps.users.models import UserSession


class SessionJWTAuthentication(JWTAuthentication):
    """Validate account-wide revocation and per-device session state for access tokens."""

    def authenticate(self, request):
        result = super().authenticate(request)
        if result is None:
            return None

        user, token = result
        if token.get("token_version") != user.token_version:
            raise AuthenticationFailed("This access token has been revoked. Sign in again.", code="token_revoked")

        session_id = token.get("session_id")
        if not session_id:
            raise AuthenticationFailed("This access token has no active device session. Sign in again.", code="session_revoked")

        updated = UserSession.objects.filter(
            pk=session_id,
            user=user,
            revoked_at__isnull=True,
            expires_at__gt=timezone.now(),
        ).update(last_active_at=timezone.now())
        if not updated:
            raise AuthenticationFailed("This device session is no longer active. Sign in again.", code="session_revoked")
        return user, token


class SessionJWTAuthenticationScheme(OpenApiAuthenticationExtension):
    target_class = "apps.users.api.authentication.SessionJWTAuthentication"
    name = "JWTAuth"

    def get_security_definition(self, auto_schema):
        return {
            "type": "apiKey",
            "in": "header",
            "name": "Authorization",
            "description": "Enter `JWT <access_token>`.",
        }
