from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response 
from rest_framework import status 
from rest_framework.permissions import IsAuthenticated
from django.db import transaction
from uuid import uuid4
from apps.users.services.tokens import revoke_all_refresh_tokens

from drf_spectacular.utils import extend_schema, OpenApiResponse


@extend_schema(
    summary="Delete Account",
    description="Deactivate the current account and revoke all refresh tokens. Existing access tokens are rejected immediately.",
    responses={
        200: OpenApiResponse(description="Account deactivated and refresh tokens revoked"),
        401: OpenApiResponse(description="Authentication required")
    },
    tags=['Users']
)
@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def delete_account(request):
    """
    Deactivate the current user's account and revoke every refresh token.
    """
    user = request.user
    old_profile_picture = user.profile_picture
    profile_photos = list(user.gallery_photos.all())
    old_identity_video = user.identity_video
    with transaction.atomic():
        user.is_active = False
        user.last_seen_at = None
        user.email = f"deleted-{uuid4().hex}@deleted.local"
        user.phone_number = None
        user.phone_verified = False
        user.first_name = None
        user.last_name = None
        user.date_of_birth = None
        user.gender = None
        user.city = None
        user.province = None
        user.bio = None
        user.profile_picture = None
        user.identity_video = None
        user.set_unusable_password()
        user.save(update_fields=[
            "is_active", "last_seen_at", "email", "phone_number", "phone_verified",
            "first_name", "last_name", "date_of_birth", "age", "gender", "city", "province",
            "bio", "profile_picture", "identity_video", "password",
        ])
        user.interests.clear()
        user.gallery_photos.all().delete()
        revoke_all_refresh_tokens(user)

    if old_profile_picture:
        old_profile_picture.delete(save=False)
    for photo in profile_photos:
        photo.image.storage.delete(photo.image.name)
    if old_identity_video:
        old_identity_video.storage.delete(old_identity_video.name)

    return Response(
        {"message": "Account deleted successfully. Account details were anonymized and all sessions were revoked."},
        status=status.HTTP_200_OK
    )
