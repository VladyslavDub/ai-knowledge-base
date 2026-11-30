from rest_framework import serializers

from .models import Membership, Workspace


class WorkspaceSerializer(serializers.ModelSerializer):
    owner = serializers.EmailField(source="owner.email", read_only=True)
    role = serializers.SerializerMethodField()
    member_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Workspace
        fields = ("id", "name", "description", "owner", "role", "member_count", "created_at", "updated_at")
        read_only_fields = ("id", "created_at", "updated_at")

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Name cannot be blank.")
        return value

    def get_role(self, obj):
        """The current user's role in this workspace."""
        user = self.context["request"].user
        if obj.owner_id == user.id:
            return Membership.Role.OWNER
        return Membership.Role.MEMBER
