from django.db import transaction
from django.utils import timezone
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken


@transaction.atomic
def revoke_all_refresh_tokens(user):
    """Invalidate all refresh and access tokens and revoke every device session."""
    user.token_version += 1
    user.save(update_fields=["token_version"])
    from apps.users.models import UserSession

    UserSession.objects.filter(user=user, revoked_at__isnull=True).update(revoked_at=timezone.now())
    for token in OutstandingToken.objects.filter(user=user):
        BlacklistedToken.objects.get_or_create(token=token)
