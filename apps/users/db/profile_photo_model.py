from pathlib import Path
from uuid import uuid4

from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


def profile_photo_upload_to(instance, filename):
    extension = Path(filename).suffix.lower()
    return f"profile_gallery/{instance.user_id}/{uuid4().hex}{extension}"


class ProfilePhoto(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="gallery_photos",
        verbose_name=_("User"),
    )
    image = models.ImageField(upload_to=profile_photo_upload_to, verbose_name=_("Image"))
    is_primary = models.BooleanField(default=False, verbose_name=_("Is primary"))
    created_at = models.DateTimeField(default=timezone.now, verbose_name=_("Created at"))

    class Meta:
        verbose_name = _("Profile photo")
        verbose_name_plural = _("Profile photos")
        ordering = ["-is_primary", "created_at"]
        indexes = [models.Index(fields=["user", "is_primary"])]

    def __str__(self):
        return f"Profile photo for {self.user}"
