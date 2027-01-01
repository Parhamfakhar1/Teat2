from rest_framework import serializers
from drf_spectacular.utils import extend_schema_field
from apps.chat.models import Conversation
from apps.chat.api.serializers.message_serializer import MessageSerializer


class ConversationLastMessageSerializer(serializers.Serializer):
    content = serializers.CharField()
    sent_at = serializers.DateTimeField()
    is_mine = serializers.BooleanField()
    message_type = serializers.CharField()
    is_pinned = serializers.BooleanField()
    attachment_url = serializers.CharField(allow_null=True)


class ConversationListSerializer(serializers.ModelSerializer):
    other_user_id = serializers.SerializerMethodField()
    other_user_name = serializers.SerializerMethodField()
    other_user_picture = serializers.SerializerMethodField()
    last_message = serializers.SerializerMethodField()
    unread_count = serializers.SerializerMethodField()

    class Meta:
        model = Conversation
        fields = [
            'id',
            'other_user_id',
            'other_user_name',
            'other_user_picture',
            'last_message',
            'unread_count',
            'updated_at',
        ]

    @extend_schema_field(serializers.IntegerField())
    def get_other_user_id(self, obj):
        request = self.context.get('request')
        other = obj.get_other_user(request.user)
        return other.id

    @extend_schema_field(serializers.CharField())
    def get_other_user_name(self, obj):
        request = self.context.get('request')
        other = obj.get_other_user(request.user)
        return other.first_name or other.phone_number

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_other_user_picture(self, obj):
        request = self.context.get('request')
        other = obj.get_other_user(request.user)
        if other.profile_picture:
            return other.profile_picture.url
        return None

    @extend_schema_field(ConversationLastMessageSerializer(allow_null=True))
    def get_last_message(self, obj):
        request = self.context.get('request')
        messages = obj.messages.all()
        if request:
            messages = messages.exclude(hidden_for=request.user)
            hidden_at = obj.hidden_at_for(request.user)
            if hidden_at:
                messages = messages.filter(sent_at__gt=hidden_at)
        last = messages.order_by('-sent_at').first()
        if last:
            return {
                'content': last.content[:50],
                'sent_at': last.sent_at,
                'is_mine': last.sender == self.context.get('request').user,
                'message_type': last.message_type,
                'is_pinned': last.is_pinned,
                'attachment_url': MessageSerializer(last, context={"request": request}).data["attachment_url"] if last.attachment else None,
            }
        return None

    @extend_schema_field(serializers.IntegerField())
    def get_unread_count(self, obj):
        request = self.context.get('request')
        messages = obj.messages.filter(read_at__isnull=True).exclude(sender=request.user).exclude(hidden_for=request.user)
        hidden_at = obj.hidden_at_for(request.user)
        if hidden_at:
            messages = messages.filter(sent_at__gt=hidden_at)
        return messages.count()
