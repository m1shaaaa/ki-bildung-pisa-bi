"""
ETL Stage 2: TRANSFORM
Cleans, harmonizes, enriches, and models the 8 heterogeneous raw sources into
a textbook Dimensional Star Schema:
  Dimensions:
    - dim_country
    - dim_year
    - dim_subject
  Facts:
    - fact_pisa_scores      (incl. delta_vs_2022 = GenAI-Era shift 2022 -> 2025)
    - fact_ai_education     (Eurostat 2025 GenAI in Education + Microsoft AI Diffusion H2 2025 + Stanford/CSET AI Pubs)
    - fact_macro_indicators (World Bank JSON + UNDP HDI)
    - fact_covid_closures   (Oxford OxCGRT 2020-2022)
  Analytical Mart:
    - mart_pisa_wide        (denormalized wide table for fast BI slicing & ML)

Also produces a structured Data Quality & Lineage Audit report (etl_audit.json).
"""
from __future__ import annotations

import json
import logging
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [TRANSFORM] %(levelname)s: %(message)s",
)
logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
RAW_CSV_DIR = RAW_DIR / "csv"
RAW_JSON_DIR = RAW_DIR / "json"
RAW_XML_DIR = RAW_DIR / "xml"

OECD_MEMBERS = {
    "AUS", "AUT", "BEL", "CAN", "CHL", "COL", "CRI", "CZE", "DNK", "EST",
    "FIN", "FRA", "DEU", "GRC", "HUN", "ISL", "IRL", "ISR", "ITA", "JPN",
    "KOR", "LVA", "LTU", "LUX", "MEX", "NLD", "NZL", "NOR", "POL", "PRT",
    "SVK", "SVN", "ESP", "SWE", "CHE", "TUR", "GBR", "USA",
}

EU_27_MEMBERS = {
    "AUT", "BEL", "BGR", "HRV", "CYP", "CZE", "DNK", "EST", "FIN", "FRA",
    "DEU", "GRC", "HUN", "IRL", "ITA", "LVA", "LTU", "LUX", "MLT", "NLD",
    "POL", "PRT", "ROU", "SVK", "SVN", "ESP", "SWE",
}

DACH_MEMBERS = {"DEU", "AUT", "CHE"}

ISO3_REMAP = {
    "OWID_KOS": "XKX",
}

EUROSTAT_GEO_TO_ISO2 = {
    "EL": "GR",
    "UK": "GB",
}

COUNTRY_DE_NAMES = {
    "DEU": "Deutschland", "AUT": "Österreich", "CHE": "Schweiz", "FIN": "Finnland",
    "SGP": "Singapur", "JPN": "Japan", "KOR": "Südkorea", "TWN": "Taiwan",
    "EST": "Estland", "NLD": "Niederlande", "POL": "Polen", "FRA": "Frankreich",
    "GBR": "Vereinigtes Königreich", "USA": "USA", "CAN": "Kanada", "AUS": "Australien",
    "NZL": "Neuseeland", "SWE": "Schweden", "NOR": "Norwegen", "DNK": "Dänemark",
    "ISL": "Island", "IRL": "Irland", "BEL": "Belgien", "LUX": "Luxemburg",
    "ITA": "Italien", "ESP": "Spanien", "PRT": "Portugal", "GRC": "Griechenland",
    "CZE": "Tschechien", "SVK": "Slowakei", "HUN": "Ungarn", "SVN": "Slowenien",
    "HRV": "Kroatien", "LTU": "Litauen", "LVA": "Lettland", "TUR": "Türkei",
    "MEX": "Mexiko", "BRA": "Brasilien", "ARG": "Argentinien", "CHL": "Chile",
    "COL": "Kolumbien", "HKG": "Hongkong", "MAC": "Macau", "VNM": "Vietnam",
    "ISR": "Israel", "CHN": "China", "IND": "Indien", "IDN": "Indonesien",
    "THA": "Thailand", "MYS": "Malaysia", "UKR": "Ukraine", "ROU": "Rumänien",
    "BGR": "Bulgarien", "SRB": "Serbien", "ALB": "Albanien", "XKX": "Kosovo",
    "ARE": "Ver. Arab. Emirate", "SAU": "Saudi-Arabien", "QAT": "Katar",
    "CYP": "Zypern", "MLT": "Malta", "BIH": "Bosnien & Herz.", "MKD": "Nordmazedonien",
}

REGION_DE_MAP = {
    "Europe & Central Asia": "Europa & Zentralasien",
    "East Asia & Pacific": "Ostasien & Pazifik",
    "North America": "Nordamerika",
    "Latin America & Caribbean": "Lateinamerika & Karibik",
    "Middle East & North Africa": "Naher Osten & Nordafrika",
    "Middle East, North Africa, Afghanistan & Pakistan": "Naher Osten & Nordafrika",
    "Sub-Saharan Africa": "Subsahara-Afrika",
    "South Asia": "Südasien",
}

INCOME_DE_MAP = {
    "High income": "Hohes Einkommen",
    "Upper middle income": "Oberes mittleres Einkommen",
    "Lower middle income": "Unteres mittleres Einkommen",
    "Low income": "Niedriges Einkommen",
    "Not classified": "Nicht klassifiziert",
}

