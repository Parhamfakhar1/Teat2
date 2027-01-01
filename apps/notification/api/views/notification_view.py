from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework.pagination import PageNumberPagination
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.notification.api.serializers.notification_serializer import (
    NotificationSerializer,
    NotificationActionResponseSerializer,
    NotificationListQuerySerializer,
    NotificationListResponseSerializer,
    NotificationReadAllResponseSerializer,
    ReadUnreadNotificationsResponseSerializer,
)
from apps.notification.models import Notification


class NotificationPagination(PageNumberPagination):
    page_size = 20
    page_query_param = "page"
    max_page_size = 100


@extend_schema(
    summary="List notifications",
    parameters=[
        OpenApiParameter("page", type=int, required=False, description="Page number; 20 notifications per page."),
        OpenApiParameter("is_read", type=bool, required=False, description="Filter by read state."),
    ],
    responses={200: NotificationListResponseSerializer, 400: OpenApiResponse(description="Invalid query parameters."), 401: OpenApiResponse(description="Authentication required.")},
    tags=["Notifications"],
)
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def list_notifications(request):
    query = NotificationListQuerySerializer(data=request.query_params)
    if not query.is_valid():
        return Response({"errors": query.errors}, status=status.HTTP_400_BAD_REQUEST)
    notifications = Notification.objects.filter(recipient=request.user).select_related("actor")
    if "is_read" in query.validated_data:
        notifications = notifications.filter(is_read=query.validated_data["is_read"])
    paginator = NotificationPagination()
    page = paginator.paginate_queryset(notifications, request)
    page_number = paginator.page.number
    return Response(
        {
            "message": "Notifications returned successfully.",
            "data": NotificationSerializer(page, many=True).data,
            "count": paginator.page.paginator.count,
            "page": page_number,
            "total_pages": paginator.page.paginator.num_pages,
        },
        status=status.HTTP_200_OK,
    )


@extend_schema(
    summary="Read unread notifications",
    description=(
        "Return all unread notifications for the authenticated user and mark them as read. "
        "The returned notifications have is_read set to true."
    ),
    request=None,
    responses={
        200: ReadUnreadNotificationsResponseSerializer,
        401: OpenApiResponse(description="Authentication required."),
    },
    tags=["Notifications"],
)
@api_view(["POST"])
@permission_classes([IsAuthenticated])
def read_unread_notifications(request):
    """Return the current user's unread notifications and mark them as read."""
    with transaction.atomic():
        unread_notifications = list(
            Notification.objects.select_for_update()
            .filter(recipient=request.user, is_read=False)
            .select_related("actor")
            .order_by("-created_at")
        )

        if unread_notifications:
            notification_ids = [notification.id for notification in unread_notifications]
            Notification.objects.filter(id__in=notification_ids).update(is_read=True)
            for notification in unread_notifications:
                notification.is_read = True

    return Response(
        {
            "message": "Unread notifications returned and marked as read.",
            "count": len(unread_notifications),
            "data": NotificationSerializer(unread_notifications, many=True).data,
        },
        status=status.HTTP_200_OK,
    )


@extend_schema(
    summary="Mark one notification as read",
    request=None,
    responses={200: NotificationActionResponseSerializer, 401: OpenApiResponse(description="Authentication required."), 404: OpenApiResponse(description="Notification not found.")},
    tags=["Notifications"],
)
@api_view(["POST"])
@permission_classes([IsAuthenticated])
def mark_notification_read(request, notification_id):
    notification = get_object_or_404(Notification, pk=notification_id, recipient=request.user)
    if not notification.is_read:
        notification.is_read = True
        notification.save(update_fields=["is_read"])
    return Response(
        {"message": "Notification marked as read.", "data": NotificationSerializer(notification).data},
        status=status.HTTP_200_OK,
    )


@extend_schema(
    summary="Mark all notifications as read",
    request=None,
    responses={200: NotificationReadAllResponseSerializer, 401: OpenApiResponse(description="Authentication required.")},
    tags=["Notifications"],
)
@api_view(["POST"])
@permission_classes([IsAuthenticated])
def mark_all_notifications_read(request):
    updated_count = Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True)
    return Response(
        {"message": "All notifications were marked as read.", "updated_count": updated_count},
        status=status.HTTP_200_OK,
    )
