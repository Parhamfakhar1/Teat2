from django.http import FileResponse
from django.core import signing
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.text import get_valid_filename
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema, inline_serializer
from drf_spectacular.types import OpenApiTypes
from rest_framework import serializers, status
from rest_framework.decorators import api_view, permission_classes, authentication_classes
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response

from apps.chat.api.serializers.message_serializer import MessageSerializer
from apps.chat.api.serializers.edit_message_serializer import EditMessageSerializer
from apps.chat.models import Conversation, Message, MessageHiddenForUser
from apps.safety.services import users_are_blocked


@extend_schema(
    summary="Edit a message",
    description="Replace the text of a text message or the caption of an attachment message. Only its sender may edit it.",
    request=EditMessageSerializer,
    responses={
        200: MessageSerializer,
        400: OpenApiResponse(description="Validation error."),
        403: OpenApiResponse(description="The message cannot be edited by this user."),
        404: OpenApiResponse(description="Conversation or message not found."),
    },
    tags=["Chat"],
)
@api_view(["PATCH"])
@permission_classes([IsAuthenticated])
def edit_message(request, conversation_id, message_id):
    conversation = get_object_or_404(Conversation, pk=conversation_id)
    if request.user not in (conversation.user1, conversation.user2):
        return Response({"message": "You are not a member of this conversation."}, status=status.HTTP_403_FORBIDDEN)
    if users_are_blocked(conversation.user1, conversation.user2):
        return Response({"message": "This conversation is unavailable because one of these users has blocked the other."}, status=status.HTTP_403_FORBIDDEN)

    message = get_object_or_404(Message, pk=message_id, conversation=conversation)
    if message.sender_id != request.user.pk:
        return Response({"message": "Only the sender can edit this message."}, status=status.HTTP_403_FORBIDDEN)

    serializer = EditMessageSerializer(data=request.data, context={"message": message})
    if not serializer.is_valid():
        return Response({"errors": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

    message.content = serializer.validated_data["content"]
    message.is_edited = True
    message.edited_at = timezone.now()
    message.save(update_fields=["content", "is_edited", "edited_at"])
    return Response(MessageSerializer(message, context={"request": request}).data, status=status.HTTP_200_OK)


@extend_schema(
    summary="Pin or unpin a message",
    request=None,
    responses={200: MessageSerializer, 403: OpenApiResponse(description="Not allowed to access this conversation."), 404: OpenApiResponse(description="Conversation or message not found.")},
    tags=["Chat"],
)
@api_view(["POST", "DELETE"])
@permission_classes([IsAuthenticated])
def set_message_pinned(request, conversation_id, message_id):
    conversation = get_object_or_404(Conversation, pk=conversation_id)
    if request.user not in (conversation.user1, conversation.user2):
        return Response({"message": "You are not a member of this conversation."}, status=status.HTTP_403_FORBIDDEN)
    if users_are_blocked(conversation.user1, conversation.user2):
        return Response({"message": "This conversation is unavailable because one of these users has blocked the other."}, status=status.HTTP_403_FORBIDDEN)

    message = get_object_or_404(Message, pk=message_id, conversation=conversation)
    message.is_pinned = request.method == "POST"
    message.save(update_fields=["is_pinned"])
    return Response(MessageSerializer(message, context={"request": request}).data, status=status.HTTP_200_OK)


@extend_schema(
    summary="Download a conversation attachment",
    description="Download private chat media with the short-lived signed token returned in attachment_url. The link expires after five minutes.",
    parameters=[OpenApiParameter("token", type=str, required=True, location=OpenApiParameter.QUERY, description="Short-lived signed media token.")],
    responses={200: OpenApiResponse(response=OpenApiTypes.BINARY, description="Private attachment stream."), 403: OpenApiResponse(description="Invalid or expired media token."), 404: OpenApiResponse(description="Attachment not found.")},
    tags=["Chat"],
)
@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def message_attachment(request, message_id):
    token_value = request.query_params.get("token")
    if not token_value:
        return Response({"message": "A valid signed media token is required."}, status=status.HTTP_403_FORBIDDEN)
    try:
        token_data = signing.loads(token_value, salt="chat.message.media", max_age=300)
    except signing.BadSignature:
        return Response({"message": "The media link is invalid or has expired."}, status=status.HTTP_403_FORBIDDEN)
    if token_data.get("message_id") != message_id:
        return Response({"message": "The media link is invalid for this attachment."}, status=status.HTTP_403_FORBIDDEN)

    message = get_object_or_404(Message.objects.select_related("conversation", "sender"), pk=message_id)
    conversation = message.conversation
    if token_data.get("conversation_id") != conversation.pk:
        return Response({"message": "The media link is invalid for this conversation."}, status=status.HTTP_403_FORBIDDEN)
    if request.user.is_authenticated and request.user not in (conversation.user1, conversation.user2):
        return Response({"message": "You are not a member of this conversation."}, status=status.HTTP_403_FORBIDDEN)
    if users_are_blocked(conversation.user1, conversation.user2):
        return Response({"message": "This conversation is unavailable because one of these users has blocked the other."}, status=status.HTTP_403_FORBIDDEN)
    if request.user.is_authenticated:
        hidden_at = conversation.hidden_at_for(request.user)
        if message.hidden_for.filter(pk=request.user.pk).exists() or (hidden_at and message.sent_at <= hidden_at):
            return Response({"message": "This attachment is no longer available in your chat history."}, status=status.HTTP_404_NOT_FOUND)
    if not message.attachment:
        return Response({"message": "This message has no attachment."}, status=status.HTTP_404_NOT_FOUND)
    if not message.attachment.storage.exists(message.attachment.name):
        return Response({"message": "The attachment file is no longer available."}, status=status.HTTP_404_NOT_FOUND)

    filename = get_valid_filename(message.attachment_name or "attachment")
    content_type = message.attachment_content_type or "application/octet-stream"
    response = FileResponse(
        message.attachment.open("rb"),
        content_type=content_type,
        as_attachment=message.message_type == Message.Type.FILE,
        filename=filename,
    )
    response["Cache-Control"] = "private, max-age=60, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response


@extend_schema(
    summary="Delete a message from my history",
    request=None,
    responses={200: inline_serializer(name="DeleteMessageResponse", fields={"message": serializers.CharField()}), 403: OpenApiResponse(description="Conversation membership required."), 404: OpenApiResponse(description="Message or conversation not found.")},
    tags=["Chat"],
)
@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def delete_message_for_user(request, conversation_id, message_id):
    conversation = get_object_or_404(Conversation, pk=conversation_id)
    if request.user not in (conversation.user1, conversation.user2):
        return Response({"message": "You are not a member of this conversation."}, status=status.HTTP_403_FORBIDDEN)
    message = get_object_or_404(Message, pk=message_id, conversation=conversation)
    MessageHiddenForUser.objects.get_or_create(message=message, user=request.user)
    return Response({"message": "Message deleted from your history."}, status=status.HTTP_200_OK)


@extend_schema(
    summary="Delete a conversation from my history",
    request=None,
    responses={200: inline_serializer(name="DeleteConversationResponse", fields={"message": serializers.CharField()}), 403: OpenApiResponse(description="Conversation membership required."), 404: OpenApiResponse(description="Conversation not found.")},
    tags=["Chat"],
)
@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def delete_conversation_for_user(request, conversation_id):
    conversation = get_object_or_404(Conversation, pk=conversation_id)
    if request.user not in (conversation.user1, conversation.user2):
        return Response({"message": "You are not a member of this conversation."}, status=status.HTTP_403_FORBIDDEN)
    conversation.set_hidden_for(request.user, timezone.now())
    return Response({"message": "Conversation deleted from your history."}, status=status.HTTP_200_OK)
