"""
KI & Bildung — PISA Business Intelligence Web Application (FastAPI Backend).
Serves interactive BI analytics across 6 report pages:
  1. Executive Overview (OECD PISA 2000–2025 + GenAI Era Marker)
  2. KI & Bildung — Deep Dive (Eurostat 2025 GenAI in Education, Microsoft AI Diffusion H2 2025, Stanford/CSET)
  3. Thesen-Prüfung (Verifizierung / Falsifizierung von 4 KI-x-PISA Hypothesen)
  4. Hierarchie-Drilldown & Ländervergleich
  5. ML Prediction 2028 & What-If Policy/AI Simulator
  6. Datenmodell (Star Schema), ETL-Audit & Power BI Integration
"""
from __future__ import annotations

import json
import pickle
import sqlite3
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from analytics.prediction import MODEL_BUNDLE_PATH, predict_what_if
from analytics.statistics import evaluate_hypotheses
from etl.load import DB_PATH, POWERBI_CSV_DIR, POWERBI_DIR, WAREHOUSE_DIR

FRONTEND_DIR = PROJECT_ROOT / "frontend"
STATIC_DIR = FRONTEND_DIR / "static"

ALLOWED_TABLES = {
    "dim_country",
    "dim_year",
    "dim_subject",
    "fact_pisa_scores",
    "fact_ai_education",
    "fact_macro_indicators",
    "fact_covid_closures",
    "fact_predictions",
    "mart_pisa_wide",
}

app = FastAPI(
    title="KI & Bildung — PISA BI Lab",
    description="Interaktive BI-Lösung zur Frage: Wie verändert Künstliche Intelligenz die Bildung? (OECD PISA 2000–2025 × Eurostat 2025 × Microsoft AI Diffusion × Stanford/CSET).",
    version="2.0.0",
)

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.middleware("http")
async def add_cache_headers(request: Request, call_next):
    response = await call_next(request)
    path = request.url.path
    if path == "/" or path.endswith(("/app.js", "/styles.css")) or path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
    return response


@app.get("/favicon.ico", include_in_schema=False)
def favicon() -> Response:
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">'
        '<rect width="32" height="32" rx="7" fill="#0f2942"/>'
        '<text x="16" y="22" font-family="sans-serif" font-size="14" font-weight="800" '
        'fill="#ffffff" text-anchor="middle">KI</text></svg>'
    )
    return Response(content=svg, media_type="image/svg+xml")


class WarehouseCache:
    def __init__(self) -> None:
        self.dim_country: pd.DataFrame = pd.DataFrame()
        self.dim_year: pd.DataFrame = pd.DataFrame()
        self.dim_subject: pd.DataFrame = pd.DataFrame()
        self.fact_pisa: pd.DataFrame = pd.DataFrame()
        self.fact_ai: pd.DataFrame = pd.DataFrame()
        self.fact_macro: pd.DataFrame = pd.DataFrame()
        self.fact_covid: pd.DataFrame = pd.DataFrame()
        self.fact_pred: pd.DataFrame = pd.DataFrame()
        self.mart_wide: pd.DataFrame = pd.DataFrame()
        self.etl_audit: Dict[str, Any] = {}
        self.ml_summary: Dict[str, Any] = {}
        self.ml_bundle: Dict[str, Any] = {}
        self.loaded = False

    def load(self) -> None:
        if not DB_PATH.exists():
            raise RuntimeError(f"Warehouse DB not found at {DB_PATH}. Run etl/run_etl.py first.")
        conn = sqlite3.connect(DB_PATH)
        try:
            self.dim_country = pd.read_sql("SELECT * FROM dim_country", conn)
            self.dim_year = pd.read_sql("SELECT * FROM dim_year", conn)
            self.dim_subject = pd.read_sql("SELECT * FROM dim_subject", conn)
            self.fact_pisa = pd.read_sql("SELECT * FROM fact_pisa_scores", conn)
            self.fact_ai = pd.read_sql("SELECT * FROM fact_ai_education", conn)
            self.fact_macro = pd.read_sql("SELECT * FROM fact_macro_indicators", conn)
            self.fact_covid = pd.read_sql("SELECT * FROM fact_covid_closures", conn)
            self.mart_wide = pd.read_sql("SELECT * FROM mart_pisa_wide", conn)
            try:
                self.fact_pred = pd.read_sql("SELECT * FROM fact_predictions", conn)
            except Exception:
                self.fact_pred = pd.DataFrame()
        finally:
            conn.close()

        audit_path = WAREHOUSE_DIR / "etl_audit.json"
        if audit_path.exists():
            self.etl_audit = json.loads(audit_path.read_text(encoding="utf-8"))

        ml_sum_path = WAREHOUSE_DIR / "ml_summary.json"
        if ml_sum_path.exists():
            self.ml_summary = json.loads(ml_sum_path.read_text(encoding="utf-8"))

        if MODEL_BUNDLE_PATH.exists():
            with open(MODEL_BUNDLE_PATH, "rb") as f:
                self.ml_bundle = pickle.load(f)

        self.loaded = True


WH = WarehouseCache()


@app.on_event("startup")
def _startup() -> None:
    WH.load()


def _ensure_loaded() -> None:
    if not WH.loaded:
        WH.load()


def _clean_val(v: Any) -> Any:
    if v is None:
        return None
    if isinstance(v, (float, np.floating)):
        if np.isnan(v) or np.isinf(v):
            return None
        return round(float(v), 3)
    if isinstance(v, (int, np.integer)):
        return int(v)
    return v


