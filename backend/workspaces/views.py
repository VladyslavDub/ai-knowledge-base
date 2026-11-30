from django.db import transaction
from django.db.models import Count
from rest_framework import permissions, viewsets

from .models import Membership, Workspace
from .permissions import IsWorkspaceOwnerOrReadOnly
from .serializers import WorkspaceSerializer


class WorkspaceViewSet(viewsets.ModelViewSet):
    """CRUD for workspaces. A user only ever sees workspaces they are a member of."""

    serializer_class = WorkspaceSerializer
    permission_classes = [permissions.IsAuthenticated, IsWorkspaceOwnerOrReadOnly]

    def get_queryset(self):
        return (
            Workspace.objects.for_user(self.request.user)
            .select_related("owner")
            .annotate(member_count=Count("memberships"))
            .order_by("-created_at", "-id")
        )

    @transaction.atomic
    def perform_create(self, serializer):
        workspace = serializer.save(owner=self.request.user)
        Membership.objects.create(workspace=workspace, user=self.request.user, role=Membership.Role.OWNER)
        workspace.member_count = 1
