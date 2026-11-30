from django.conf import settings
from django.db import models


class WorkspaceQuerySet(models.QuerySet):
    def for_user(self, user):
        """Workspaces the user is a member of. Every workspace-scoped query must start here."""
        # Subquery instead of a join, so annotations over memberships still count every member.
        return self.filter(pk__in=Membership.objects.filter(user=user).values("workspace_id"))


class Workspace(models.Model):
    """A knowledge space (usually one company or team). Documents and chats will belong to it."""

    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="owned_workspaces"
    )
    members = models.ManyToManyField(
        settings.AUTH_USER_MODEL, through="Membership", related_name="workspaces"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = WorkspaceQuerySet.as_manager()

    class Meta:
        ordering = ("-created_at",)

    def __str__(self):
        return self.name


class Membership(models.Model):
    class Role(models.TextChoices):
        OWNER = "owner", "Owner"
        MEMBER = "member", "Member"

    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="memberships"
    )
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.MEMBER)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("workspace", "user"), name="unique_workspace_member"),
        ]

    def __str__(self):
        return f"{self.user} in {self.workspace} ({self.role})"
