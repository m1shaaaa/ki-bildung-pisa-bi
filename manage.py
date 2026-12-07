#!/usr/bin/env python
"""Django's command-line utility for administrative tasks (KI & Bildung — PISA BI Lab)."""
import os
import sys


def main() -> None:
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Django konnte nicht importiert werden. Bitte virtuelle Umgebung aktivieren "
            "und 'pip install -r requirements.txt' ausführen."
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
