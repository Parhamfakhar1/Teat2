from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class AccountChangeChallenge(models.Model):
    class Purpose(models.TextChoices):
        EMAIL = "email", _("Email change")
        PHONE = "phone", _("Phone change")

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="account_change_challenges",
        verbose_name=_("User"),
    )
    purpose = models.CharField(max_length=10, choices=Purpose.choices, verbose_name=_("Purpose"))
    target = models.CharField(max_length=254, verbose_name=_("New contact value"))
    code_digest = models.CharField(max_length=64, verbose_name=_("Verification code digest"))
    created_at = models.DateTimeField(default=timezone.now, verbose_name=_("Created at"))
    expires_at = models.DateTimeField(verbose_name=_("Expires at"))
    attempts = models.PositiveSmallIntegerField(default=0, verbose_name=_("Attempts"))
    is_consumed = models.BooleanField(default=False, verbose_name=_("Is consumed"))

    class Meta:
        verbose_name = _("Account change challenge")
        verbose_name_plural = _("Account change challenges")
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "purpose", "is_consumed"]) ]

    def __str__(self):
        return f"{self.purpose} change for user {self.user_id}"
