"""
ETL Stage 3: LOAD
Persists the Dimensional Star Schema (including fact_ai_education) into:
  1. SQLite Analytical Data Warehouse (data/warehouse/pisa_bi.db) with indexes
  2. Columnar Parquet snapshots (data/warehouse/parquet/*.parquet)
  3. Power BI Desktop Integration Pack (powerbi/star_schema/*.csv, dax_measures.dax, POWERBI_ANLEITUNG.md)
  4. ETL Audit & Metadata JSON (data/warehouse/etl_audit.json)
"""
from __future__ import annotations

import json
import logging
import sqlite3
from pathlib import Path
from typing import Dict

import pandas as pd

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [LOAD] %(levelname)s: %(message)s",
)
logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
WAREHOUSE_DIR = PROJECT_ROOT / "data" / "warehouse"
PARQUET_DIR = WAREHOUSE_DIR / "parquet"
DB_PATH = WAREHOUSE_DIR / "pisa_bi.db"
POWERBI_DIR = PROJECT_ROOT / "powerbi"
POWERBI_CSV_DIR = POWERBI_DIR / "star_schema"

DAX_MEASURES = """\
// ============================================================================
// KI & Bildung — PISA BI Lab Masterkurs (Hochschule Esslingen)
// Power BI DAX Measures für Star Schema (inkl. fact_ai_education)
// ============================================================================

-- 1. PISA Basis-Kennzahlen (Core KPIs)
PISA Score Ø =
AVERAGE ( fact_pisa_scores[score_both] )

OECD-Durchschnitt Ø =
AVERAGE ( fact_pisa_scores[oecd_mean] )

Abweichung zum OECD-Schnitt =
[PISA Score Ø] - [OECD-Durchschnitt Ø]

Gender-Gap (Mädchen - Jungen) =
AVERAGE ( fact_pisa_scores[gender_gap] )

-- 2. GenAI-Ära Time Intelligence (Prä-KI 2022 -> Erste KI-Generation 2025)
PISA Score 2018 (Prä-COVID) =
CALCULATE ( [PISA Score Ø], dim_year[pisa_cycle_year] = 2018 )

PISA Score 2022 (Prä-ChatGPT) =
CALCULATE ( [PISA Score Ø], dim_year[pisa_cycle_year] = 2022 )

PISA Score 2025 (GenAI-Ära) =
CALCULATE ( [PISA Score Ø], dim_year[pisa_cycle_year] = 2025 )

COVID-Schock (2018 -> 2022) =
[PISA Score 2022 (Prä-ChatGPT)] - [PISA Score 2018 (Prä-COVID)]

GenAI-Ära Veränderung (2022 -> 2025) =
[PISA Score 2025 (GenAI-Ära)] - [PISA Score 2022 (Prä-ChatGPT)]

-- 3. KI & Bildung Kennzahlen (Eurostat 2025, Microsoft H2 2025, Stanford/CSET)
Globale GenAI-Adoption (%) Ø =
AVERAGE ( fact_ai_education[ai_adoption_pct] )

Lernende GenAI Gesamt (EU %) Ø =
AVERAGE ( fact_ai_education[eu_stud_ai_any] )

Lernende GenAI Formale Bildung (EU %) Ø =
AVERAGE ( fact_ai_education[eu_stud_ai_edu] )

Schatten-KI-Lücke in der Bildung (PP) =
AVERAGE ( fact_ai_education[shadow_ai_gap_pp] )

KI-Bildungsgraben Hoch vs. Niedrig (PP) =
AVERAGE ( fact_ai_education[ai_education_divide_pp] )

KI-Publikationen pro Mio. Einw. Ø =
AVERAGE ( fact_ai_education[ai_pubs_per_mio] )

KI-Fachkräfteanteil (%) Ø =
AVERAGE ( fact_ai_education[ai_workforce_pct] )

-- 4. Makroökonomie & Dynamisches Ranking
BIP pro Kopf (PPP $) Ø =
AVERAGE ( fact_macro_indicators[gdp_per_capita_ppp] )

Bildungsausgaben (% BIP) Ø =
AVERAGE ( fact_macro_indicators[edu_exp_pct_gdp] )

HDI Ø =
AVERAGE ( fact_macro_indicators[hdi] )

Gini-Index Ø =
AVERAGE ( fact_macro_indicators[gini_index] )

Länderrang (Dynamisch) =
IF (
    HASONEVALUE ( dim_country[country_name_de] ),
    RANKX ( ALLSELECTED ( dim_country[country_name_de] ), [PISA Score Ø], , DESC, DENSE )
)

-- 5. Prediction (ML-Prognose 2028)
PISA Prognose 2028 =
AVERAGE ( fact_predictions[predicted_2028] )

Prognostizierte Veränderung (2025 -> 2028) =
AVERAGE ( fact_predictions[delta_vs_latest] )
"""

