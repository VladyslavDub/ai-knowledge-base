from rest_framework import permissions


class CanManageDocument(permissions.BasePermission):
    """Every member may read and upload; changes are for the uploader or the workspace owner."""

    message = "Only the uploader or the workspace owner can change this document."

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        return request.user.id in (obj.uploaded_by_id, obj.workspace.owner_id)