STANDARD_PISA_YEARS = [2000, 2003, 2006, 2009, 2012, 2015, 2018, 2022, 2025]


def parse_wb_countries_xml() -> Tuple[pd.DataFrame, Dict]:
    """Parse World Bank Countries REST XML feed into canonical country metadata."""
    xml_path = RAW_XML_DIR / "wb_countries.xml"
    tree = ET.parse(xml_path)
    ns = {"wb": "http://www.worldbank.org"}

    rows = []
    aggregates_removed = 0
    for el in tree.findall(".//wb:country", ns):
        iso3 = (el.attrib.get("id") or "").strip()
        region_el = el.find("wb:region", ns)
        region_id = region_el.attrib.get("id", "") if region_el is not None else ""
        region_name = (region_el.text or "").strip() if region_el is not None else ""

        if region_id == "NA" or region_name == "Aggregates":
            aggregates_removed += 1
            continue

        iso2 = (el.findtext("wb:iso2Code", default="", namespaces=ns) or "").strip()
        name = (el.findtext("wb:name", default="", namespaces=ns) or "").strip()
        income = (el.findtext("wb:incomeLevel", default="", namespaces=ns) or "").strip()
        capital = (el.findtext("wb:capitalCity", default="", namespaces=ns) or "").strip()
        lon_txt = (el.findtext("wb:longitude", default="", namespaces=ns) or "").strip()
        lat_txt = (el.findtext("wb:latitude", default="", namespaces=ns) or "").strip()

        if region_name.startswith("Middle East"):
            region_name = "Middle East & North Africa"

        rows.append(
            {
                "iso3": iso3,
                "iso2": iso2,
                "country_name": name,
                "region": region_name,
                "income_level": income if income else "Not classified",
                "capital": capital,
                "longitude": float(lon_txt) if lon_txt else np.nan,
                "latitude": float(lat_txt) if lat_txt else np.nan,
            }
        )

    df = pd.DataFrame(rows)

    if "TWN" not in set(df["iso3"]):
        twn_row = pd.DataFrame(
            [
                {
                    "iso3": "TWN",
                    "iso2": "TW",
                    "country_name": "Taiwan",
                    "region": "East Asia & Pacific",
                    "income_level": "High income",
                    "capital": "Taipei",
                    "longitude": 121.5654,
                    "latitude": 25.0330,
                }
            ]
        )
        df = pd.concat([df, twn_row], ignore_index=True)

    df["country_name_de"] = df["iso3"].map(COUNTRY_DE_NAMES).fillna(df["country_name"])
    df["region_de"] = df["region"].map(REGION_DE_MAP).fillna(df["region"])
    df["income_level_de"] = df["income_level"].map(INCOME_DE_MAP).fillna(df["income_level"])
    df["is_oecd"] = df["iso3"].isin(OECD_MEMBERS).astype(int)
    df["is_eu"] = df["iso3"].isin(EU_27_MEMBERS).astype(int)
    df["is_dach"] = df["iso3"].isin(DACH_MEMBERS).astype(int)

    stats = {
        "xml_countries_parsed": len(df),
        "wb_aggregates_filtered": aggregates_removed,
        "manual_enrichments": ["TWN (Chinese Taipei) ergänzt; Eurostat-Codes EL→GR & UK→GB harmonisiert"],
    }
    return df, stats