def _filter_countries(
    df: pd.DataFrame,
    region: str = "ALL",
    income: str = "ALL",
    group: str = "ALL",
) -> pd.DataFrame:
    out = df
    if region and region != "ALL":
        out = out[out["region_de"] == region]
    if income and income != "ALL":
        out = out[out["income_level_de"] == income]
    if group == "OECD":
        out = out[out["is_oecd"] == 1]
    elif group == "EU":
        out = out[out["is_eu"] == 1]
    elif group == "DACH":
        out = out[out["is_dach"] == 1]
    elif group == "NON_OECD":
        out = out[out["is_oecd"] == 0]
    return out


def _gender_column(gender: str) -> str:
    g = (gender or "both").lower()
    if g == "boys":
        return "score_boys"
    if g == "girls":
        return "score_girls"
    if g == "gap":
        return "gender_gap"
    return "score_both"


@app.get("/", response_class=HTMLResponse)
def serve_index() -> HTMLResponse:
    index_file = FRONTEND_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(status_code=404, detail="Frontend index.html not found")
    return HTMLResponse(index_file.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# API: Metadata
# ---------------------------------------------------------------------------
@app.get("/api/meta")
def get_meta() -> Dict[str, Any]:
    _ensure_loaded()
    std_years = sorted(
        WH.dim_year[WH.dim_year["is_standard_cycle"] == 1]["pisa_cycle_year"].astype(int).tolist()
    )
    regions = sorted(WH.dim_country["region_de"].dropna().unique().tolist())
    incomes = [
        lvl
        for lvl in [
            "Hohes Einkommen",
            "Oberes mittleres Einkommen",
            "Unteres mittleres Einkommen",
            "Niedriges Einkommen",
            "Nicht klassifiziert",
        ]
        if lvl in set(WH.dim_country["income_level_de"].unique())
    ]
    countries = (
        WH.dim_country[["iso3", "country_name_de", "country_name", "region_de", "income_level_de", "is_oecd"]]
        .sort_values("country_name_de")
        .to_dict("records")
    )
    subjects = WH.dim_subject[["subject_code", "subject_name_de", "subject_name_en"]].to_dict("records")
    return {
        "years": std_years,
        "default_year": 2025,
        "subjects": subjects,
        "regions": regions,
        "income_levels": incomes,
        "countries": countries,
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
            "total_countries": int(len(WH.dim_country)),
            "total_fact_rows": int(len(WH.fact_pisa)),
            "latest_year": max(std_years),
            "source_count": 8,
        },
    }


