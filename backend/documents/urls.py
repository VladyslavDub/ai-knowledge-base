from django.urls import path

from .search_views import SearchView
from .views import DocumentViewSet

list_view = DocumentViewSet.as_view({"get": "list", "post": "create"})
detail_view = DocumentViewSet.as_view({"get": "retrieve", "patch": "partial_update", "delete": "destroy"})
reprocess_view = DocumentViewSet.as_view({"post": "reprocess"})

urlpatterns = [
    path("workspaces/<int:workspace_pk>/documents/", list_view, name="document-list"),
    path("workspaces/<int:workspace_pk>/documents/<int:pk>/", detail_view, name="document-detail"),
    path(
        "workspaces/<int:workspace_pk>/documents/<int:pk>/reprocess/",
        reprocess_view,
        name="document-reprocess",
    ),
    path("workspaces/<int:workspace_pk>/search/", SearchView.as_view(), name="workspace-search"),
]
