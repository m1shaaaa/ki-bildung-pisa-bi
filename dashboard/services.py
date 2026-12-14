"""
Pure Django ORM BI Service Layer for the Worldmap BI Lite application.
No external data-science dependencies required — queries the SQLite Star Schema directly via Django ORM.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

from .models import (
    DimCountry,
    DimSubject,
    DimYear,
    FactAiEducation,
    FactMacroIndicator,
    FactPisaScore,
)


def clean_num(val: Any, decimals: int = 2) -> Optional[float]:
    if val is None:
        return None
    try:
        f = float(val)
    except (TypeError, ValueError):
        return None
    if math.isnan(f) or math.isinf(f):
        return None
    return round(f, decimals)


def _avg(values: List[Optional[float]], decimals: int = 1) -> Optional[float]:
    nums = [v for v in values if v is not None]
    if not nums:
        return None
    return round(sum(nums) / len(nums), decimals)


def _gender_field(gender: str) -> str:
    g = (gender or "both").lower()
    if g == "boys":
        return "score_boys"
    if g == "girls":
        return "score_girls"
    if g == "gap":
        return "gender_gap"
    return "score_both"


def _matches_filter(c: DimCountry, region: str, income: str, group: str) -> bool:
    if region and region != "ALL" and c.region_de != region:
        return False
    if income and income != "ALL" and c.income_level_de != income:
        return False
    if group == "OECD" and c.is_oecd != 1:
        return False
    if group == "EU" and c.is_eu != 1:
        return False
    if group == "DACH" and c.is_dach != 1:
        return False
    if group == "NON_OECD" and c.is_oecd != 0:
        return False
    return True


def build_meta_payload() -> Dict[str, Any]:
    std_years = list(
        DimYear.objects.filter(is_standard_cycle=1)
        .order_by("pisa_cycle_year")
        .values_list("pisa_cycle_year", flat=True)
    )
    regions = sorted(
        {
            r
            for r in DimCountry.objects.order_by("region_de").values_list("region_de", flat=True).distinct()
            if r
        }
    )
    income_present = set(
        DimCountry.objects.order_by("income_level_de").values_list("income_level_de", flat=True).distinct()
    )
    incomes = [
        lvl
        for lvl in [
            "Hohes Einkommen",
            "Oberes mittleres Einkommen",
            "Unteres mittleres Einkommen",
            "Niedriges Einkommen",
            "Nicht klassifiziert",
        ]
        if lvl in income_present
    ]
    subjects = list(
        DimSubject.objects.order_by("subject_key").values(
            "subject_code", "subject_name_de", "subject_name_en"
        )
    )
    return {
        "years": std_years,
        "default_year": 2025,
        "subjects": subjects,
        "regions": regions,
        "income_levels": incomes,
        "groups": [
            {"code": "ALL", "label": "Alle Länder"},
            {"code": "OECD", "label": "Nur OECD (38)"},
            {"code": "EU", "label": "EU-27"},
            {"code": "DACH", "label": "DACH (DE/AT/CH)"},
            {"code": "NON_OECD", "label": "Nicht-OECD Partner"},
        ],
        "genders": [
            {"code": "both", "label": "Alle Schüler:innen"},
            {"code": "girls", "label": "Mädchen"},
            {"code": "boys", "label": "Jungen"},
            {"code": "gap", "label": "Gender-Gap (♀ − ♂)"},
        ],
        "stats": {
            "total_countries": DimCountry.objects.count(),
            "total_fact_rows": FactPisaScore.objects.count(),
            "latest_year": max(std_years) if std_years else 2025,
        },
    }


def build_worldmap_payload(
    mode: str = "pisa",
    year: int = 2025,
    subject: str = "COMP",
    gender: str = "both",
    region: str = "ALL",
    income: str = "ALL",
    group: str = "ALL",
) -> Dict[str, Any]:
    mode = mode if mode in {"pisa", "ai_adoption", "ai_pubs", "delta_22_25"} else "pisa"
    subj = (subject or "COMP").upper()
    if subj not in {"COMP", "MATH", "READ", "SCIE"}:
        subj = "COMP"
    g_field = _gender_field(gender)

    # AI / Delta modes always anchor to the 2025 GenAI-era cycle
    effective_year = year if mode == "pisa" else 2025
    notice = None

    pisa_qs = FactPisaScore.objects.select_related("country").filter(
        subject_code=subj, year=effective_year
    )
    if mode == "pisa" and not any(getattr(r, g_field) is not None for r in pisa_qs):
        avail_years = sorted(
            {
                y
                for y in FactPisaScore.objects.filter(subject_code=subj)
                .exclude(**{f"{g_field}__isnull": True})
                .values_list("year", flat=True)
                .distinct()
            }
        )
        effective_year = avail_years[-1] if avail_years else 2025
        notice = (
            f"Hinweis: Für {subj} liegen im Jahr {year} keine Daten vor "
            f"(PISA 2000 testete vergleichbar nur Lesen). Zeige {effective_year}."
        )
        pisa_qs = FactPisaScore.objects.select_related("country").filter(
            subject_code=subj, year=effective_year
        )

    pisa_by_iso = {r.iso3: r for r in pisa_qs}
    ai_by_iso = {r.iso3: r for r in FactAiEducation.objects.all()}
    macro_by_iso = {
        r.iso3: r for r in FactMacroIndicator.objects.filter(year=effective_year)
    }

    all_countries = list(DimCountry.objects.all())

    def _build_record(c: DimCountry) -> Optional[Dict[str, Any]]:
        pr = pisa_by_iso.get(c.iso3)
        ai = ai_by_iso.get(c.iso3)
        mac = macro_by_iso.get(c.iso3)

        pisa_val = clean_num(getattr(pr, g_field), 1) if pr else None
        delta_22 = clean_num(pr.delta_vs_2022, 1) if pr else None
        ai_adopt = clean_num(ai.ai_adoption_pct, 1) if ai else None
        ai_pubs = clean_num(ai.ai_pubs_per_mio, 1) if ai else None

        if mode == "pisa":
            value = pisa_val
        elif mode == "ai_adoption":
            value = ai_adopt
        elif mode == "ai_pubs":
            value = ai_pubs
        else:  # delta_22_25
            value = delta_22

        if value is None:
            return None

        return {
            "iso3": c.iso3,
            "country": c.country_name_de,
            "region": c.region_de,
            "income": c.income_level_de,
            "is_oecd": int(c.is_oecd),
            "value": value,
            "pisa_score": clean_num(pr.score_both, 1) if pr else None,
            "diff_oecd": clean_num(pr.diff_to_oecd, 1) if pr else None,
            "delta_2022": delta_22,
            "ai_adoption": ai_adopt,
            "ai_workforce": clean_num(ai.ai_workforce_pct, 1) if ai else None,
            "ai_pubs_per_mio": ai_pubs,
            "ai_pubs_growth": clean_num(ai.ai_pubs_growth_pct, 0) if ai else None,
            "stud_ai_edu": clean_num(ai.eu_stud_ai_edu, 1) if ai else None,
            "shadow_gap": clean_num(ai.shadow_ai_gap_pp, 1) if ai else None,
            "gdp": clean_num(mac.gdp_per_capita_ppp, 0) if mac else None,
            "hdi": clean_num(mac.hdi, 3) if mac else None,
        }

    # Global ranking (unfiltered) for Germany's global rank & OECD reference
    global_rows = [rec for c in all_countries if (rec := _build_record(c)) is not None]
    global_rows.sort(key=lambda r: r["value"], reverse=True)
    for idx, r in enumerate(global_rows, start=1):
        r["global_rank"] = idx

    # Filtered rows for the active slicers
    filtered_isos = {c.iso3 for c in all_countries if _matches_filter(c, region, income, group)}
    map_rows = [r for r in global_rows if r["iso3"] in filtered_isos]
    for idx, r in enumerate(map_rows, start=1):
        r["rank"] = idx

    # KPI summary adapting to the selected map mode
    filtered_avg = _avg([r["value"] for r in map_rows], 1)
    oecd_avg = _avg([r["value"] for r in global_rows if r["is_oecd"] == 1], 1)
    top_row = map_rows[0] if map_rows else None
    deu_row = next((r for r in global_rows if r["iso3"] == "DEU"), None)

    return {
        "mode": mode,
        "effective_year": effective_year,
        "subject": subj,
        "gender": gender,
        "notice": notice,
        "kpis": {
            "filtered_avg": filtered_avg,
            "oecd_avg": oecd_avg,
            "countries_count": len(map_rows),
            "global_count": len(global_rows),
            "top_country": (
                {"iso3": top_row["iso3"], "name": top_row["country"], "value": top_row["value"], "region": top_row["region"]}
                if top_row
                else None
            ),
            "germany": (
                {
                    "value": deu_row["value"],
                    "rank": deu_row["global_rank"],
                    "total": len(global_rows),
                    "delta_2022": deu_row["delta_2022"],
                    "diff_oecd": deu_row["diff_oecd"],
                    "stud_ai_edu": deu_row["stud_ai_edu"],
                    "shadow_gap": deu_row["shadow_gap"],
                }
                if deu_row
                else None
            ),
        },
        "map_data": map_rows,
    }
