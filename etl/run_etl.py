"""
Orchestrates the complete ETL pipeline:
  1. Extract (8 heterogeneous real sources: CSV, REST JSON-STAT 2.0, REST JSON, REST XML)
  2. Transform (Cleaning, ISO-3 harmonization, Star Schema modeling, DQ audit)
  3. Load (SQLite Data Warehouse, Parquet & Star Schema CSV exports)
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from etl.extract import run_extract
from etl.load import load_warehouse
from etl.transform import run_transform


def main(force_extract: bool = False) -> None:
    run_extract(force=force_extract)
    tables, audit = run_transform()
    load_warehouse(tables, audit)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run PISA BI ETL Pipeline")
    parser.add_argument("--force", action="store_true", help="Re-download raw sources even if cached")
    args = parser.parse_args()
    main(force_extract=args.force)
