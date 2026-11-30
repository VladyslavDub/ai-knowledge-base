from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from ai.providers import ProviderError
from workspaces.models import Workspace

from .vectors import search


class SearchRequestSerializer(serializers.Serializer):
    query = serializers.CharField(max_length=1000)
    top_k = serializers.IntegerField(min_value=1, max_value=settings.SEARCH_MAX_TOP_K, required=False)


class SearchView(APIView):
    """POST /api/workspaces/{id}/search/ - semantic search over the workspace's ready documents."""

    throttle_scope = "search"

    def get_throttles(self):
        return [*super().get_throttles(), ScopedRateThrottle()]

    def post(self, request, workspace_pk):
        workspace = get_object_or_404(Workspace.objects.for_user(request.user), pk=workspace_pk)
        params = SearchRequestSerializer(data=request.data)
        params.is_valid(raise_exception=True)

        try:
            hits = search(workspace, params.validated_data["query"], params.validated_data.get("top_k"))
        except ImproperlyConfigured:
            return _unavailable("The AI provider is not configured on the server.")
        except ProviderError as exc:  # includes rate limits; the message never contains keys
            return _unavailable(str(exc))

        return Response(
            {
                "query": params.validated_data["query"],
                "results": [
                    {
                        "chunk_id": hit.chunk.id,
                        "document_id": hit.chunk.document_id,
                        "document_title": hit.chunk.document.title,
                        "page_number": hit.chunk.page_number,
                        "chunk_index": hit.chunk.chunk_index,
                        "text": hit.chunk.text,
                        "score": hit.score,
                    }
                    for hit in hits
                ],
            }
        )


def _unavailable(message):
    return Response({"detail": message}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
