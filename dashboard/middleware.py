"""Custom Django middleware ensuring fresh dashboard HTML, JS, CSS, and JSON API responses."""
from __future__ import annotations


class NoCacheMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        path = request.path
        if path == "/" or path.endswith(("/app.js", "/styles.css")) or path.startswith("/api/"):
            response["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
            response["Pragma"] = "no-cache"
        return response
