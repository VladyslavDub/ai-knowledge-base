from django.contrib import admin
from django.urls import include, path, re_path

from core.views import health, spa

admin.site.site_header = "AI Knowledge Base"
admin.site.site_title = "AI Knowledge Base admin"
admin.site.index_title = "Administration"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health, name="health"),
    path("api/auth/", include("users.urls")),
    path("api/", include("workspaces.urls")),
    path("api/", include("documents.urls")),
    path("api/", include("chat.urls")),
    # Session login for the DRF browsable API (development convenience).
    path("api-auth/", include("rest_framework.urls")),
    # Everything else is a page of the React app (client-side routing).
    re_path(r"^(?!api/|api-auth/|admin/|static/|media/).*$", spa, name="spa"),
]