# ---------------------------------------------------------------------------
# API: Page 1 — Executive Overview
# ---------------------------------------------------------------------------
@app.get("/api/overview")
def get_overview(
    year: int = Query(2025),
    subject: str = Query("COMP"),
    gender: str = Query("both"),
    region: str = Query("ALL"),
    income: str = Query("ALL"),
    group: str = Query("ALL"),
) -> Dict[str, Any]:
    _ensure_loaded()
    subj = subject.upper()
    metric_col = _gender_column(gender)

    merged = (
        WH.fact_pisa[WH.fact_pisa["subject_code"] == subj]
        .merge(WH.dim_country, on="iso3", how="left")
        .merge(
            WH.fact_macro[["iso3", "year", "gdp_per_capita_ppp", "edu_exp_pct_gdp", "hdi", "gini_index"]],
            on=["iso3", "year"],
            how="left",
        )
        .merge(
            WH.fact_ai[["iso3", "ai_adoption_pct", "eu_stud_ai_edu", "shadow_ai_gap_pp", "ai_pubs_per_mio"]],
            on="iso3",
            how="left",
        )
    )

    effective_year = year
    notice = None
    if len(merged[merged["year"] == year][metric_col].dropna()) == 0:
        avail = sorted(merged[merged[metric_col].notna()]["year"].unique().tolist())
        effective_year = avail[-1] if avail else 2025
        notice = f"Hinweis: Für {subj} liegen im Jahr {year} keine Daten vor (PISA 2000 testete vergleichbar nur Lesen). Zeige {effective_year}."

    filtered_all_years = _filter_countries(merged, region=region, income=income, group=group)
    cur = filtered_all_years[filtered_all_years["year"] == effective_year].dropna(subset=[metric_col]).copy()
    cur = cur.sort_values(metric_col, ascending=False).reset_index(drop=True)

    std_years = [2000, 2003, 2006, 2009, 2012, 2015, 2018, 2022, 2025]
    prev_year = std_years[std_years.index(effective_year) - 1] if (effective_year in std_years and std_years.index(effective_year) > 0) else None
    prev_df = filtered_all_years[filtered_all_years["year"] == prev_year].dropna(subset=[metric_col]) if prev_year else pd.DataFrame()

    avg_score = _clean_val(cur[metric_col].mean()) if len(cur) else None
    prev_avg = _clean_val(prev_df[metric_col].mean()) if len(prev_df) else None
    avg_delta = round(avg_score - prev_avg, 1) if (avg_score is not None and prev_avg is not None) else None

    oecd_rows = merged[(merged["year"] == effective_year) & (merged["is_oecd"] == 1)]
    oecd_avg = (
        _clean_val(merged[merged["year"] == effective_year]["oecd_mean"].dropna().mean())
        if gender == "both"
        else _clean_val(oecd_rows[metric_col].dropna().mean())
    )

    unfiltered_cur = merged[merged["year"] == effective_year].dropna(subset=[metric_col]).sort_values(metric_col, ascending=False).reset_index(drop=True)
    deu_row = unfiltered_cur[unfiltered_cur["iso3"] == "DEU"]
    if len(deu_row):
        deu_idx = int(deu_row.index[0]) + 1
        deu_r = deu_row.iloc[0]
        deu_kpi = {
            "score": _clean_val(deu_r[metric_col]),
            "rank": deu_idx,
            "total": int(len(unfiltered_cur)),
            "delta_prev": _clean_val(deu_r["delta_prev_cycle"]) if gender == "both" else None,
            "delta_2022": _clean_val(deu_r["delta_vs_2022"]) if gender == "both" else None,
            "delta_2018": _clean_val(deu_r["delta_vs_2018"]) if gender == "both" else None,
            "diff_oecd": _clean_val(deu_r["diff_to_oecd"]) if gender == "both" else None,
        }
    else:
        deu_kpi = {"score": None, "rank": None, "total": int(len(unfiltered_cur)), "delta_prev": None, "delta_2022": None, "delta_2018": None, "diff_oecd": None}

    top_country = None
    if len(cur):
        tr = cur.iloc[0]
        top_country = {"iso3": tr["iso3"], "name": tr["country_name_de"], "score": _clean_val(tr[metric_col]), "region": tr["region_de"]}

    map_data = [
        {
            "iso3": r.iso3,
            "country": r.country_name_de,
            "region": r.region_de,
            "income": r.income_level_de,
            "is_oecd": int(r.is_oecd),
            "value": _clean_val(getattr(r, metric_col)),
            "rank": idx + 1,
            "diff_oecd": _clean_val(r.diff_to_oecd),
            "delta_2022": _clean_val(r.delta_vs_2022),
            "delta_2018": _clean_val(r.delta_vs_2018),
            "ai_adoption": _clean_val(r.ai_adoption_pct),
            "stud_ai_edu": _clean_val(r.eu_stud_ai_edu),
            "gdp": _clean_val(r.gdp_per_capita_ppp),
            "hdi": _clean_val(r.hdi),
        }
        for idx, r in enumerate(cur.itertuples())
    ]

    top_15 = map_data[:15]
    bottom_12 = list(reversed(map_data[-12:])) if len(map_data) > 15 else []

    ts_base = merged[merged["year"].isin(std_years)]
    ts_filtered = filtered_all_years[filtered_all_years["year"].isin(std_years)]

    def _series_by_year(frame: pd.DataFrame, col: str) -> Dict[int, Optional[float]]:
        g = frame.groupby("year")[col].mean()
        return {int(y): _clean_val(v) for y, v in g.items()}

    trend_years = sorted(ts_base[ts_base[metric_col].notna()]["year"].unique().tolist())
    s_filtered = _series_by_year(ts_filtered, metric_col)
    s_oecd = _series_by_year(ts_base[ts_base["is_oecd"] == 1], metric_col)
    s_deu = _series_by_year(ts_base[ts_base["iso3"] == "DEU"], metric_col)
    s_sgp = _series_by_year(ts_base[ts_base["iso3"] == "SGP"], metric_col)
    s_est = _series_by_year(ts_base[ts_base["iso3"] == "EST"], metric_col)

    return {
        "effective_year": effective_year,
        "prev_year": prev_year,
        "subject": subj,
        "gender": gender,
        "notice": notice,
        "kpis": {
            "filtered_avg": avg_score,
            "filtered_delta_prev": avg_delta,
            "oecd_avg": oecd_avg,
            "germany": deu_kpi,
            "top_country": top_country,
            "countries_in_filter": int(len(cur)),
        },
        "map_data": map_data,
        "top_15": top_15,
        "bottom_12": bottom_12,
        "trends": {
            "years": trend_years,
            "filtered_avg": [s_filtered.get(y) for y in trend_years],
            "oecd_avg": [s_oecd.get(y) for y in trend_years],
            "germany": [s_deu.get(y) for y in trend_years],
            "singapore": [s_sgp.get(y) for y in trend_years],
            "estonia": [s_est.get(y) for y in trend_years],
        },
    }


