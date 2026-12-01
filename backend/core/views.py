from django.conf import settings
from django.db import connection
from django.http import HttpResponse, JsonResponse
from django.views.decorators.http import require_safe


@require_safe
def health(request):
    """Liveness check for the hosting platform: the app runs and the database answers."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except Exception:  # noqa: BLE001 (any database failure means "not healthy")
        return JsonResponse({"status": "error", "database": "unavailable"}, status=503)
    return JsonResponse({"status": "ok"})


@require_safe
def spa(request):
    """Serve the React app's index.html for every non-API route; React Router takes it from there.

    The built JS/CSS live under /static/ and are served by WhiteNoise with long-lived caching,
    so index.html itself must never be cached: it points to the current hashed asset names.
    """
    index = settings.FRONTEND_DIST / "index.html"
    try:
        html = index.read_text(encoding="utf-8")
    except FileNotFoundError:
        return HttpResponse(
            "The frontend is not built. Run `npm run build` in frontend/, "
            "use the Vite dev server on http://localhost:5173, or start the app with docker compose.",
            status=404,
            content_type="text/plain; charset=utf-8",
        )
    response = HttpResponse(html)
    response["Cache-Control"] = "no-cache"
    return response
