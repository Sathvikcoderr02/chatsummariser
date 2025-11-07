from rest_framework import serializers
from django.contrib.auth import get_user_model
from .models import Conversation, Message, ConversationAnalysis

User = get_user_model()

class MessageSerializer(serializers.ModelSerializer):
    """Serializer for the Message model."""
    class Meta:
        model = Message
        fields = ['id', 'role', 'content', 'created_at', 'metadata']
        read_only_fields = ['id', 'created_at']


class ConversationAnalysisSerializer(serializers.ModelSerializer):
    """Serializer for the ConversationAnalysis model."""
    class Meta:
        model = ConversationAnalysis
        fields = ['id', 'key_topics', 'sentiment', 'action_items', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']


class ConversationSerializer(serializers.ModelSerializer):
    """Serializer for the Conversation model with nested messages and analysis."""
    messages = MessageSerializer(many=True, read_only=True)
    analysis = ConversationAnalysisSerializer(read_only=True)
    
    class Meta:
        model = Conversation
        fields = [
            'id', 'title', 'user', 'created_at', 'updated_at', 
            'is_active', 'summary', 'messages', 'analysis', 'metadata'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'user']
    
    def create(self, validated_data):
        """
        Create a new conversation and associate it with the current user.
        """
        request = self.context.get('request')
        if request and hasattr(request, 'user'):
            validated_data['user'] = request.user
        return super().create(validated_data)


class ConversationListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for listing conversations."""
    message_count = serializers.SerializerMethodField()
    
    class Meta:
        model = Conversation
        fields = [
            'id', 'title', 'created_at', 'updated_at', 
            'is_active', 'summary', 'message_count'
        ]
        read_only_fields = fields
    
    def get_message_count(self, obj):
        return obj.messages.count()


class ChatMessageSerializer(serializers.Serializer):
    """Serializer for sending/receiving chat messages."""
    role = serializers.ChoiceField(choices=Message.ROLE_CHOICES, default='user')
    content = serializers.CharField()
    metadata = serializers.JSONField(required=False, default=dict)


class ConversationQuerySerializer(serializers.Serializer):
    """Serializer for querying past conversations."""
    query = serializers.CharField(required=True)
    conversation_id = serializers.IntegerField(required=False)
    date_range = serializers.DictField(
        child=serializers.DateTimeField(),
        required=False
    )
    limit = serializers.IntegerField(min_value=1, max_value=100, default=5)
    include_messages = serializers.BooleanField(default=False)