# ---------------------------------------------------------------------------
# API: Page 2 — KI & Bildung Deep Dive (NEW!)
# ---------------------------------------------------------------------------
@app.get("/api/ai-education")
def get_ai_education(
    subject: str = Query("COMP"),
    region: str = Query("ALL"),
    income: str = Query("ALL"),
    group: str = Query("ALL"),
) -> Dict[str, Any]:
    _ensure_loaded()
    subj = subject.upper()
    scol = f"score_{subj.lower()}"
    d22col = f"delta2022_{subj.lower()}"

    df25 = WH.mart_wide[WH.mart_wide["year"] == 2025].copy()
    filtered = _filter_countries(df25, region=region, income=income, group=group)

    # KPIs (computed on filtered slice with graceful fallback to full EU/global panel where relevant)
    eu_all = df25.dropna(subset=["eu_stud_ai_any", "eu_stud_ai_edu"]).copy()
    eu_filt = filtered.dropna(subset=["eu_stud_ai_any", "eu_stud_ai_edu"]).copy()
    eu_active = eu_filt if len(eu_filt) >= 3 else eu_all

    ms_active = filtered.dropna(subset=["ai_adoption_pct"])
    if len(ms_active) < 3:
        ms_active = df25.dropna(subset=["ai_adoption_pct"])

    deu_row = eu_all[eu_all["iso3"] == "DEU"]
    deu_rank_edu = None
    if len(deu_row):
        ranked = eu_all.sort_values("eu_stud_ai_edu", ascending=False).reset_index(drop=True)
        deu_rank_edu = int(ranked[ranked["iso3"] == "DEU"].index[0]) + 1

    kpis = {
        "global_ai_adoption_avg": _clean_val(ms_active["ai_adoption_pct"].mean()),
        "global_ai_adoption_n": int(len(ms_active)),
        "eu_stud_any_avg": _clean_val(eu_active["eu_stud_ai_any"].mean()),
        "eu_stud_edu_avg": _clean_val(eu_active["eu_stud_ai_edu"].mean()),
        "eu_ai_divide_avg": _clean_val(eu_active["ai_education_divide_pp"].mean()),
        "eu_countries_n": int(len(eu_active)),
        "deu_stud_any": _clean_val(deu_row["eu_stud_ai_any"].iloc[0]) if len(deu_row) else None,
        "deu_stud_edu": _clean_val(deu_row["eu_stud_ai_edu"].iloc[0]) if len(deu_row) else None,
        "deu_shadow_gap": _clean_val(deu_row["shadow_ai_gap_pp"].iloc[0]) if len(deu_row) else None,
        "deu_edu_rank": deu_rank_edu,
        "eu_total_ranked": int(len(eu_all)),
    }

    # Global AI Map records (all countries in filter with any AI or PISA 2025 delta metric)
    map_rows = [
        {
            "iso3": r.iso3,
            "country": r.country_name_de,
            "region": r.region_de,
            "is_oecd": int(r.is_oecd),
            "ai_adoption": _clean_val(r.ai_adoption_pct),
            "ai_workforce": _clean_val(r.ai_workforce_pct),
            "ai_pubs_per_mio": _clean_val(r.ai_pubs_per_mio),
            "ai_pubs_growth": _clean_val(r.ai_pubs_growth_pct),
            "score_2025": _clean_val(getattr(r, scol)),
            "delta_22_25": _clean_val(getattr(r, d22col)),
            "stud_ai_edu": _clean_val(r.eu_stud_ai_edu),
            "shadow_gap": _clean_val(r.shadow_ai_gap_pp),
        }
        for r in filtered.itertuples()
    ]

    # Shadow-AI Gap Europe Chart (sorted by formal education usage ascending so Germany stands out clearly!)
    eu_shadow = eu_active.sort_values("eu_stud_ai_edu", ascending=True)
    shadow_chart = [
        {
            "iso3": r.iso3,
            "country": r.country_name_de,
            "stud_any": _clean_val(r.eu_stud_ai_any),
            "stud_edu": _clean_val(r.eu_stud_ai_edu),
            "stud_private": _clean_val(r.eu_stud_ai_private),
            "shadow_gap": _clean_val(r.shadow_ai_gap_pp),
            "delta_22_25": _clean_val(getattr(r, d22col)),
            "score_2025": _clean_val(getattr(r, scol)),
        }
        for r in eu_shadow.itertuples()
    ]

    # AI Education Divide (High vs Low formal education 25-54 + Youth vs Total)
    eu_div = eu_active.dropna(subset=["eu_ai_edu_high", "eu_ai_edu_low"]).sort_values("ai_education_divide_pp", ascending=True)
    divide_chart = [
        {
            "iso3": r.iso3,
            "country": r.country_name_de,
            "edu_high": _clean_val(r.eu_ai_edu_high),
            "edu_low": _clean_val(r.eu_ai_edu_low),
            "divide_pp": _clean_val(r.ai_education_divide_pp),
            "youth_any": _clean_val(r.eu_youth_ai_any),
            "total_any": _clean_val(r.eu_total_ai_any),
            "gen_gap": _clean_val(r.ai_generation_gap_pp),
        }
        for r in eu_div.itertuples()
    ]

    # KI-Ökosystem Matrix (GenAI Adoption % vs PISA 2025 Score, color = Delta 2022->2025, size = AI Pubs/Mio)
    mat_df = filtered.dropna(subset=["ai_adoption_pct", scol])
    if len(mat_df) < 5:
        mat_df = df25.dropna(subset=["ai_adoption_pct", scol])
    matrix_points = [
        {
            "iso3": r.iso3,
            "country": r.country_name_de,
            "region": r.region_de,
            "is_oecd": int(r.is_oecd),
            "ai_adoption": _clean_val(r.ai_adoption_pct),
            "score_2025": _clean_val(getattr(r, scol)),
            "delta_22_25": _clean_val(getattr(r, d22col)),
            "ai_pubs_pm": _clean_val(r.ai_pubs_per_mio),
            "ai_workforce": _clean_val(r.ai_workforce_pct),
        }
        for r in mat_df.itertuples()
    ]

    return {
        "subject": subj,
        "kpis": kpis,
        "map_rows": map_rows,
        "shadow_chart": shadow_chart,
        "divide_chart": divide_chart,
        "matrix": {
            "points": matrix_points,
            "avg_adoption": _clean_val(mat_df["ai_adoption_pct"].mean()) if len(mat_df) else 25.0,
            "avg_score": _clean_val(mat_df[scol].mean()) if len(mat_df) else 450.0,
        },
    }


