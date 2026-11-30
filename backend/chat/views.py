from functools import cached_property

from django.core.exceptions import ImproperlyConfigured
from django.db.models import Count, Prefetch
from django.shortcuts import get_object_or_404
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from ai.providers import ProviderError
from workspaces.models import Workspace

from .models import Message
from .serializers import (
    AskSerializer,
    ConversationDetailSerializer,
    ConversationSerializer,
    FeedbackSerializer,
    MessageSerializer,
)
from .services import ask


class ConversationViewSet(
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """The current user's own conversations in one workspace: /api/workspaces/{id}/conversations/."""

    throttle_scope = "chat"

    @cached_property
    def workspace(self):
        return get_object_or_404(Workspace.objects.for_user(self.request.user), pk=self.kwargs["workspace_pk"])

    def get_queryset(self):
        # Conversations are private: other members of the workspace get 404 too.
        queryset = self.workspace.conversations.filter(user=self.request.user).annotate(
            message_count=Count("messages")
        )
        if self.action in ("retrieve", "partial_update"):
            queryset = queryset.prefetch_related(
                Prefetch(
                    "messages",
                    queryset=Message.objects.select_related("feedback").prefetch_related("citations"),
                )
            )
        return queryset.order_by("-updated_at", "-id")

    def get_serializer_class(self):
        if self.action in ("retrieve", "partial_update"):
            return ConversationDetailSerializer
        return ConversationSerializer

    def get_throttles(self):
        throttles = super().get_throttles()
        if self.action == "messages":
            throttles.append(ScopedRateThrottle())
        return throttles

    def perform_create(self, serializer):
        serializer.save(workspace=self.workspace, user=self.request.user)

    @action(detail=True, methods=["post"])
    def messages(self, request, *args, **kwargs):
        conversation = self.get_object()
        params = AskSerializer(data=request.data)
        params.is_valid(raise_exception=True)

        try:
            question, answer = ask(conversation, params.validated_data["question"])
        except ImproperlyConfigured:
            return _unavailable("The AI provider is not configured on the server.")
        except ProviderError as exc:  # rate limits included; the message never contains keys
            return _unavailable(str(exc))

        return Response(
            {"question": MessageSerializer(question).data, "answer": MessageSerializer(answer).data},
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"])
    def feedback(self, request, *args, message_pk=None, **kwargs):
        conversation = self.get_object()
        message = get_object_or_404(conversation.messages, pk=message_pk, role=Message.Role.ASSISTANT)
        serializer = FeedbackSerializer(getattr(message, "feedback", None), data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(message=message)
        return Response(serializer.data)


def _unavailable(message):
    return Response({"detail": message}, status=status.HTTP_503_SERVICE_UNAVAILABLE)

