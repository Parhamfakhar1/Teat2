from uuid import uuid4

from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class UserSession(models.Model):
    """A refresh-token session associated with one signed-in device."""

    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="device_sessions",
        verbose_name=_("User"),
    )
    current_refresh_jti = models.CharField(max_length=255, unique=True, verbose_name=_("Current refresh token ID"))
    device_name = models.CharField(max_length=120, blank=True, default="", verbose_name=_("Device name"))
    ip_address = models.GenericIPAddressField(null=True, blank=True, verbose_name=_("IP address"))
    created_at = models.DateTimeField(default=timezone.now, verbose_name=_("Created at"))
    last_active_at = models.DateTimeField(default=timezone.now, verbose_name=_("Last active at"))
    expires_at = models.DateTimeField(verbose_name=_("Refresh token expires at"))
    revoked_at = models.DateTimeField(null=True, blank=True, verbose_name=_("Revoked at"))

    class Meta:
        verbose_name = _("User session")
        verbose_name_plural = _("User sessions")
        ordering = ["-last_active_at"]
        indexes = [models.Index(fields=["user", "revoked_at"])]

    def __str__(self):
        return f"{self.user} - {self.device_name or 'Unknown device'}"