POWERBI_GUIDE_MD = """\
# Power BI Desktop Integrations-Leitfaden (KI & Bildung — PISA BI Projekt)

Unsere Python-ETL-Pipeline exportiert das bereinigte **Star Schema** direkt als Power-BI-fertige CSV-Tabellen in `powerbi/star_schema/`.

## 1. Datenimport in Power BI Desktop
Lade alle Dateien aus `powerbi/star_schema/`:
- **Dimensionen:** `dim_country.csv`, `dim_year.csv`, `dim_subject.csv`
- **Fakten:** `fact_pisa_scores.csv`, `fact_ai_education.csv`, `fact_macro_indicators.csv`, `fact_covid_closures.csv`, `fact_predictions.csv`

## 2. Beziehungen im Datenmodell (Star Schema — 1:n / 1:1)
- `dim_country[country_key]` (1) -> `fact_pisa_scores[country_key]` (*)
- `dim_country[country_key]` (1) -> `fact_ai_education[country_key]` (1)
- `dim_country[country_key]` (1) -> `fact_macro_indicators[country_key]` (*)
- `dim_country[country_key]` (1) -> `fact_covid_closures[country_key]` (1)
- `dim_country[country_key]` (1) -> `fact_predictions[country_key]` (*)
- `dim_year[year_key]` (1) -> `fact_pisa_scores[year_key]` (*)
- `dim_year[year_key]` (1) -> `fact_macro_indicators[year_key]` (*)
- `dim_subject[subject_key]` (1) -> `fact_pisa_scores[subject_key]` (*)
- `dim_subject[subject_key]` (1) -> `fact_predictions[subject_key]` (*)

## 3. DAX-Measures einfügen
Kopiere die vorbereiteten Measures aus `powerbi/dax_measures.dax` in eine dedizierte Measure-Tabelle (`_Kennzahlen`).
"""


def load_warehouse(tables: Dict[str, pd.DataFrame], audit: Dict) -> Path:
    WAREHOUSE_DIR.mkdir(parents=True, exist_ok=True)
    PARQUET_DIR.mkdir(parents=True, exist_ok=True)
    POWERBI_CSV_DIR.mkdir(parents=True, exist_ok=True)

    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(DB_PATH)
    try:
        for table_name, df in tables.items():
            df.to_sql(table_name, conn, if_exists="replace", index=False)
            logger.info("Loaded SQLite table %-24s (%d rows)", table_name, len(df))

        cur = conn.cursor()
        index_stmts = [
            "CREATE UNIQUE INDEX idx_dim_country_iso3 ON dim_country(iso3);",
            "CREATE UNIQUE INDEX idx_dim_country_key ON dim_country(country_key);",
            "CREATE UNIQUE INDEX idx_dim_year_key ON dim_year(year_key);",
            "CREATE UNIQUE INDEX idx_dim_subject_code ON dim_subject(subject_code);",
            "CREATE INDEX idx_fact_pisa_lookup ON fact_pisa_scores(year, subject_code, iso3);",
            "CREATE INDEX idx_fact_pisa_country ON fact_pisa_scores(country_key);",
            "CREATE UNIQUE INDEX idx_fact_ai_iso3 ON fact_ai_education(iso3);",
            "CREATE INDEX idx_fact_macro_lookup ON fact_macro_indicators(iso3, year);",
            "CREATE INDEX idx_fact_covid_iso3 ON fact_covid_closures(iso3);",
            "CREATE INDEX idx_mart_wide_lookup ON mart_pisa_wide(year, iso3);",
        ]
        for stmt in index_stmts:
            cur.execute(stmt)
        conn.commit()
    finally:
        conn.close()

    for table_name, df in tables.items():
        df.to_parquet(PARQUET_DIR / f"{table_name}.parquet", index=False)
        df.to_csv(POWERBI_CSV_DIR / f"{table_name}.csv", index=False, encoding="utf-8-sig")

    (POWERBI_DIR / "dax_measures.dax").write_text(DAX_MEASURES, encoding="utf-8")
    (POWERBI_DIR / "POWERBI_ANLEITUNG.md").write_text(POWERBI_GUIDE_MD, encoding="utf-8")
    (WAREHOUSE_DIR / "etl_audit.json").write_text(
        json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    logger.info("Warehouse & Power BI pack successfully built at %s", DB_PATH)
    return DB_PATH


def save_predictions_to_warehouse(pred_df: pd.DataFrame, model_summary: Dict) -> None:
    conn = sqlite3.connect(DB_PATH)
    try:
        pred_df.to_sql("fact_predictions", conn, if_exists="replace", index=False)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_fact_pred_lookup ON fact_predictions(iso3, subject_code);")
        conn.commit()
    finally:
        conn.close()

    pred_df.to_parquet(PARQUET_DIR / "fact_predictions.parquet", index=False)
    pred_df.to_csv(POWERBI_CSV_DIR / "fact_predictions.csv", index=False, encoding="utf-8-sig")
    (WAREHOUSE_DIR / "ml_summary.json").write_text(
        json.dumps(model_summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    logger.info("Saved fact_predictions (%d rows) to warehouse & Power BI pack", len(pred_df))
