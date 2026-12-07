"""
Single entry point to run the PISA BI Lab application.
Usage:
  .venv/bin/python run.py                  # Start BI web dashboard on http://127.0.0.1:8050
  .venv/bin/python run.py --rebuild-etl    # Re-run full ETL + ML pipeline before starting
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import uvicorn

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def main() -> None:
    parser = argparse.ArgumentParser(description="Start PISA BI Lab Python Web Application")
    parser.add_argument("--host", default="127.0.0.1", help="Host interface (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8050, help="Port number (default: 8050)")
    parser.add_argument("--rebuild-etl", action="store_true", help="Re-run ETL & ML training before launch")
    parser.add_argument("--force-download", action="store_true", help="Force fresh API/CSV downloads")
    args = parser.parse_args()

    db_path = PROJECT_ROOT / "data" / "warehouse" / "pisa_bi.db"
    ml_path = PROJECT_ROOT / "data" / "warehouse" / "ml_models.pkl"

    if args.rebuild_etl or not db_path.exists() or not ml_path.exists():
        print("Running ETL & Machine Learning pipeline...")
        from analytics.prediction import run_ml_pipeline
        from etl.run_etl import main as run_etl_main

        run_etl_main(force_extract=args.force_download)
        run_ml_pipeline()

    print(f"\n  PISA BI Lab Dashboard bereit unter: http://{args.host}:{args.port}\n")
    uvicorn.run("app.main:app", host=args.host, port=args.port, reload=False)


if __name__ == "__main__":
    main()
