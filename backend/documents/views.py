from functools import cached_property

from django.db import transaction
from django.db.models import Count
from django.shortcuts import get_object_or_404
from rest_framework import mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from workspaces.models import Workspace

from .models import Document
from .permissions import CanManageDocument
from .serializers import DocumentSerializer, DocumentUpdateSerializer
from .tasks import enqueue_processing


class DocumentViewSet(
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """Documents of one workspace: /api/workspaces/{workspace_pk}/documents/."""

    permission_classes = [permissions.IsAuthenticated, CanManageDocument]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    @cached_property
    def workspace(self):
        # Non-members get 404, exactly as if the workspace did not exist.
        return get_object_or_404(Workspace.objects.for_user(self.request.user), pk=self.kwargs["workspace_pk"])

    def get_queryset(self):
        return (
            Document.objects.filter(workspace=self.workspace)
            .select_related("uploaded_by", "workspace")
            .annotate(chunk_count=Count("chunks"))
            .order_by("-created_at", "-id")
        )

    def get_serializer_class(self):
        if self.action == "partial_update":
            return DocumentUpdateSerializer
        return DocumentSerializer

    throttle_scope = "upload"

    def get_throttles(self):
        throttles = super().get_throttles()
        if self.action == "create":
            throttles.append(ScopedRateThrottle())
        return throttles

    @transaction.atomic
    def perform_create(self, serializer):
        document = serializer.save(workspace=self.workspace, uploaded_by=self.request.user)
        enqueue_processing(document)

    def partial_update(self, request, *args, **kwargs):
        super().partial_update(request, *args, **kwargs)
        return Response(DocumentSerializer(self.get_object(), context=self.get_serializer_context()).data)

    def perform_destroy(self, instance):
        file = instance.file
        instance.delete()
        # Remove the stored file only once the database row is really gone.
        transaction.on_commit(lambda: file.delete(save=False))

    @action(detail=True, methods=["post"])
    def reprocess(self, request, *args, **kwargs):
        document = self.get_object()
        if document.is_busy:
            raise ValidationError("The document is already being processed.")
        with transaction.atomic():
            document.status = Document.Status.PENDING
            document.error = ""
            document.save(update_fields=["status", "error", "updated_at"])
            enqueue_processing(document)
        document.refresh_from_db()
        return Response(DocumentSerializer(document).data, status=status.HTTP_202_ACCEPTED)