# ---------------------------------------------------------------------------
# API: Page 3 — Thesis Verification / Falsification (KI & PISA)
# ---------------------------------------------------------------------------
@app.get("/api/theses")
def get_theses(
    year: int = Query(2025),
    subject: str = Query("COMP"),
    region: str = Query("ALL"),
    income: str = Query("ALL"),
    group: str = Query("ALL"),
) -> Dict[str, Any]:
    _ensure_loaded()
    filtered_mart = _filter_countries(WH.mart_wide, region=region, income=income, group=group)
    filter_note = None
    if filtered_mart[filtered_mart["year"] == 2025]["iso3"].nunique() < 8:
        filtered_mart = WH.mart_wide
        filter_note = "Gewählter Slicer enthält zu wenige Länder (<8) für statistische Signifikanztests — zeige globale Grundgesamtheit."
    res = evaluate_hypotheses(filtered_mart, year=year, subject_code=subject.upper())
    res["filter_note"] = filter_note
    return res


# ---------------------------------------------------------------------------
# API: Page 4 — Drilldown & Compare Studio
# ---------------------------------------------------------------------------
@app.get("/api/drilldown")
def get_drilldown(
    year: int = Query(2025),
    subject: str = Query("COMP"),
    gender: str = Query("both"),
    region: str = Query("ALL"),
    income: str = Query("ALL"),
    group: str = Query("ALL"),
) -> Dict[str, Any]:
    _ensure_loaded()
    subj = subject.upper()
    metric_col = _gender_column(gender)

    merged = (
        WH.fact_pisa[WH.fact_pisa["subject_code"] == subj]
        .merge(WH.dim_country, on="iso3", how="left")
        .merge(
            WH.fact_macro[["iso3", "year", "gdp_per_capita_ppp", "edu_exp_pct_gdp", "hdi", "gini_index"]],
            on=["iso3", "year"],
            how="left",
        )
        .merge(
            WH.fact_ai[["iso3", "ai_adoption_pct", "eu_stud_ai_edu", "shadow_ai_gap_pp", "ai_pubs_per_mio"]],
            on="iso3",
            how="left",
        )
    )

    effective_year = year
    if merged[merged["year"] == year][metric_col].notna().sum() == 0:
        effective_year = 2025

    df = _filter_countries(merged[merged["year"] == effective_year], region=region, income=income, group=group)
    df = df.dropna(subset=[metric_col]).sort_values(metric_col, ascending=False)

    by_region = (
        df.groupby("region_de", as_index=False)
        .agg(
            countries=("iso3", "count"),
            avg_score=(metric_col, "mean"),
            avg_ai_adoption=("ai_adoption_pct", "mean"),
        )
        .sort_values("avg_score", ascending=False)
    )

    box_by_region = []
    for reg, grp in df.groupby("region_de"):
        box_by_region.append(
            {
                "region": reg,
                "scores": [round(float(v), 1) for v in grp[metric_col].tolist()],
                "countries": grp["country_name_de"].tolist(),
                "mean": round(float(grp[metric_col].mean()), 1),
            }
        )
    box_by_region.sort(key=lambda x: x["mean"], reverse=True)

    hierarchy = [
        {
            "iso3": r.iso3,
            "country": r.country_name_de,
            "region": r.region_de,
            "income": r.income_level_de,
            "is_oecd": int(r.is_oecd),
            "score": _clean_val(getattr(r, metric_col)),
            "delta_2022": _clean_val(r.delta_vs_2022),
            "ai_adoption": _clean_val(r.ai_adoption_pct),
            "stud_ai_edu": _clean_val(r.eu_stud_ai_edu),
            "shadow_gap": _clean_val(r.shadow_ai_gap_pp),
            "ai_pubs_pm": _clean_val(r.ai_pubs_per_mio),
            "gdp": _clean_val(r.gdp_per_capita_ppp),
            "hdi": _clean_val(r.hdi),
        }
        for r in df.itertuples()
    ]

    return {
        "effective_year": effective_year,
        "subject": subj,
        "gender": gender,
        "by_region": [
            {k: _clean_val(v) if isinstance(v, (float, np.floating, int, np.integer)) else v for k, v in row.items()}
            for row in by_region.to_dict("records")
        ],
        "box_by_region": box_by_region,
        "countries": hierarchy,
    }


@app.get("/api/compare")
def compare_countries(
    countries: str = Query("DEU,CHE,AUT,EST,SGP,KOR"),
    subject: str = Query("COMP"),
) -> Dict[str, Any]:
    _ensure_loaded()
    iso_list = [c.strip().upper() for c in countries.split(",") if c.strip()][:8]
    subj = subject.upper()
    std_years = [2000, 2003, 2006, 2009, 2012, 2015, 2018, 2022, 2025]

    sub_fact = WH.fact_pisa[
        (WH.fact_pisa["iso3"].isin(iso_list)) & (WH.fact_pisa["year"].isin(std_years))
    ].merge(WH.dim_country[["iso3", "country_name_de", "region_de", "is_oecd"]], on="iso3", how="left")

    trajectories = []
    for iso in iso_list:
        g = sub_fact[(sub_fact["iso3"] == iso) & (sub_fact["subject_code"] == subj)].sort_values("year")
        if len(g) == 0:
            continue
        trajectories.append(
            {
                "iso3": iso,
                "name": g.iloc[0]["country_name_de"],
                "years": g["year"].astype(int).tolist(),
                "scores": [_clean_val(v) for v in g["score_both"].tolist()],
            }
        )

    profiles = []
    for iso in iso_list:
        m = WH.mart_wide[WH.mart_wide["iso3"] == iso].sort_values("year")
        if len(m) == 0:
            continue
        latest = m.iloc[-1]
        p28 = WH.fact_pred[(WH.fact_pred["iso3"] == iso) & (WH.fact_pred["subject_code"] == "COMP")]
        pred_2028 = _clean_val(p28.iloc[0]["predicted_2028"]) if len(p28) else None
        profiles.append(
            {
                "iso3": iso,
                "name": latest["country_name_de"],
                "region": latest["region_de"],
                "latest_year": int(latest["year"]),
                "is_oecd": int(latest["is_oecd"]),
                "score_comp": _clean_val(latest["score_comp"]),
                "score_math": _clean_val(latest["score_math"]),
                "score_read": _clean_val(latest["score_read"]),
                "score_scie": _clean_val(latest["score_scie"]),
                "delta2022_comp": _clean_val(latest["delta2022_comp"]),
                "ai_adoption": _clean_val(latest["ai_adoption_pct"]),
                "stud_ai_edu": _clean_val(latest["eu_stud_ai_edu"]),
                "shadow_gap": _clean_val(latest["shadow_ai_gap_pp"]),
                "ai_pubs_pm": _clean_val(latest["ai_pubs_per_mio"]),
                "gdp": _clean_val(latest["gdp_per_capita_ppp"]),
                "edu_exp": _clean_val(latest["edu_exp_pct_gdp"]),
                "hdi": _clean_val(latest["hdi"]),
                "predicted_2028": pred_2028,
            }
        )

    return {"subject": subj, "trajectories": trajectories, "profiles": profiles}


