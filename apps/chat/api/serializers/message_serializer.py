from rest_framework import serializers
from django.urls import reverse
from urllib.parse import urlencode
from django.core import signing
from drf_spectacular.utils import extend_schema_field
from apps.chat.models import Message


class MessageSerializer(serializers.ModelSerializer):
    sender_name = serializers.CharField(source='sender.first_name', read_only=True, allow_null=True)
    attachment_url = serializers.SerializerMethodField()

    class Meta:
        model = Message
        fields = [
            'id',
            'content',
            'sender',
            'sender_name',
            'sent_at',
            'read_at',
            'is_edited',
            'edited_at',
            'message_type',
            'attachment_name',
            'attachment_url',
            'is_pinned',
        ]
        read_only_fields = fields

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_attachment_url(self, obj):
        if not obj.attachment:
            return None
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return None
        token = signing.dumps(
            {"message_id": obj.pk, "conversation_id": obj.conversation_id, "user_id": request.user.pk},
            salt="chat.message.media",
        )
        return f"{reverse('chat-message-media', kwargs={'message_id': obj.pk})}?{urlencode({'token': token})}"