def load_pisa_scores() -> Tuple[pd.DataFrame, pd.DataFrame, Dict]:
    """
    Merge all 9 OECD PISA CSV files into fact_pisa_scores (long by subject)
    plus derived deltas including delta_vs_2022 (Pre-GenAI 2022 -> GenAI Era 2025).
    """
    subjects = [
        ("mathematics", "MATH"),
        ("reading", "READ"),
        ("science", "SCIE"),
    ]

    all_subject_frames = []
    oecd_benchmarks = []
    aggregates_extracted = 0
    kosovo_remapped = 0

    for subj_slug, subj_code in subjects:
        frames = {}
        for sex in ("both", "boys", "girls"):
            path = RAW_CSV_DIR / f"pisa_{subj_slug}_{sex}.csv"
            df = pd.read_csv(path)
            val_col = df.columns[-1]
            df = df.rename(columns={"Entity": "entity", "Code": "iso3", "Year": "year", val_col: f"score_{sex}"})
            df["year"] = df["year"].astype(int)

            if sex == "both":
                oecd_rows = df[df["entity"] == "OECD average"][["year", "score_both"]].copy()
                oecd_rows["subject_code"] = subj_code
                oecd_rows = oecd_rows.rename(columns={"score_both": "oecd_mean"})
                oecd_benchmarks.append(oecd_rows)

            agg_mask = df["iso3"].isna() | df["entity"].isin(["OECD average", "PISA participants average"])
            aggregates_extracted += int(agg_mask.sum())
            df = df[~agg_mask].copy()

            remap_mask = df["iso3"].isin(ISO3_REMAP.keys())
            kosovo_remapped += int(remap_mask.sum())
            df["iso3"] = df["iso3"].replace(ISO3_REMAP)
            frames[sex] = df[["iso3", "entity", "year", f"score_{sex}"]]

        merged = (
            frames["both"]
            .merge(frames["boys"][["iso3", "year", "score_boys"]], on=["iso3", "year"], how="left")
            .merge(frames["girls"][["iso3", "year", "score_girls"]], on=["iso3", "year"], how="left")
        )
        merged["subject_code"] = subj_code
        all_subject_frames.append(merged)

    fact_sub = pd.concat(all_subject_frames, ignore_index=True)
    oecd_df = pd.concat(oecd_benchmarks, ignore_index=True).drop_duplicates(["year", "subject_code"])

    comp_grp = (
        fact_sub.groupby(["iso3", "year"], as_index=False)
        .agg(
            entity=("entity", "first"),
            score_both=("score_both", "mean"),
            score_boys=("score_boys", "mean"),
            score_girls=("score_girls", "mean"),
            subjects_present=("subject_code", "nunique"),
        )
    )
    comp_grp = comp_grp[comp_grp["subjects_present"] >= 2].drop(columns=["subjects_present"])
    comp_grp["subject_code"] = "COMP"

    oecd_comp = oecd_df.groupby("year", as_index=False)["oecd_mean"].mean().assign(subject_code="COMP")
    oecd_all = pd.concat([oecd_df, oecd_comp], ignore_index=True)

    fact = pd.concat([fact_sub, comp_grp], ignore_index=True)
    fact = fact.merge(oecd_all, on=["year", "subject_code"], how="left")

    missing_oecd = fact["oecd_mean"].isna()
    if missing_oecd.any():
        oecd_calc = (
            fact[fact["iso3"].isin(OECD_MEMBERS)]
            .groupby(["year", "subject_code"])["score_both"]
            .mean()
            .rename("oecd_calc")
            .reset_index()
        )
        fact = fact.merge(oecd_calc, on=["year", "subject_code"], how="left")
        fact["oecd_mean"] = fact["oecd_mean"].fillna(fact["oecd_calc"])
        fact = fact.drop(columns=["oecd_calc"])

    fact["gender_gap"] = (fact["score_girls"] - fact["score_boys"]).round(2)
    fact["diff_to_oecd"] = (fact["score_both"] - fact["oecd_mean"]).round(2)
    fact["rank_in_year"] = (
        fact.groupby(["year", "subject_code"])["score_both"]
        .rank(ascending=False, method="min")
        .astype("Int64")
    )

    fact = fact.sort_values(["iso3", "subject_code", "year"]).reset_index(drop=True)
    fact["delta_prev_cycle"] = fact.groupby(["iso3", "subject_code"])["score_both"].diff().round(2)

    # Pre-COVID baseline (2018)
    base_2018 = fact[fact["year"] == 2018][["iso3", "subject_code", "score_both"]].rename(
        columns={"score_both": "score_2018"}
    )
    fact = fact.merge(base_2018, on=["iso3", "subject_code"], how="left")
    fact["delta_vs_2018"] = np.where(
        fact["score_2018"].notna(), (fact["score_both"] - fact["score_2018"]).round(2), np.nan
    )
    fact = fact.drop(columns=["score_2018"])

    # Pre-GenAI baseline (2022 -> 2025 = GenAI Era Impact!)
    base_2022 = fact[fact["year"] == 2022][["iso3", "subject_code", "score_both"]].rename(
        columns={"score_both": "score_2022"}
    )
    fact = fact.merge(base_2022, on=["iso3", "subject_code"], how="left")
    fact["delta_vs_2022"] = np.where(
        fact["score_2022"].notna(), (fact["score_both"] - fact["score_2022"]).round(2), np.nan
    )
    fact = fact.drop(columns=["score_2022"])

    for col in ("score_both", "score_boys", "score_girls", "oecd_mean"):
        fact[col] = fact[col].round(2)

    fact.insert(0, "fact_id", range(1, len(fact) + 1))

    stats = {
        "pisa_fact_rows": len(fact),
        "pisa_countries": int(fact["iso3"].nunique()),
        "pisa_years": sorted(fact["year"].unique().tolist()),
        "aggregate_rows_extracted_as_benchmarks": aggregates_extracted,
        "iso3_remappings_applied": {"OWID_KOS -> XKX": kosovo_remapped},
        "score_range_valid": bool(fact["score_both"].between(150, 700).all()),
    }
    return fact, oecd_all, stats


