# KI & Bildung — Worldmap BI Lite (Branch `worldmap-lite`)

Abgespeckte, eigenständige **Django-BI-Version** des Projekts *„Wie verändert Künstliche Intelligenz die Bildung?“*, fokussiert ausschließlich auf die **interaktive Weltkarte** mit echten OECD-PISA- & KI-Daten aus dem vorbefüllten SQLite Star Schema (`data/warehouse/pisa_bi.db`).

## Features
- **1 zentrale Choropleth-Weltkarte (Plotly.js)** mit **4 Live-Modi**:
  1. **PISA-Score (2000–2025)** — inkl. Fach- & Geschlechter-/Gender-Gap-Umschaltung
  2. **GenAI-Adoption (%)** — Microsoft AI Diffusion Report H2 2025
  3. **KI-Forschung (/Mio. Einw.)** — Stanford AI Index / CSET
  4. **Δ PISA 2022→2025** — Veränderung in der GenAI-Ära
- **Globale BI-Slicer:** PISA-Zyklus, Kompetenzbereich, Geschlecht, Weltregion, Einkommensgruppe & Ländergruppe (`OECD` / `EU-27` / `DACH` / `Nicht-OECD`).
- **4 dynamische KPI-Karten** (Filter-Schnitt, Deutschland inkl. Weltrang, Spitzenreiter #1, OECD-Referenz).
- **Reines Django ORM:** Keine Data-Science-Pakete zum Ausführen nötig — einzige Abhängigkeit ist **Django 4.2 LTS**.

## Projektstruktur

```text
manage.py                              # Standard Django CLI
config/                                # Django Projekt-Konfiguration (settings.py, urls.py)
dashboard/
  ├── models.py                        # Django ORM Modelle auf das SQLite Star Schema
  ├── services.py                      # Reines Django-ORM Query- & KPI-Backend (/api/meta, /api/worldmap)
  ├── views.py & urls.py               # Template-View & 2 JSON-Endpunkte
  ├── templates/dashboard/index.html   # Single-Page Django Template
  └── static/dashboard/                # app.js, styles.css & lokales plotly-2.35.2.min.js
data/warehouse/pisa_bi.db              # Vorbefülltes SQLite Star Schema (1 MB, echte Daten)
```

## Schnellstart (30 Sekunden)

```bash
git clone -b worldmap-lite https://github.com/m1shaaaa/ki-bildung-pisa-bi.git
cd ki-bildung-pisa-bi
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python manage.py runserver 8052
```

Öffne im Browser: **http://127.0.0.1:8052**
