"""Custom Django management command: `python manage.py run_etl [--force-download]`."""
from __future__ import annotations

from django.core.management.base import BaseCommand

from analytics.prediction import run_ml_pipeline
from etl.run_etl import main as run_etl_main


class Command(BaseCommand):
    help = "Führt die vollständige ETL-Pipeline (8 Quellen -> SQLite Star Schema) & das ML-Training aus."

    def add_arguments(self, parser) -> None:
        parser.add_argument(
            "--force-download",
            action="store_true",
            help="Lädt alle Rohdaten erneut von den externen Live-APIs/CSVs herunter.",
        )

    def handle(self, *args, **options) -> None:
        force = bool(options["force_download"])
        self.stdout.write(self.style.NOTICE("Starte ETL-Pipeline & Machine-Learning-Training..."))
        run_etl_main(force_extract=force)
        run_ml_pipeline()
        self.stdout.write(self.style.SUCCESS("ETL-Pipeline & ML-Modelle erfolgreich aktualisiert."))
