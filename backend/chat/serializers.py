from django.conf import settings
from rest_framework import serializers

from .models import Citation, Conversation, Feedback, Message


class CitationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Citation
        fields = ("number", "document_id", "document_title", "page_number", "text", "score", "chunk_id")


class FeedbackSerializer(serializers.ModelSerializer):
    class Meta:
        model = Feedback
        fields = ("rating", "comment", "updated_at")
        read_only_fields = ("updated_at",)


class MessageSerializer(serializers.ModelSerializer):
    citations = CitationSerializer(many=True, read_only=True)
    feedback = serializers.SerializerMethodField()

    class Meta:
        model = Message
        fields = ("id", "role", "content", "not_found", "citations", "feedback", "created_at")

    def get_feedback(self, obj):
        feedback = getattr(obj, "feedback", None)
        return FeedbackSerializer(feedback).data if feedback else None


class ConversationSerializer(serializers.ModelSerializer):
    message_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Conversation
        fields = ("id", "title", "message_count", "created_at", "updated_at")
        read_only_fields = ("id", "created_at", "updated_at")
        extra_kwargs = {"title": {"required": False}}

    def validate_title(self, value):
        return value.strip()


class ConversationDetailSerializer(ConversationSerializer):
    messages = MessageSerializer(many=True, read_only=True)

    class Meta(ConversationSerializer.Meta):
        fields = (*ConversationSerializer.Meta.fields, "messages")


class AskSerializer(serializers.Serializer):
    question = serializers.CharField(max_length=settings.CHAT_MAX_QUESTION_CHARS)
