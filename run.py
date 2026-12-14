"""
Convenience entry point for KI & Bildung — Worldmap BI Lite (Django).
Usage:
  python run.py                   # Start on http://127.0.0.1:8050
  python run.py --port 8052       # Start on custom port
  python manage.py runserver      # Standard Django CLI also works directly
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
    parser = argparse.ArgumentParser(description="Start KI & Bildung — Worldmap BI Lite (Django)")
    parser.add_argument("--host", default="127.0.0.1", help="Host interface (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8050, help="Port number (default: 8050)")
    args = parser.parse_args()

    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    from django.core.management import execute_from_command_line

    print(f"\n  KI & Bildung — Worldmap BI Lite (Django) bereit unter: http://{args.host}:{args.port}\n")
    execute_from_command_line(["manage.py", "runserver", f"{args.host}:{args.port}", "--noreload"])


if __name__ == "__main__":
    main()
