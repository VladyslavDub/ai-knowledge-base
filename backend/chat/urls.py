from django.urls import path

from .views import ConversationViewSet

base = "workspaces/<int:workspace_pk>/conversations/"

urlpatterns = [
    path(base, ConversationViewSet.as_view({"get": "list", "post": "create"}), name="conversation-list"),
    path(
        f"{base}<int:pk>/",
        ConversationViewSet.as_view({"get": "retrieve", "patch": "partial_update", "delete": "destroy"}),
        name="conversation-detail",
    ),
    path(f"{base}<int:pk>/messages/", ConversationViewSet.as_view({"post": "messages"}), name="conversation-ask"),
    path(
        f"{base}<int:pk>/messages/<int:message_pk>/feedback/",
        ConversationViewSet.as_view({"post": "feedback"}),
        name="message-feedback",
    ),
]
