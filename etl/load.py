"""
ETL Stage 3: LOAD
Persists the Dimensional Star Schema (including fact_ai_education) into:
  1. SQLite Analytical Data Warehouse (data/warehouse/pisa_bi.db) with indexes
  2. Columnar Parquet snapshots (data/warehouse/parquet/*.parquet)
  3. Star Schema CSV exports (data/warehouse/csv/*.csv)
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
CSV_EXPORT_DIR = WAREHOUSE_DIR / "csv"
DB_PATH = WAREHOUSE_DIR / "pisa_bi.db"


def load_warehouse(tables: Dict[str, pd.DataFrame], audit: Dict) -> Path:
    WAREHOUSE_DIR.mkdir(parents=True, exist_ok=True)
    PARQUET_DIR.mkdir(parents=True, exist_ok=True)
    CSV_EXPORT_DIR.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(DB_PATH)
    try:
        for table_name, df in tables.items():
            df.to_sql(table_name, conn, if_exists="replace", index=False)
            logger.info("Loaded SQLite table %-24s (%d rows)", table_name, len(df))

        cur = conn.cursor()
        index_stmts = [
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_dim_country_iso3 ON dim_country(iso3);",
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_dim_country_key ON dim_country(country_key);",
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_dim_year_key ON dim_year(year_key);",
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_dim_subject_code ON dim_subject(subject_code);",
            "CREATE INDEX IF NOT EXISTS idx_fact_pisa_lookup ON fact_pisa_scores(year, subject_code, iso3);",
            "CREATE INDEX IF NOT EXISTS idx_fact_pisa_country ON fact_pisa_scores(country_key);",
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_fact_ai_iso3 ON fact_ai_education(iso3);",
            "CREATE INDEX IF NOT EXISTS idx_fact_macro_lookup ON fact_macro_indicators(iso3, year);",
            "CREATE INDEX IF NOT EXISTS idx_fact_covid_iso3 ON fact_covid_closures(iso3);",
            "CREATE INDEX IF NOT EXISTS idx_mart_wide_lookup ON mart_pisa_wide(year, iso3);",
        ]
        for stmt in index_stmts:
            cur.execute(stmt)
        conn.commit()
    finally:
        conn.close()

    for table_name, df in tables.items():
        df.to_parquet(PARQUET_DIR / f"{table_name}.parquet", index=False)
        df.to_csv(CSV_EXPORT_DIR / f"{table_name}.csv", index=False, encoding="utf-8-sig")

    (WAREHOUSE_DIR / "etl_audit.json").write_text(
        json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    logger.info("Python Data Warehouse successfully built at %s", DB_PATH)
    return DB_PATH


def save_predictions_to_warehouse(pred_df: pd.DataFrame, model_summary: Dict) -> None:
    CSV_EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    try:
        pred_df.to_sql("fact_predictions", conn, if_exists="replace", index=False)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_fact_pred_lookup ON fact_predictions(iso3, subject_code);")
        conn.commit()
    finally:
        conn.close()

    pred_df.to_parquet(PARQUET_DIR / "fact_predictions.parquet", index=False)
    pred_df.to_csv(CSV_EXPORT_DIR / "fact_predictions.csv", index=False, encoding="utf-8-sig")
    (WAREHOUSE_DIR / "ml_summary.json").write_text(
        json.dumps(model_summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    logger.info("Saved fact_predictions (%d rows) to SQLite, Parquet & CSV warehouse", len(pred_df))
