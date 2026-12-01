from django.conf import settings
from django.http import HttpResponse
from django.views.decorators.http import require_safe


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
