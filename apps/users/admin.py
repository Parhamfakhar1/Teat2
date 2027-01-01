from apps.users.admin_panel.user_admin_panel import *
from apps.users.admin_panel.interest_admin_panel import *
from apps.users.admin_panel.city_admin import *
from apps.users.admin_panel.province_admin import *
from django.contrib import admin
from apps.users.models import AccountChangeChallenge, ProfilePhoto, UserSession


@admin.register(UserSession)
class UserSessionAdmin(admin.ModelAdmin):
    list_display = ["user", "device_name", "ip_address", "created_at", "last_active_at", "expires_at", "revoked_at"]
    list_filter = ["created_at", "last_active_at", "revoked_at"]
    search_fields = ["user__email", "user__phone_number", "device_name", "ip_address"]
    readonly_fields = [field.name for field in UserSession._meta.fields]


@admin.register(AccountChangeChallenge)
class AccountChangeChallengeAdmin(admin.ModelAdmin):
    list_display = ["user", "purpose", "target", "created_at", "expires_at", "attempts", "is_consumed"]
    list_filter = ["purpose", "is_consumed", "created_at"]
    search_fields = ["user__email", "user__phone_number", "target"]
    readonly_fields = [field.name for field in AccountChangeChallenge._meta.fields]


@admin.register(ProfilePhoto)
class ProfilePhotoAdmin(admin.ModelAdmin):
    list_display = ["user", "is_primary", "created_at"]
    list_filter = ["is_primary", "created_at"]
    search_fields = ["user__email", "user__phone_number"]
    readonly_fields = ["created_at"]
