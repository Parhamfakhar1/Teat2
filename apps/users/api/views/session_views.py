from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

from apps.users.api.serializers.session_serializer import (
    SessionActionResponseSerializer,
    UserSessionSerializer,
    UserSessionsResponseSerializer,
)
from apps.users.models import UserSession


@extend_schema(
    summary="List active device sessions",
    responses={200: UserSessionsResponseSerializer, 401: OpenApiResponse(description="Authentication required.")},
    tags=["Users"],
)
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def list_sessions(request):
    sessions = UserSession.objects.filter(
        user=request.user,
        revoked_at__isnull=True,
        expires_at__gt=timezone.now(),
    )
    return Response(
        {
            "message": "Active sessions returned successfully.",
            "data": UserSessionSerializer(sessions, many=True, context={"request": request}).data,
        },
        status=status.HTTP_200_OK,
    )


@extend_schema(
    summary="Revoke one device session",
    request=None,
    responses={
        200: SessionActionResponseSerializer,
        401: OpenApiResponse(description="Authentication required."),
        404: OpenApiResponse(description="Session not found."),
    },
    tags=["Users"],
)
@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def revoke_session(request, session_id):
    session = get_object_or_404(
        UserSession,
        pk=session_id,
        user=request.user,
        revoked_at__isnull=True,
    )
    session.revoked_at = timezone.now()
    session.save(update_fields=["revoked_at"])
    outstanding = OutstandingToken.objects.filter(user=request.user, jti=session.current_refresh_jti)
    for token in outstanding:
        BlacklistedToken.objects.get_or_create(token=token)
    return Response({"message": "Device session revoked successfully."}, status=status.HTTP_200_OK)
