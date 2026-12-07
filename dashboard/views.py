"""
Django Views serving the interactive 6-page BI dashboard template and JSON/CSV API endpoints.
"""
from __future__ import annotations

import json
from typing import Any, Dict

from django.http import FileResponse, Http404, HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt, ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST

from etl.load import CSV_EXPORT_DIR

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


@ensure_csrf_cookie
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
def api_overview(request: HttpRequest) -> JsonResponse:
    return _json_response(
        services.build_overview_payload(
            year=_int_param(request, "year", 2025),
            subject=request.GET.get("subject", "COMP"),
            gender=request.GET.get("gender", "both"),
            region=request.GET.get("region", "ALL"),
            income=request.GET.get("income", "ALL"),
            group=request.GET.get("group", "ALL"),
        )
    )


@require_GET
def api_ai_education(request: HttpRequest) -> JsonResponse:
    return _json_response(
        services.build_ai_education_payload(
            subject=request.GET.get("subject", "COMP"),
            region=request.GET.get("region", "ALL"),
            income=request.GET.get("income", "ALL"),
            group=request.GET.get("group", "ALL"),
        )
    )


@require_GET
def api_theses(request: HttpRequest) -> JsonResponse:
    return _json_response(
        services.build_theses_payload(
            year=_int_param(request, "year", 2025),
            subject=request.GET.get("subject", "COMP"),
            region=request.GET.get("region", "ALL"),
            income=request.GET.get("income", "ALL"),
            group=request.GET.get("group", "ALL"),
        )
    )


@require_GET
def api_drilldown(request: HttpRequest) -> JsonResponse:
    return _json_response(
        services.build_drilldown_payload(
            year=_int_param(request, "year", 2025),
            subject=request.GET.get("subject", "COMP"),
            gender=request.GET.get("gender", "both"),
            region=request.GET.get("region", "ALL"),
            income=request.GET.get("income", "ALL"),
            group=request.GET.get("group", "ALL"),
        )
    )


@require_GET
def api_compare(request: HttpRequest) -> JsonResponse:
    return _json_response(
        services.build_compare_payload(
            countries=request.GET.get("countries", "DEU,CHE,AUT,EST,SGP,KOR"),
            subject=request.GET.get("subject", "COMP"),
        )
    )


@require_GET
def api_predictions(request: HttpRequest) -> JsonResponse:
    return _json_response(
        services.build_predictions_payload(
            subject=request.GET.get("subject", "COMP"),
            region=request.GET.get("region", "ALL"),
            income=request.GET.get("income", "ALL"),
            group=request.GET.get("group", "ALL"),
            focus_iso3=request.GET.get("focus_iso3", "DEU"),
        )
    )


@csrf_exempt
@require_POST
def api_whatif(request: HttpRequest) -> JsonResponse:
    try:
        body = json.loads(request.body.decode("utf-8") or "{}")
        result = services.run_whatif_simulation(body)
    except (json.JSONDecodeError, ValueError, TypeError) as exc:
        return _json_response({"detail": str(exc)}, status=400)
    return _json_response(result)


@require_GET
def api_data_model(request: HttpRequest) -> JsonResponse:
    return _json_response(services.build_data_model_payload())


@require_GET
def api_table_preview(request: HttpRequest, table_name: str) -> JsonResponse:
    try:
        payload = services.build_table_preview_payload(
            table_name=table_name,
            limit=_int_param(request, "limit", 40),
        )
    except ValueError as exc:
        return _json_response({"detail": str(exc)}, status=400)
    return _json_response(payload)


@require_GET
def api_export_csv(request: HttpRequest, table_name: str) -> HttpResponse:
    if table_name not in services.ALLOWED_TABLES:
        return _json_response({"detail": f"Unknown table '{table_name}'"}, status=400)
    csv_path = CSV_EXPORT_DIR / f"{table_name}.csv"
    if not csv_path.exists():
        raise Http404("CSV export not found")
    return FileResponse(
        open(csv_path, "rb"),
        as_attachment=True,
        filename=f"{table_name}.csv",
        content_type="text/csv",
    )
