from django.db import transaction
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.users.api.serializers.profile_photo_serializer import (
    ProfilePhotoActionResponseSerializer,
    ProfilePhotoSerializer,
    ProfilePhotoUploadSerializer,
)
from apps.users.models import ProfilePhoto


@extend_schema(
    summary="List or upload profile photos",
    request={"multipart/form-data": ProfilePhotoUploadSerializer},
    responses={200: ProfilePhotoSerializer(many=True), 201: ProfilePhotoActionResponseSerializer, 400: OpenApiResponse(description="Invalid image."), 401: OpenApiResponse(description="Authentication required.")},
    tags=["Users"],
)
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@parser_classes([MultiPartParser, FormParser])
def profile_photos(request):
    if request.method == "GET":
        photos = ProfilePhoto.objects.filter(user=request.user)
        if request.user.profile_picture and not photos.filter(image=request.user.profile_picture.name).exists():
            ProfilePhoto.objects.create(
                user=request.user,
                image=request.user.profile_picture.name,
                is_primary=True,
            )
            photos = ProfilePhoto.objects.filter(user=request.user)
        return Response(ProfilePhotoSerializer(photos, many=True, context={"request": request}).data, status=status.HTTP_200_OK)

    serializer = ProfilePhotoUploadSerializer(data=request.data)
    if not serializer.is_valid():
        return Response({"errors": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)
    if ProfilePhoto.objects.filter(user=request.user).count() >= 10:
        return Response({"message": "A profile can have no more than 10 photos."}, status=status.HTTP_400_BAD_REQUEST)

    image = serializer.validated_data["image"]
    with transaction.atomic():
        make_primary = not ProfilePhoto.objects.filter(user=request.user, is_primary=True).exists()
        photo = ProfilePhoto.objects.create(user=request.user, image=image, is_primary=make_primary)
        if make_primary:
            request.user.profile_picture = photo.image.name
            request.user.save(update_fields=["profile_picture"])
    return Response(
        {"message": "Profile photo uploaded successfully.", "data": ProfilePhotoSerializer(photo, context={"request": request}).data},
        status=status.HTTP_201_CREATED,
    )


@extend_schema(
    summary="Delete a profile photo",
    request=None,
    responses={200: ProfilePhotoActionResponseSerializer, 401: OpenApiResponse(description="Authentication required."), 404: OpenApiResponse(description="Photo not found.")},
    tags=["Users"],
)
@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def delete_profile_photo(request, photo_id):
    photo = get_object_or_404(ProfilePhoto, pk=photo_id, user=request.user)
    old_name = photo.image.name
    was_primary = photo.is_primary
    with transaction.atomic():
        photo.delete()
        remaining = ProfilePhoto.objects.filter(user=request.user).order_by("created_at")
        next_primary = remaining.first() if was_primary else remaining.filter(is_primary=True).first()
        if was_primary and next_primary:
            next_primary.is_primary = True
            next_primary.save(update_fields=["is_primary"])
        if was_primary or request.user.profile_picture.name == old_name:
            request.user.profile_picture = next_primary.image.name if next_primary else None
            request.user.save(update_fields=["profile_picture"])
    ProfilePhoto._meta.get_field("image").storage.delete(old_name)
    return Response({"message": "Profile photo deleted successfully."}, status=status.HTTP_200_OK)


@extend_schema(
    summary="Set a primary profile photo",
    request=None,
    responses={200: ProfilePhotoActionResponseSerializer, 401: OpenApiResponse(description="Authentication required."), 404: OpenApiResponse(description="Photo not found.")},
    tags=["Users"],
)
@api_view(["POST"])
@permission_classes([IsAuthenticated])
def set_primary_profile_photo(request, photo_id):
    photo = get_object_or_404(ProfilePhoto, pk=photo_id, user=request.user)
    with transaction.atomic():
        ProfilePhoto.objects.filter(user=request.user, is_primary=True).update(is_primary=False)
        photo.is_primary = True
        photo.save(update_fields=["is_primary"])
        request.user.profile_picture = photo.image.name
        request.user.save(update_fields=["profile_picture"])
    return Response(
        {"message": "Primary profile photo updated successfully.", "data": ProfilePhotoSerializer(photo, context={"request": request}).data},
        status=status.HTTP_200_OK,
    )
