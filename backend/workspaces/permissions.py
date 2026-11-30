from rest_framework import permissions


class IsWorkspaceOwnerOrReadOnly(permissions.BasePermission):
    """Members may read a workspace; only its owner may change or delete it.

    Non-members never reach this check: the queryset hides other workspaces (404).
    """

    message = "Only the workspace owner can change it."

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        return obj.owner_id == request.user.id
