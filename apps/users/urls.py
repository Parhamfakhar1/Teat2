from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView, TokenVerifyView

from apps.users.api.views.auth_views import (
    email_login,
    email_register,
    change_email_request,
    change_email_confirm,
    change_phone_request,
    change_phone_confirm,
    phone_login_request_code,
    phone_login_verify_code,
    phone_register_request_code,
    phone_register_verify_code,
    password_reset_request,
    password_reset_confirm,
)
from apps.users.api.views.change_password_view import change_password
from apps.users.api.views.delete_account_view import delete_account
from apps.users.api.views.logout_view import logout, logout_all
from apps.users.api.views.presence_view import heartbeat
from apps.users.api.views.profile_photo_views import delete_profile_photo, profile_photos, set_primary_profile_photo
from apps.users.api.views.session_views import list_sessions, revoke_session
from apps.users.api.views.update_profile_view import update_profile
from apps.users.api.views.user_profile_view import user_profile
from apps.users.api.views.verification_view import (
    admin_identity_video,
    set_identity_verification,
    identity_verification_status,
    upload_identity_video,
)
from apps.utils.custom_rate_limit import custom_ratelimit


token_refresh_view = custom_ratelimit(
    key="ip", rate="10/5m", method="POST", block=True
)(TokenRefreshView.as_view())
token_verify_view = custom_ratelimit(
    key="ip", rate="20/5m", method="POST", block=True
)(TokenVerifyView.as_view())

urlpatterns = [
    path("profile/", user_profile, name="profile"),
    path("update/", update_profile, name="update-profile"),
    path("photos/", profile_photos, name="profile-photos"),
    path("photos/<int:photo_id>/", delete_profile_photo, name="delete-profile-photo"),
    path("photos/<int:photo_id>/set-primary/", set_primary_profile_photo, name="set-primary-profile-photo"),
    path("verification/video/", upload_identity_video, name="upload-identity-video"),
    path("verification/", identity_verification_status, name="identity-verification-status"),
    path("admin/users/<int:user_id>/identity-video/", admin_identity_video, name="admin-identity-video"),
    path("admin/users/<int:user_id>/verification/", set_identity_verification, name="set-identity-verification"),
    path("delete/", delete_account, name="delete-account"),
    path("presence/heartbeat/", heartbeat, name="presence-heartbeat"),
    path("auth/register/email/", email_register, name="user-register-email"),
    path("auth/login/email/", email_login, name="user-login-email"),
    path("auth/password-reset/request/", password_reset_request, name="password-reset-request"),
    path("auth/password-reset/confirm/", password_reset_confirm, name="password-reset-confirm"),
    path("auth/change-email/request/", change_email_request, name="change-email-request"),
    path("auth/change-email/confirm/", change_email_confirm, name="change-email-confirm"),
    path("auth/change-phone/request/", change_phone_request, name="change-phone-request"),
    path("auth/change-phone/confirm/", change_phone_confirm, name="change-phone-confirm"),
    path("auth/register/phone/request-code/", phone_register_request_code, name="user-register-phone-request-code"),
    path("auth/register/phone/verify-code/", phone_register_verify_code, name="user-register-phone-verify-code"),
    path("auth/login/phone/request-code/", phone_login_request_code, name="user-login-phone-request-code"),
    path("auth/login/phone/verify-code/", phone_login_verify_code, name="user-login-phone-verify-code"),
    path("auth/token/refresh/", token_refresh_view, name="user-token-refresh"),
    path("auth/token/verify/", token_verify_view, name="user-token-verify"),
    path("auth/change-password/", change_password, name="user-change-password"),
    path("auth/logout/", logout, name="logout"),
    path("auth/logout/all/", logout_all, name="user-logout-all"),
    path("auth/sessions/", list_sessions, name="user-sessions"),
    path("auth/sessions/<uuid:session_id>/", revoke_session, name="user-revoke-session"),
]