# ---------------------------------------------------------------------------
# API: Page 5 — ML Predictions & What-If Policy/AI Simulator
# ---------------------------------------------------------------------------
@app.get("/api/predictions")
def get_predictions(
    subject: str = Query("COMP"),
    region: str = Query("ALL"),
    income: str = Query("ALL"),
    group: str = Query("ALL"),
    focus_iso3: str = Query("DEU"),
) -> Dict[str, Any]:
    _ensure_loaded()
    subj = subject.upper()
    iso = focus_iso3.upper()

    preds = (
        WH.fact_pred[WH.fact_pred["subject_code"] == subj]
        .merge(WH.dim_country, on="iso3", how="left")
    )
    preds = _filter_countries(preds, region=region, income=income, group=group)
    preds = preds.sort_values("predicted_2028", ascending=False)

    hist = (
        WH.fact_pisa[
            (WH.fact_pisa["iso3"] == iso)
            & (WH.fact_pisa["subject_code"] == subj)
            & (WH.fact_pisa["year"] != 2017)
        ]
        .sort_values("year")
    )
    focus_pred_row = WH.fact_pred[(WH.fact_pred["iso3"] == iso) & (WH.fact_pred["subject_code"] == subj)]
    focus_meta = WH.dim_country[WH.dim_country["iso3"] == iso]
    focus_name = focus_meta.iloc[0]["country_name_de"] if len(focus_meta) else iso

    m_iso = WH.mart_wide[WH.mart_wide["iso3"] == iso].sort_values("year")
    medians = WH.ml_summary.get("structural_model", {}).get("feature_medians", {})
    if len(m_iso):
        lr = m_iso.iloc[-1]
        scol = f"score_{subj.lower()}"
        whatif_defaults = {
            "iso3": iso,
            "country_name": focus_name,
            "actual_score": _clean_val(lr.get(scol)),
            "gdp_per_capita_ppp": _clean_val(lr["gdp_per_capita_ppp"]) or 45000.0,
            "hdi": _clean_val(lr["hdi"]) or round(medians.get("hdi", 0.85), 3),
            "ai_adoption_pct": _clean_val(lr["ai_adoption_pct"]) or round(medians.get("ai_adoption_pct", 24.0), 1),
            "ai_pubs_per_mio": _clean_val(lr["ai_pubs_per_mio"]) or 120.0,
            "edu_exp_pct_gdp": _clean_val(lr["edu_exp_pct_gdp"]) or round(medians.get("edu_exp_pct_gdp", 4.5), 2),
            "gini_index": _clean_val(lr["gini_index"]) or round(medians.get("gini_index", 33.0), 1),
            "internet_users_pct": _clean_val(lr["internet_users_pct"]) or round(medians.get("internet_users_pct", 88.0), 1),
            "is_oecd": int(lr["is_oecd"]),
        }
    else:
        whatif_defaults = {
            "iso3": iso, "country_name": focus_name, "actual_score": 480.0,
            "gdp_per_capita_ppp": 45000.0, "hdi": 0.90, "ai_adoption_pct": 28.0,
            "ai_pubs_per_mio": 150.0, "edu_exp_pct_gdp": 4.8, "gini_index": 32.0,
            "internet_users_pct": 90.0, "is_oecd": 1,
        }

    focus_forecast = None
    if len(focus_pred_row):
        fp = focus_pred_row.iloc[0]
        focus_forecast = {
            "iso3": iso,
            "country_name": focus_name,
            "hist_years": hist["year"].astype(int).tolist(),
            "hist_scores": [_clean_val(v) for v in hist["score_both"].tolist()],
            "predicted_2025_wf": _clean_val(fp["predicted_2025_wf"]),
            "predicted_2028": _clean_val(fp["predicted_2028"]),
            "ci_low_2028": _clean_val(fp["ci_low_2028"]),
            "ci_high_2028": _clean_val(fp["ci_high_2028"]),
            "delta_vs_latest": _clean_val(fp["delta_vs_latest"]),
            "base_year": int(fp["base_year"]),
            "actual_latest": _clean_val(fp["actual_latest"]),
        }

    def _pack(frame: pd.DataFrame) -> List[Dict[str, Any]]:
        return [
            {
                "iso3": r.iso3,
                "country": r.country_name_de,
                "region": r.region_de,
                "is_oecd": int(r.is_oecd),
                "base_year": int(r.base_year),
                "actual_latest": _clean_val(r.actual_latest),
                "predicted_2028": _clean_val(r.predicted_2028),
                "ci_low_2028": _clean_val(r.ci_low_2028),
                "ci_high_2028": _clean_val(r.ci_high_2028),
                "delta_vs_latest": _clean_val(r.delta_vs_latest),
            }
            for r in frame.itertuples()
        ]

    return {
        "subject": subj,
        "ml_summary": WH.ml_summary,
        "focus_forecast": focus_forecast,
        "whatif_defaults": whatif_defaults,
        "forecasts": _pack(preds),
        "top_risers": _pack(preds.nlargest(8, "delta_vs_latest")),
        "top_fallers": _pack(preds.nsmallest(8, "delta_vs_latest")),
    }