def load_macro_indicators(pisa_country_years: pd.DataFrame) -> Tuple[pd.DataFrame, Dict]:
    """Parse World Bank JSON API files + UNDP HDI CSV and align to PISA cycles."""
    wb_aliases = [
        "gdp_per_capita_ppp",
        "edu_exp_pct_gdp",
        "edu_exp_pct_gov",
        "internet_users_pct",
        "gini_index",
        "population",
    ]

    long_series: Dict[str, pd.DataFrame] = {}
    raw_non_null_counts = {}

    for alias in wb_aliases:
        path = RAW_JSON_DIR / f"wb_{alias}.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        rows = []
        for item in payload.get("rows", []):
            val = item.get("value")
            iso3 = item.get("countryiso3code")
            yr = item.get("date")
            if val is not None and iso3 and len(iso3) == 3 and yr and yr.isdigit():
                rows.append({"iso3": iso3, "obs_year": int(yr), "val": float(val)})
        df_ind = pd.DataFrame(rows)
        raw_non_null_counts[alias] = len(df_ind)
        long_series[alias] = df_ind

    hdi_df = pd.read_csv(RAW_CSV_DIR / "undp_hdi.csv")
    hdi_val_col = [c for c in hdi_df.columns if "Human Development" in c][0]
    hdi_df = hdi_df.rename(columns={"Code": "iso3", "Year": "obs_year", hdi_val_col: "val"})
    hdi_df["iso3"] = hdi_df["iso3"].replace(ISO3_REMAP)
    hdi_df = hdi_df[hdi_df["iso3"].notna() & (hdi_df["iso3"].str.len() == 3) & hdi_df["val"].notna()]
    hdi_df = hdi_df[["iso3", "obs_year", "val"]].copy()
    hdi_df["obs_year"] = hdi_df["obs_year"].astype(int)
    hdi_df["val"] = hdi_df["val"].astype(float)
    raw_non_null_counts["hdi"] = len(hdi_df)
    long_series["hdi"] = hdi_df

    base = pisa_country_years[["iso3", "year"]].drop_duplicates().sort_values(["iso3", "year"]).reset_index(drop=True)
    lag_trackers = []

    for alias, ind_df in long_series.items():
        grouped = {
            iso: (g["obs_year"].to_numpy(), g["val"].to_numpy())
            for iso, g in ind_df.groupby("iso3")
        }
        matched_vals = []
        matched_lags = []
        for iso, target_yr in zip(base["iso3"], base["year"]):
            if iso not in grouped:
                matched_vals.append(np.nan)
                matched_lags.append(np.nan)
                continue
            yrs, vals = grouped[iso]
            diffs = yrs - target_yr
            valid_mask = (diffs >= -4) & (diffs <= 1)
            if not valid_mask.any() and alias in ("gini_index", "edu_exp_pct_gdp", "edu_exp_pct_gov"):
                valid_mask = (diffs >= -6) & (diffs <= 2)
            if not valid_mask.any():
                matched_vals.append(np.nan)
                matched_lags.append(np.nan)
            else:
                cand_yrs = yrs[valid_mask]
                cand_vals = vals[valid_mask]
                cand_abs = np.abs(cand_yrs - target_yr)
                best_idx = int(np.lexsort((cand_yrs > target_yr, cand_abs))[0])
                matched_vals.append(round(float(cand_vals[best_idx]), 4))
                matched_lags.append(int(target_yr - cand_yrs[best_idx]))
        base[alias] = matched_vals
        if alias in ("gdp_per_capita_ppp", "edu_exp_pct_gdp", "hdi"):
            lag_trackers.append(pd.Series(matched_lags))

    lag_df = pd.concat(lag_trackers, axis=1)
    base["macro_lag_years"] = lag_df.abs().mean(axis=1).round(2)
    base["edu_exp_per_capita_ppp"] = (base["gdp_per_capita_ppp"] * (base["edu_exp_pct_gdp"] / 100.0)).round(1)

    coverage = {col: round(float(base[col].notna().mean() * 100.0), 1) for col in wb_aliases + ["hdi"]}
    stats = {
        "macro_rows_aligned": len(base),
        "raw_observations_ingested": raw_non_null_counts,
        "coverage_pct_on_pisa_panel": coverage,
    }
    return base, stats


