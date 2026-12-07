"""
Single entry point to run the KI & Bildung — PISA BI Lab Django application.
Usage:
  python run.py                         # Start Django BI dashboard on http://127.0.0.1:8050
  python run.py --port 8051             # Start on custom port
  python run.py --rebuild-etl           # Re-run full ETL + ML pipeline before starting
  python manage.py runserver 8050       # Standard Django CLI also works directly!
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def main() -> None:
    parser = argparse.ArgumentParser(description="Start KI & Bildung — PISA BI Lab (Django)")
    parser.add_argument("--host", default="127.0.0.1", help="Host interface (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8050, help="Port number (default: 8050)")
    parser.add_argument("--rebuild-etl", action="store_true", help="Re-run ETL & ML training before launch")
    parser.add_argument("--force-download", action="store_true", help="Force fresh API/CSV downloads")
    args = parser.parse_args()

    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    import django

    django.setup()
    from django.core.management import call_command, execute_from_command_line

    db_path = PROJECT_ROOT / "data" / "warehouse" / "pisa_bi.db"
    ml_path = PROJECT_ROOT / "data" / "warehouse" / "ml_models.pkl"

    if args.rebuild_etl or not db_path.exists() or not ml_path.exists():
        call_command("run_etl", force_download=args.force_download)

    print(f"\n  PISA BI Lab (Django) bereit unter: http://{args.host}:{args.port}\n")
    execute_from_command_line(["manage.py", "runserver", f"{args.host}:{args.port}", "--noreload"])


if __name__ == "__main__":
    main()