class WhatIfRequest(BaseModel):
    iso3: str = Field(default="DEU")
    subject: str = Field(default="COMP")
    gdp_per_capita_ppp: float = Field(ge=1000, le=200000)
    hdi: float = Field(ge=0.35, le=0.99)
    ai_adoption_pct: float = Field(ge=1.0, le=90.0)
    ai_pubs_per_mio: float = Field(ge=1.0, le=900.0)
    edu_exp_pct_gdp: float = Field(ge=1.0, le=12.0)
    gini_index: float = Field(ge=20.0, le=65.0)
    internet_users_pct: float = Field(default=90.0, ge=5.0, le=100.0)
    is_oecd: int = Field(default=1, ge=0, le=1)


@app.post("/api/whatif")
def run_whatif(req: WhatIfRequest) -> Dict[str, Any]:
    _ensure_loaded()
    iso = req.iso3.upper()
    subj = req.subject.upper()
    scol = f"score_{subj.lower()}"

    m_iso = WH.mart_wide[WH.mart_wide["iso3"] == iso].sort_values("year")
    medians = WH.ml_summary.get("structural_model", {}).get("feature_medians", {})
    if len(m_iso):
        lr = m_iso.iloc[-1]
        baseline = {
            "actual_score": float(lr[scol]) if pd.notna(lr.get(scol)) else None,
            "gdp_per_capita_ppp": float(lr["gdp_per_capita_ppp"]) if pd.notna(lr["gdp_per_capita_ppp"]) else 45000.0,
            "hdi": float(lr["hdi"]) if pd.notna(lr["hdi"]) else medians.get("hdi", 0.85),
            "ai_adoption_pct": float(lr["ai_adoption_pct"]) if pd.notna(lr["ai_adoption_pct"]) else medians.get("ai_adoption_pct", 24.0),
            "ai_pubs_per_mio": float(lr["ai_pubs_per_mio"]) if pd.notna(lr["ai_pubs_per_mio"]) else 120.0,
            "edu_exp_pct_gdp": float(lr["edu_exp_pct_gdp"]) if pd.notna(lr["edu_exp_pct_gdp"]) else medians.get("edu_exp_pct_gdp", 4.5),
            "gini_index": float(lr["gini_index"]) if pd.notna(lr["gini_index"]) else medians.get("gini_index", 33.0),
            "internet_users_pct": float(lr["internet_users_pct"]) if pd.notna(lr["internet_users_pct"]) else medians.get("internet_users_pct", 88.0),
            "is_oecd": int(lr["is_oecd"]),
            "year": 2025,
        }
    else:
        baseline = {
            "actual_score": None,
            "gdp_per_capita_ppp": req.gdp_per_capita_ppp, "hdi": req.hdi,
            "ai_adoption_pct": req.ai_adoption_pct, "ai_pubs_per_mio": req.ai_pubs_per_mio,
            "edu_exp_pct_gdp": req.edu_exp_pct_gdp, "gini_index": req.gini_index,
            "internet_users_pct": req.internet_users_pct, "is_oecd": req.is_oecd, "year": 2025,
        }

    overrides = {
        "gdp_per_capita_ppp": req.gdp_per_capita_ppp,
        "hdi": req.hdi,
        "ai_adoption_pct": req.ai_adoption_pct,
        "ai_pubs_per_mio": req.ai_pubs_per_mio,
        "edu_exp_pct_gdp": req.edu_exp_pct_gdp,
        "gini_index": req.gini_index,
        "internet_users_pct": req.internet_users_pct,
        "is_oecd": req.is_oecd,
        "year": 2025,
    }

    scores_2025 = WH.mart_wide[WH.mart_wide["year"] == 2025][scol].dropna().tolist()
    return predict_what_if(
        bundle=WH.ml_bundle,
        baseline_row=baseline,
        overrides=overrides,
        subject_code=subj,
        all_2025_scores=scores_2025,
    )


