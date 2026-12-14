"""Django Views for the Worldmap BI Lite single-page application."""
from __future__ import annotations

from typing import Any, Dict

from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET

from . import services


def _json_response(payload: Dict[str, Any], status: int = 200) -> JsonResponse:
    return JsonResponse(
        payload,
        status=status,
        json_dumps_params={"allow_nan": False, "ensure_ascii": False},
    )


def _int_param(request: HttpRequest, name: str, default: int) -> int:
    raw = request.GET.get(name)
    if raw is None or raw == "":
        return default
    try:
        return int(raw)
    except ValueError:
        return default


@require_GET
def index(request: HttpRequest) -> HttpResponse:
    return render(request, "dashboard/index.html")


@require_GET
def favicon(request: HttpRequest) -> HttpResponse:
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">'
        '<rect width="32" height="32" rx="7" fill="#0f2942"/>'
        '<text x="16" y="22" font-family="sans-serif" font-size="14" font-weight="800" '
        'fill="#ffffff" text-anchor="middle">KI</text></svg>'
    )
    return HttpResponse(svg, content_type="image/svg+xml")


@require_GET
def api_meta(request: HttpRequest) -> JsonResponse:
    return _json_response(services.build_meta_payload())


@require_GET
def api_worldmap(request: HttpRequest) -> JsonResponse:
    return _json_response(
        services.build_worldmap_payload(
            mode=request.GET.get("mode", "pisa"),
            year=_int_param(request, "year", 2025),
            subject=request.GET.get("subject", "COMP"),
            gender=request.GET.get("gender", "both"),
            region=request.GET.get("region", "ALL"),
            income=request.GET.get("income", "ALL"),
            group=request.GET.get("group", "ALL"),
        )
    )