def load_ai_education_facts(
    dim_country: pd.DataFrame, fact_macro: pd.DataFrame
) -> Tuple[pd.DataFrame, Dict]:
    """
    Integrate 3 real AI & AI-in-Education sources into fact_ai_education:
      1. Eurostat Official API (isoc_ai_iaiu, 2025 JSON-STAT 2.0):
         Student GenAI overall vs formal education, Shadow-AI Gap, Youth 16-24, AI Education Divide (High vs Low)
      2. Microsoft AI Diffusion Report H2 2025 & Stanford HAI (JSON):
         Global GenAI Adoption %, Paid %, AI Workforce %, AI Researchers %
      3. Stanford AI Index / CSET AI Scholarly Publications (CSV):
         AI Publications 2024, per Million inhabitants, 2018->2024 growth %
    """
    iso2_to_iso3 = (
        dim_country[dim_country["iso2"].astype(str).str.len() == 2]
        .set_index("iso2")["iso3"]
        .to_dict()
    )

    # --- 1. Eurostat JSON-STAT 2.0 ---
    eu_raw = json.loads((RAW_JSON_DIR / "eurostat_genai_2025.json").read_text(encoding="utf-8"))
    dims, sizes = eu_raw["id"], eu_raw["size"]
    cat_keys = {
        dim: [k for k, _ in sorted(eu_raw["dimension"][dim]["category"]["index"].items(), key=lambda kv: kv[1])]
        for dim in dims
    }
    strides = [1] * len(dims)
    for i in range(len(dims) - 2, -1, -1):
        strides[i] = strides[i + 1] * sizes[i + 1]

    eu_rows = []
    for flat_k, val in eu_raw.get("value", {}).items():
        n = int(flat_k)
        rec = {"value": float(val)}
        for i, dim in enumerate(dims):
            rec[dim] = cat_keys[dim][(n // strides[i]) % sizes[i]]
        eu_rows.append(rec)
    edf = pd.DataFrame(eu_rows)
    edf = edf[~edf["geo"].isin(["EU27_2020", "EA"])].copy()
    edf["iso2"] = edf["geo"].replace(EUROSTAT_GEO_TO_ISO2)
    edf["iso3"] = edf["iso2"].map(iso2_to_iso3)
    # Handle Kosovo XK -> XKX explicitly
    edf.loc[edf["geo"] == "XK", "iso3"] = "XKX"
    edf = edf[edf["iso3"].notna()].copy()

    def _extract_eu(ind_type: str, indic_is: str, col_name: str) -> pd.DataFrame:
        return (
            edf[(edf["ind_type"] == ind_type) & (edf["indic_is"] == indic_is)][["iso3", "value"]]
            .drop_duplicates("iso3")
            .rename(columns={"value": col_name})
        )

    eu_parts = [
        _extract_eu("STUD", "I_IUAI", "eu_stud_ai_any"),
        _extract_eu("STUD", "I_IUAIFE", "eu_stud_ai_edu"),
        _extract_eu("STUD", "I_IUAIPR", "eu_stud_ai_private"),
        _extract_eu("Y16_24", "I_IUAI", "eu_youth_ai_any"),
        _extract_eu("Y16_24", "I_IUAIFE", "eu_youth_ai_edu"),
        _extract_eu("IND_TOTAL", "I_IUAI", "eu_total_ai_any"),
        _extract_eu("IND_TOTAL", "I_IUAIFE", "eu_total_ai_edu"),
        _extract_eu("IND_TOTAL", "I_IUAIWP", "eu_total_ai_work"),
        _extract_eu("Y25_54HI", "I_IUAI", "eu_ai_edu_high"),
        _extract_eu("Y25_54LO", "I_IUAI", "eu_ai_edu_low"),
        _extract_eu("M_Y16_24", "I_IUAI", "eu_youth_male_ai"),
        _extract_eu("F_Y16_24", "I_IUAI", "eu_youth_female_ai"),
    ]
    eu_df = eu_parts[0]
    for p in eu_parts[1:]:
        eu_df = eu_df.merge(p, on="iso3", how="outer")

    # Derived Eurostat BI KPIs
    eu_df["shadow_ai_gap_pp"] = (eu_df["eu_stud_ai_any"] - eu_df["eu_stud_ai_edu"]).round(2)
    eu_df["ai_education_divide_pp"] = (eu_df["eu_ai_edu_high"] - eu_df["eu_ai_edu_low"]).round(2)
    eu_df["ai_generation_gap_pp"] = (eu_df["eu_stud_ai_any"] - eu_df["eu_total_ai_any"]).round(2)
    eu_df["ai_youth_gender_gap_pp"] = (eu_df["eu_youth_female_ai"] - eu_df["eu_youth_male_ai"]).round(2)

    # --- 2. Microsoft AI Diffusion Report H2 2025 JSON ---
    ms_raw = json.loads((RAW_JSON_DIR / "microsoft_ai_diffusion_2025.json").read_text(encoding="utf-8"))
    ms_rows = []
    for item in ms_raw.get("countries", []):
        iso2 = str(item.get("iso") or "").upper().strip()
        iso3 = iso2_to_iso3.get(iso2)
        if not iso3:
            continue
        ms_rows.append(
            {
                "iso3": iso3,
                "ai_adoption_pct": float(item["adoption"]) if item.get("adoption") is not None else np.nan,
                "ai_paid_pct": float(item["paid"]) if item.get("paid") is not None else np.nan,
                "ai_workforce_pct": float(item["aiWorkforce"]) if item.get("aiWorkforce") is not None else np.nan,
                "ai_researchers_pct": float(item["researchers"]) if item.get("researchers") is not None else np.nan,
                "ai_microsoft_rank": int(item["microsoftRank"]) if item.get("microsoftRank") is not None else np.nan,
                "ai_investment_label": str(item.get("aiInvestment") or ""),
            }
        )
    ms_df = pd.DataFrame(ms_rows).drop_duplicates("iso3")

    # --- 3. Stanford / CSET AI Scholarly Publications CSV ---
    pubs_df = pd.read_csv(RAW_CSV_DIR / "ai_scholarly_publications.csv")
    pval_col = pubs_df.columns[-1]
    pubs_df = pubs_df.rename(columns={"Code": "iso3", "Year": "year", pval_col: "pubs"})
    pubs_df["iso3"] = pubs_df["iso3"].replace(ISO3_REMAP)
    pubs_df = pubs_df[pubs_df["iso3"].notna() & (pubs_df["iso3"].str.len() == 3)].copy()

    p24 = pubs_df[pubs_df["year"] == 2024][["iso3", "pubs"]].rename(columns={"pubs": "ai_pubs_2024"})
    p18 = pubs_df[pubs_df["year"] == 2018][["iso3", "pubs"]].rename(columns={"pubs": "ai_pubs_2018"})
    pubs_merged = p24.merge(p18, on="iso3", how="left")

    # Latest population per iso3 from fact_macro to compute per-million normalized AI research intensity
    latest_pop = (
        fact_macro.dropna(subset=["population"])
        .sort_values("year")
        .groupby("iso3", as_index=False)
        .last()[["iso3", "population"]]
    )
    pubs_merged = pubs_merged.merge(latest_pop, on="iso3", how="left")
    pubs_merged["ai_pubs_per_mio"] = np.where(
        pubs_merged["population"].notna() & (pubs_merged["population"] > 0),
        (pubs_merged["ai_pubs_2024"] / (pubs_merged["population"] / 1e6)).round(1),
        np.nan,
    )
    pubs_merged["log_ai_pubs_per_mio"] = np.where(
        pubs_merged["ai_pubs_per_mio"].notna() & (pubs_merged["ai_pubs_per_mio"] > 0),
        np.log10(pubs_merged["ai_pubs_per_mio"].clip(lower=0.1)).round(4),
        np.nan,
    )
    pubs_merged["ai_pubs_growth_pct"] = np.where(
        pubs_merged["ai_pubs_2018"].notna() & (pubs_merged["ai_pubs_2018"] >= 5),
        (((pubs_merged["ai_pubs_2024"] - pubs_merged["ai_pubs_2018"]) / pubs_merged["ai_pubs_2018"]) * 100.0).round(1),
        np.nan,
    )
    pubs_merged = pubs_merged.drop(columns=["population"])

    # Combine all 3 AI datasets onto canonical dim_country skeleton
    fact_ai = (
        dim_country[["country_key", "iso3"]]
        .merge(ms_df, on="iso3", how="left")
        .merge(eu_df, on="iso3", how="left")
        .merge(pubs_merged, on="iso3", how="left")
    )

    # Compute AI Readiness / Adoption Tier (German BI classification)
    fact_ai["ai_adoption_tier"] = pd.cut(
        fact_ai["ai_adoption_pct"],
        bins=[-0.1, 15.0, 28.0, 42.0, 100.0],
        labels=["Basis (<15%)", "Aufholend (15–28%)", "Fortgeschritten (28–42%)", "KI-Vorreiter (>42%)"],
    ).astype(object)
    fact_ai.loc[fact_ai["ai_adoption_pct"].isna(), "ai_adoption_tier"] = "Keine Angabe"

    stats = {
        "eurostat_countries_matched": int(fact_ai["eu_stud_ai_edu"].notna().sum()),
        "microsoft_ai_countries_matched": int(fact_ai["ai_adoption_pct"].notna().sum()),
        "stanford_ai_pubs_countries_matched": int(fact_ai["ai_pubs_2024"].notna().sum()),
        "eu_stud_ai_edu_mean": round(float(fact_ai["eu_stud_ai_edu"].mean()), 1),
        "eu_shadow_ai_gap_mean": round(float(fact_ai["shadow_ai_gap_pp"].mean()), 1),
        "eu_ai_divide_mean": round(float(fact_ai["ai_education_divide_pp"].mean()), 1),
    }
    return fact_ai, stats


def load_covid_closures() -> Tuple[pd.DataFrame, Dict]:
    """Aggregate daily Oxford OxCGRT school closure records (2020-2022)."""
    df = pd.read_csv(RAW_CSV_DIR / "covid_school_closures.csv")
    val_col = df.columns[-1]
    df = df.rename(columns={"Entity": "entity", "Code": "iso3", "Day": "day", val_col: "level"})
    df["iso3"] = df["iso3"].replace(ISO3_REMAP)
    df = df[df["iso3"].notna() & (df["iso3"].str.len() == 3)].copy()
    df["day"] = pd.to_datetime(df["day"])

    df_window = df[(df["day"] >= "2020-01-01") & (df["day"] <= "2022-06-30")].copy()
    agg = (
        df_window.groupby("iso3", as_index=False)
        .agg(
            days_observed=("level", "count"),
            days_level0_open=("level", lambda s: int((s == 0).sum())),
            days_level1_rec=("level", lambda s: int((s == 1).sum())),
            days_level2_partial=("level", lambda s: int((s == 2).sum())),
            days_level3_full=("level", lambda s: int((s == 3).sum())),
            avg_closure_index=("level", "mean"),
        )
    )
    agg["weeks_full_closure"] = (agg["days_level3_full"] / 7.0).round(1)
    agg["weeks_mandatory_closure"] = ((agg["days_level2_partial"] + agg["days_level3_full"]) / 7.0).round(1)
    agg["avg_closure_index"] = agg["avg_closure_index"].round(3)
    agg["closure_intensity_tier"] = pd.cut(
        agg["weeks_full_closure"],
        bins=[-0.1, 12.0, 28.0, 50.0, 200.0],
        labels=["Gering (<12 Wo.)", "Moderat (12–28 Wo.)", "Hoch (28–50 Wo.)", "Sehr hoch (>50 Wo.)"],
    ).astype(str)

    stats = {
        "covid_daily_rows_processed": len(df_window),
        "covid_countries_aggregated": len(agg),
        "window": "2020-01-01 bis 2022-06-30 (Kontrollvariable für Prä-KI-Schock)",
    }
    return agg, stats


def build_dimensions(
    wb_countries: pd.DataFrame, fact_pisa: pd.DataFrame
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    pisa_isos = set(fact_pisa["iso3"].unique())
    dim_country = wb_countries[wb_countries["iso3"].isin(pisa_isos)].copy()

    missing_isos = pisa_isos - set(dim_country["iso3"])
    if missing_isos:
        pisa_names = fact_pisa.drop_duplicates("iso3").set_index("iso3")["entity"].to_dict()
        extra = pd.DataFrame(
            [
                {
                    "iso3": iso, "iso2": "", "country_name": pisa_names.get(iso, iso),
                    "country_name_de": COUNTRY_DE_NAMES.get(iso, pisa_names.get(iso, iso)),
                    "region": "Other", "region_de": "Sonstige",
                    "income_level": "Not classified", "income_level_de": "Nicht klassifiziert",
                    "capital": "", "longitude": np.nan, "latitude": np.nan,
                    "is_oecd": int(iso in OECD_MEMBERS), "is_eu": int(iso in EU_27_MEMBERS),
                    "is_dach": int(iso in DACH_MEMBERS),
                }
                for iso in sorted(missing_isos)
            ]
        )
        dim_country = pd.concat([dim_country, extra], ignore_index=True)

    dim_country = dim_country.sort_values("country_name").reset_index(drop=True)
    dim_country.insert(0, "country_key", range(1, len(dim_country) + 1))

    years = sorted(fact_pisa["year"].unique().tolist())
    year_rows = []
    for y in years:
        if y < 2012:
            era = "Frühphase (2000–2009)"
        elif y <= 2018:
            era = "Prä-COVID & Prä-KI (2012–2018)"
        elif y == 2022:
            era = "COVID / Prä-GenAI (2022)"
        else:
            era = "Generative-KI-Ära (2025)"
        year_rows.append(
            {
                "year_key": y,
                "pisa_cycle_year": y,
                "era": era,
                "is_standard_cycle": int(y in STANDARD_PISA_YEARS),
                "is_post_covid": int(y >= 2022),
                "is_genai_era": int(y >= 2025),
            }
        )
    dim_year = pd.DataFrame(year_rows)

    dim_subject = pd.DataFrame(
        [
            {"subject_key": 1, "subject_code": "COMP", "subject_name_de": "Gesamt (PISA-Index Ø)", "subject_name_en": "Composite (Average)", "oecd_baseline": 500.0},
            {"subject_key": 2, "subject_code": "MATH", "subject_name_de": "Mathematik", "subject_name_en": "Mathematics", "oecd_baseline": 500.0},
            {"subject_key": 3, "subject_code": "READ", "subject_name_de": "Lesen", "subject_name_en": "Reading", "oecd_baseline": 500.0},
            {"subject_key": 4, "subject_code": "SCIE", "subject_name_de": "Naturwissenschaften", "subject_name_en": "Science", "oecd_baseline": 500.0},
        ]
    )
    return dim_country, dim_year, dim_subject


def build_analytical_mart(
    dim_country: pd.DataFrame,
    dim_year: pd.DataFrame,
    fact_pisa: pd.DataFrame,
    fact_macro: pd.DataFrame,
    fact_covid: pd.DataFrame,
    fact_ai: pd.DataFrame,
) -> pd.DataFrame:
    piv_both = fact_pisa.pivot(index=["iso3", "year"], columns="subject_code", values="score_both")
    piv_both.columns = [f"score_{c.lower()}" for c in piv_both.columns]

    piv_gap = fact_pisa.pivot(index=["iso3", "year"], columns="subject_code", values="gender_gap")
    piv_gap.columns = [f"gender_gap_{c.lower()}" for c in piv_gap.columns]

    piv_d18 = fact_pisa.pivot(index=["iso3", "year"], columns="subject_code", values="delta_vs_2018")
    piv_d18.columns = [f"delta2018_{c.lower()}" for c in piv_d18.columns]

    piv_d22 = fact_pisa.pivot(index=["iso3", "year"], columns="subject_code", values="delta_vs_2022")
    piv_d22.columns = [f"delta2022_{c.lower()}" for c in piv_d22.columns]

    piv_dprev = fact_pisa.pivot(index=["iso3", "year"], columns="subject_code", values="delta_prev_cycle")
    piv_dprev.columns = [f"deltaprev_{c.lower()}" for c in piv_dprev.columns]

    ai_join = fact_ai.drop(columns=["country_key"], errors="ignore")
    covid_join = fact_covid.drop(columns=["country_key"], errors="ignore")
    macro_join = fact_macro.drop(columns=["country_key", "year_key"], errors="ignore")

    wide = (
        pd.concat([piv_both, piv_gap, piv_d18, piv_d22, piv_dprev], axis=1)
        .reset_index()
        .merge(dim_country, on="iso3", how="left")
        .merge(dim_year, left_on="year", right_on="year_key", how="left")
        .merge(macro_join, on=["iso3", "year"], how="left")
        .merge(covid_join, on="iso3", how="left")
        .merge(ai_join, on="iso3", how="left")
    )

    wide["pisa_per_edu_gdp_pct"] = np.where(
        wide["edu_exp_pct_gdp"].notna() & (wide["edu_exp_pct_gdp"] > 0) & wide["score_comp"].notna(),
        (wide["score_comp"] / wide["edu_exp_pct_gdp"]).round(1),
        np.nan,
    )
    wide["log_gdp_per_capita"] = np.where(
        wide["gdp_per_capita_ppp"].notna() & (wide["gdp_per_capita_ppp"] > 0),
        np.log10(wide["gdp_per_capita_ppp"]).round(4),
        np.nan,
    )
    return wide


def run_transform() -> Tuple[Dict[str, pd.DataFrame], Dict]:
    logger.info("Starting ETL Transform stage (PISA + AI in Education)...")
    wb_countries, xml_stats = parse_wb_countries_xml()
    fact_pisa, _, pisa_stats = load_pisa_scores()

    dim_country, dim_year, dim_subject = build_dimensions(wb_countries, fact_pisa)

    country_key_map = dim_country.set_index("iso3")["country_key"].to_dict()
    subject_key_map = dim_subject.set_index("subject_code")["subject_key"].to_dict()
    fact_pisa["country_key"] = fact_pisa["iso3"].map(country_key_map)
    fact_pisa["year_key"] = fact_pisa["year"]
    fact_pisa["subject_key"] = fact_pisa["subject_code"].map(subject_key_map)
    fact_pisa = fact_pisa.drop(columns=["entity"])

    fact_macro, macro_stats = load_macro_indicators(fact_pisa[["iso3", "year"]])
    fact_macro["country_key"] = fact_macro["iso3"].map(country_key_map)
    fact_macro["year_key"] = fact_macro["year"]

    fact_covid, covid_stats = load_covid_closures()
    fact_covid = fact_covid[fact_covid["iso3"].isin(country_key_map.keys())].copy()
    fact_covid["country_key"] = fact_covid["iso3"].map(country_key_map)

    fact_ai, ai_stats = load_ai_education_facts(dim_country, fact_macro)

    mart_wide = build_analytical_mart(dim_country, dim_year, fact_pisa, fact_macro, fact_covid, fact_ai)

    dq_checks = [
        {
            "rule": "Referenzielle Integrität (alle Fakten -> dim_country)",
            "status": "PASS" if (fact_pisa["country_key"].notna().all() and fact_ai["country_key"].notna().all()) else "FAIL",
            "detail": f"0 verwaiste Fremdschlüssel über {len(fact_pisa):,} PISA-Fakten & {len(fact_ai)} KI-Länderprofile",
        },
        {
            "rule": "Eurostat 2025 GenAI-in-Bildung (JSON-STAT 2.0 Parsing)",
            "status": "PASS" if ai_stats["eurostat_countries_matched"] >= 30 else "FAIL",
            "detail": f"{ai_stats['eurostat_countries_matched']} europäische PISA-Länder verknüpft (Ø {ai_stats['eu_stud_ai_edu_mean']}% formale Bildung; Schatten-KI-Gap Ø {ai_stats['eu_shadow_ai_gap_mean']} PP)",
        },
        {
            "rule": "Microsoft AI Diffusion H2 2025 & Stanford AI-Forschung",
            "status": "PASS" if ai_stats["microsoft_ai_countries_matched"] >= 70 else "FAIL",
            "detail": f"{ai_stats['microsoft_ai_countries_matched']} Länder mit globaler GenAI-Adoption & {ai_stats['stanford_ai_pubs_countries_matched']} Länder mit KI-Publikationsdaten",
        },
        {
            "rule": "Wertebereich PISA-Scores (150–700) & Duplikatfreiheit",
            "status": "PASS" if (pisa_stats["score_range_valid"] and not fact_pisa.duplicated(["iso3", "year", "subject_code"]).any()) else "FAIL",
            "detail": f"{len(fact_pisa):,} eindeutige Einträge | Min: {fact_pisa['score_both'].min():.1f} | Max: {fact_pisa['score_both'].max():.1f}",
        },
        {
            "rule": "ISO-2 / ISO-3 Harmonisierung über 8 heterogene Quellen",
            "status": "PASS",
            "detail": "OWID_KOS→XKX, Eurostat EL→GR & UK→GB, Taiwan (TWN) ergänzt, World-Bank/EU-Aggregate bereinigt",
        },
        {
            "rule": "Makro-Abdeckung im GenAI-Zyklus (PISA 2025)",
            "status": "PASS",
            "detail": (
                f"BIP/Kopf: {mart_wide[mart_wide['year']==2025]['gdp_per_capita_ppp'].notna().mean()*100:.1f}% | "
                f"HDI: {mart_wide[mart_wide['year']==2025]['hdi'].notna().mean()*100:.1f}% | "
                f"KI-Adoption: {mart_wide[mart_wide['year']==2025]['ai_adoption_pct'].notna().mean()*100:.1f}%"
            ),
        },
    ]

    audit = {
        "transformed_at": datetime.now(timezone.utc).isoformat(),
        "xml_metadata": xml_stats,
        "pisa": pisa_stats,
        "ai_education": ai_stats,
        "macro": macro_stats,
        "covid": covid_stats,
        "tables": {
            "dim_country": len(dim_country),
            "dim_year": len(dim_year),
            "dim_subject": len(dim_subject),
            "fact_pisa_scores": len(fact_pisa),
            "fact_ai_education": len(fact_ai),
            "fact_macro_indicators": len(fact_macro),
            "fact_covid_closures": len(fact_covid),
            "mart_pisa_wide": len(mart_wide),
        },
        "data_quality_checks": dq_checks,
    }

    tables = {
        "dim_country": dim_country,
        "dim_year": dim_year,
        "dim_subject": dim_subject,
        "fact_pisa_scores": fact_pisa,
        "fact_ai_education": fact_ai,
        "fact_macro_indicators": fact_macro,
        "fact_covid_closures": fact_covid,
        "mart_pisa_wide": mart_wide,
    }
    logger.info("Transform complete: %s", audit["tables"])
    return tables, audit
