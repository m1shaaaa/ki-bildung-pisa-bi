"""
Django Views for Worldmap BI Lite (100 % Python: Django ORM + Python Plotly).
Renders the entire dashboard including the interactive Choropleth Worldmap server-side.
"""
from __future__ import annotations

from typing import Any, Dict

from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET

from . import charts, services


def _json_response(payload: Dict[str, Any], status: int = 200) -> JsonResponse:
    return JsonResponse(
        payload,
        status=status,
        json_dumps_params={"allow_nan": False, "ensure_ascii": False},
    )


def _int_param(request: HttpRequest, name: str, default: int) -> int:
    vals = request.GET.getlist(name)
    raw = vals[-1] if vals else None
    if raw is None or raw == "":
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _str_param(request: HttpRequest, name: str, default: str) -> str:
    vals = [v for v in request.GET.getlist(name) if v != ""]
    return vals[-1] if vals else default


@require_GET
def index(request: HttpRequest) -> HttpResponse:
    mode = _str_param(request, "mode", "pisa")
    year = _int_param(request, "year", 2025)
    subject = _str_param(request, "subject", "COMP").upper()
    gender = _str_param(request, "gender", "both")
    region = _str_param(request, "region", "ALL")
    income = _str_param(request, "income", "ALL")
    group = _str_param(request, "group", "ALL")

    meta = services.build_meta_payload()
    payload = services.build_worldmap_payload(
        mode=mode,
        year=year,
        subject=subject,
        gender=gender,
        region=region,
        income=income,
        group=group,
    )

    subject_map = {s["subject_code"]: s["subject_name_de"] for s in meta["subjects"]}
    subject_label = subject_map.get(payload["subject"], payload["subject"])

    map_title, map_subtitle, chart_html = charts.build_worldmap_chart(payload, subject_label)
    kpis_fmt = charts.format_kpis_for_template(payload, subject_label)

    is_pisa = payload["mode"] == "pisa"
    uses_subject = payload["mode"] in {"pisa", "delta_22_25"}

    context = {
        "meta": meta,
        "years_desc": list(reversed(meta["years"])),
        "filters": {
            "mode": payload["mode"],
            "year": payload["effective_year"],
            "subject": payload["subject"],
            "gender": payload["gender"],
            "region": region,
            "income": income,
            "group": group,
        },
        "is_pisa_mode": is_pisa,
        "uses_subject": uses_subject,
        "notice": payload["notice"],
        "kpis": kpis_fmt,
        "map_title": map_title,
        "map_subtitle": map_subtitle,
        "chart_html": chart_html,
    }
    return render(request, "dashboard/index.html", context)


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
            mode=_str_param(request, "mode", "pisa"),
            year=_int_param(request, "year", 2025),
            subject=_str_param(request, "subject", "COMP"),
            gender=_str_param(request, "gender", "both"),
            region=_str_param(request, "region", "ALL"),
            income=_str_param(request, "income", "ALL"),
            group=_str_param(request, "group", "ALL"),
        )
    )
