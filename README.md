# KI & Bildung — Worldmap BI Lite (Branch `worldmap-lite`)

Abgespeckte **100-%-Python-BI-Version** des Projekts *„Wie verändert Künstliche Intelligenz die Bildung?“*, umgesetzt mit **Django 4.2 LTS** und der Python-Bibliothek **Plotly (`plotly.graph_objects`)** — **ohne eigenes JavaScript (`app.js`)**.

## Features
- **1 zentrale interaktive Weltkarte (gebaut in Python mit `plotly.graph_objects.Choropleth`)** mit **4 Live-Modi**:
  1. **PISA-Score (2000–2025)** — inkl. Fach- & Geschlechter-/Gender-Gap-Umschaltung
  2. **GenAI-Adoption (%)** — Microsoft AI Diffusion Report H2 2025
  3. **KI-Forschung (/Mio. Einw.)** — Stanford AI Index / CSET
  4. **Δ PISA 2022→2025** — Veränderung in der GenAI-Ära (Rot↔Grün um 0 zentriert)
- **Globale BI-Slicer als natives Django-GET-Formular:** PISA-Zyklus, Kompetenzbereich, Geschlecht, Weltregion, Einkommensgruppe & Ländergruppe (`OECD` / `EU-27` / `DACH` / `Nicht-OECD`).
- **4 dynamische KPI-Karten** serverseitig im Django-Template gerendert.
- **Reines Django ORM + Python Plotly:** Nur `Django` und `plotly` in `requirements.txt` — kein Pandas, kein NumPy, kein eigenes JS.

## Projektstruktur

```text
manage.py                              # Standard Django CLI
config/                                # Django Projekt-Konfiguration (settings.py, urls.py)
dashboard/
  ├── models.py                        # 6 Django-ORM-Modelle auf das SQLite Star Schema
  ├── services.py                      # Reines Django-ORM Query- & KPI-Backend
  ├── charts.py                        # Baut die Plotly-Choropleth-Weltkarte in reinem Python
  ├── views.py & urls.py               # Django Template-View (+ optionale JSON-API)
  ├── templates/dashboard/index.html   # Django-HTML-Template ({{ chart_html|safe }})
  └── static/dashboard/                # styles.css & lokales plotly-2.35.2.min.js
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