# ---------------------------------------------------------------------------
# API: Page 6 — Star Schema, ETL Audit, Data Explorer & Power BI Pack
# ---------------------------------------------------------------------------
@app.get("/api/data-model")
def get_data_model() -> Dict[str, Any]:
    _ensure_loaded()
    dax_path = POWERBI_DIR / "dax_measures.dax"
    guide_path = POWERBI_DIR / "POWERBI_ANLEITUNG.md"

    schema_tables = [
        {"name": "dim_country", "role": "Dimension", "rows": int(len(WH.dim_country)), "columns": list(WH.dim_country.columns)},
        {"name": "dim_year", "role": "Dimension", "rows": int(len(WH.dim_year)), "columns": list(WH.dim_year.columns)},
        {"name": "dim_subject", "role": "Dimension", "rows": int(len(WH.dim_subject)), "columns": list(WH.dim_subject.columns)},
        {"name": "fact_pisa_scores", "role": "Fact", "rows": int(len(WH.fact_pisa)), "columns": list(WH.fact_pisa.columns)},
        {"name": "fact_ai_education", "role": "Fact (KI)", "rows": int(len(WH.fact_ai)), "columns": list(WH.fact_ai.columns)},
        {"name": "fact_macro_indicators", "role": "Fact", "rows": int(len(WH.fact_macro)), "columns": list(WH.fact_macro.columns)},
        {"name": "fact_covid_closures", "role": "Fact", "rows": int(len(WH.fact_covid)), "columns": list(WH.fact_covid.columns)},
        {"name": "fact_predictions", "role": "Fact (ML)", "rows": int(len(WH.fact_pred)), "columns": list(WH.fact_pred.columns)},
    ]

    heterogeneous_sources = [
        {
            "id": "Q1", "name": "OECD PISA Leistungsdaten (2000–2025)",
            "provider": "OECD / Our World in Data",
            "format": "CSV (9 Dateien)",
            "granularity": "Land × Zyklus × Fach × Geschlecht (inkl. Prä-KI 2022 → KI-Ära 2025)",
        },
        {
            "id": "Q2", "name": "Eurostat GenAI in Bildung & Gesellschaft (2025)",
            "provider": "Eurostat Official API (isoc_ai_iaiu)",
            "format": "REST API (JSON-STAT 2.0)",
            "granularity": "37 europ. Länder: Lernende (STUD), Formale Bildung, Schatten-KI & Bildungsgraben",
        },
        {
            "id": "Q3", "name": "Microsoft AI Diffusion Report H2 2025",
            "provider": "Microsoft AI Economy Institute / Stanford HAI",
            "format": "REST API (JSON)",
            "granularity": "147 Länder: Globale GenAI-Adoption %, KI-Fachkräfte %, KI-Forscher %",
        },
        {
            "id": "Q4", "name": "KI-Forschungspublikationen (2010–2024)",
            "provider": "Stanford AI Index / CSET (via OWID)",
            "format": "CSV",
            "granularity": "180+ Länder: Jährliche KI-Publikationen (normiert pro Mio. Einw. & Wachstum)",
        },
        {
            "id": "Q5", "name": "World Bank Makro- & Bildungsfinanzierung",
            "provider": "World Bank Open Data API v2",
            "format": "REST API (JSON)",
            "granularity": "6 Indikatoren (BIP PPP, Bildungsausgaben % BIP/Staat, Internet %, Gini, Bev.)",
        },
        {
            "id": "Q6", "name": "World Bank Länder- & Regionsklassifikation",
            "provider": "World Bank Country API v2",
            "format": "REST API (XML)",
            "granularity": "Länder-Stammdaten (Weltregion, Einkommensgruppe, Koordinaten, OECD/EU/DACH)",
        },
        {
            "id": "Q7", "name": "COVID-19 Schulschließungen & UNDP HDI",
            "provider": "Oxford OxCGRT & UNDP (via OWID)",
            "format": "Zeitreihen-CSV & CSV",
            "granularity": "Kontrollvariablen (Schulschließungswochen 2020–22 & Human Development Index)",
        },
    ]

    return {
        "schema_tables": schema_tables,
        "heterogeneous_sources": heterogeneous_sources,
        "etl_audit": WH.etl_audit,
        "dax_measures": dax_path.read_text(encoding="utf-8") if dax_path.exists() else "",
        "powerbi_guide": guide_path.read_text(encoding="utf-8") if guide_path.exists() else "",
    }


@app.get("/api/table/{table_name}")
def preview_table(table_name: str, limit: int = Query(40, ge=5, le=200)) -> Dict[str, Any]:
    _ensure_loaded()
    if table_name not in ALLOWED_TABLES:
        raise HTTPException(status_code=400, detail=f"Unknown table '{table_name}'")
    conn = sqlite3.connect(DB_PATH)
    try:
        total = int(pd.read_sql(f"SELECT COUNT(*) AS c FROM {table_name}", conn).iloc[0]["c"])
        df = pd.read_sql(f"SELECT * FROM {table_name} LIMIT {limit}", conn)
    finally:
        conn.close()

    rows = [{k: _clean_val(v) for k, v in rec.items()} for rec in df.to_dict("records")]
    return {"table": table_name, "total_rows": total, "columns": list(df.columns), "rows": rows}


@app.get("/api/export/{table_name}.csv")
def export_csv(table_name: str):
    if table_name not in ALLOWED_TABLES:
        raise HTTPException(status_code=400, detail=f"Unknown table '{table_name}'")
    csv_path = POWERBI_CSV_DIR / f"{table_name}.csv"
    if not csv_path.exists():
        raise HTTPException(status_code=404, detail="CSV export not found")
    return FileResponse(path=str(csv_path), filename=f"{table_name}.csv", media_type="text/csv")


@app.get("/api/export/dax_measures.dax", response_class=PlainTextResponse)
def export_dax() -> PlainTextResponse:
    dax_path = POWERBI_DIR / "dax_measures.dax"
    if not dax_path.exists():
        raise HTTPException(status_code=404, detail="DAX file not found")
    return PlainTextResponse(
        content=dax_path.read_text(encoding="utf-8"),
        headers={"Content-Disposition": 'attachment; filename="pisa_ki_dax_measures.dax"'},
    )
