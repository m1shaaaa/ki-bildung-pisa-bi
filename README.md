# KI & Bildung — PISA Business Intelligence & Analytics Plattform (2000–2028)

Vollständige **Django-Python-BI-Lösung** mit interaktivem 6-Seiten-Web-Frontend zur zentralen Forschungsfrage:
**„Wie verändert Künstliche Intelligenz die weltweite Bildung?“** — empirisch untersucht durch die Verknüpfung von **OECD PISA (2000–2025, inkl. Prä-ChatGPT 2022 → erste GenAI-Ära 2025)** mit **Eurostat 2025 (`isoc_ai_iaiu`: GenAI in formaler Bildung)**, **Microsoft AI Diffusion Report H2 2025**, **Stanford/CSET KI-Forschungsdaten** und **World Bank / UNDP**.

Konzipiert nach allen Kriterien des **BI Lab Masterkurs (Hochschule Esslingen)** — umgesetzt als vollständige **Django-End-to-End-BI-Plattform** (Django ORM auf SQLite Star Schema, Django Templates, JSON-API-Views, Custom Management Command `run_etl`, SciPy-Statistik, Scikit-Learn ML & Plotly.js-Dashboard).

---

## 1. Überprüfbare Master-Leitthese & Empirische Ergebnisse

> **Master-Leitthese:** *„Generative KI wirkt kurzfristig als Turbo für die schulischen PISA-Leistungen (2022→2025) und gleicht Bildungsdefizite aus — doch empirisch korreliert ungesteuerte GenAI-Nutzung kurzfristig negativ mit dem PISA-Trend, vergrößert den KI-Bildungsgraben (+41,7 PP), während erst starke MINT-Fundamente erfolgreiche KI-Ökosysteme ermöglichen.“*

| Teilthese | Fragestellung | Empirischer Befund (2022 → 2025) | Urteil |
|---|---|---|---|
| **H1 (KI-Boost)** | Führt höhere GenAI-Nutzung zu steigenden PISA-Scores 2022→2025? | Europa (Eurostat Lernende): $r = -0{,}37$ ($p = 0{,}036$, Lesen sogar $r = -0{,}39$, $p = 0{,}027$); Global (Microsoft): $\rho = -0{,}27$ (Mathe $-0{,}34$). Kurzfristig kein Lern-Turbo (Cognitive Offloading / fehlende Didaktik). | **FALSIFIZIERT** |
| **H2 (KI-Ökosystem)** | Bilden starke PISA-Kompetenzen die Basis für KI-Adoption & KI-Forschung? | KI-Publikationen/Mio. ($\log_{10}$, Stanford/CSET) vs. PISA 2025: $r = +0{,}78$ (Mathe $r = +0{,}80$, $R^2 = 64{,}5\,\%$); Globale GenAI-Adoption vs. PISA: $r = +0{,}68$ ($\rho = +0{,}73$). | **VERIFIZIERT** |
| **H3 (KI-Graben & Schatten-KI)** | Vergrößert KI den Bildungsgraben & entsteht „Schatten-KI“ in Schulen? | Hoch- vs. Niedriggebildete (25–54 J.): **+41,7 PP Kluft** (59,6 % vs. 17,9 %). **Deutschland-Alarm:** 64,8 % der Lernenden nutzen GenAI, aber nur **29,1 % für formale Bildung** (Platz 35/35 in Europa · **+35,7 PP Schatten-KI-Lücke**!). | **VERIFIZIERT** |
| **H4 (Budget-Mythos)** | Führen höhere Bildungsausgaben (% BIP) linear zu Top-Bildung? | Global $r = +0{,}20$ ($p = 0{,}076$, n.s.), OECD $r = -0{,}05$. HDI ($r = +0{,}86$), Log-BIP ($R^2 = 68{,}6\,\%$) & Gini ($r = -0{,}48$) dominieren. | **FALSIFIZIERT** |

---

## 2. 8 Echte, Heterogene Datenquellen (4 Formate)

1. **OECD PISA (2000–2025)** — *CSV* (9 Dateien: Mathematik, Lesen, Naturwissenschaften × Gesamt/Jungen/Mädchen; inkl. 2022 Prä-KI & 2025 KI-Ära)
2. **Eurostat Official API (`isoc_ai_iaiu`, 2025)** — *REST API (JSON-STAT 2.0)* (GenAI in formaler Bildung `I_IUAIFE`, Lernende `STUD`, Jugend 16–24, Bildungs-Divide über 37 europäische Länder)
3. **Microsoft AI Diffusion Report H2 2025 & Stanford HAI** — *REST API (JSON)* (147 Länder: Globale GenAI-Adoption %, KI-Fachkräfte %, KI-Forscher %, bezahlte KI %)
4. **Stanford AI Index / CSET KI-Publikationen (2010–2024)** — *CSV* (180+ Länder: KI-Publikationen pro Mio. Einwohner & Wachstum)
5. **World Bank Open Data** — *REST API (JSON)* (BIP pro Kopf PPP, Bildungsausgaben % BIP & % Staat, Internet %, Gini, Bevölkerung)
6. **World Bank Länderklassifikation** — *REST API (XML)* (Regionen, Einkommensgruppen, Koordinaten, OECD/EU-27/DACH)
7. **Oxford OxCGRT COVID-19 Schulschließungen (2020–2022)** — *Zeitreihen-CSV* (Kontrollvariable zur Trennung von COVID-Schock & GenAI-Ära)
8. **UNDP Human Development Index (HDI)** — *CSV*

---

## 3. Die 6 Interaktiven BI-Berichtsseiten

1. **Executive Overview:** Weltkarte (inkl. KI-Kontext im Hover), 5 KPIs, Top-15/Bottom-12-Ranking & Zeitreihen 2000–2025 mit markierter **COVID-** & **GenAI-Ära**.
2. **KI & Bildung (AI Impact):** 5 KI-Bildungs-KPIs, 3-Modi-Weltkarte (GenAI-Adoption %, KI-Forschung/Mio., Δ PISA 2022→2025), **Schatten-KI-Chart (Europa)**, **KI-Bildungsgraben (Dumbbell-Chart)** & **4-Quadranten KI-Ökosystem-Matrix**.
3. **Thesen-Prüfung (KI × PISA):** Live berechnete Hypothesentests (H1–H4) mit interaktiven Umschaltern & Verifiziert/Falsifiziert-Urteilen.
4. **Drilldown & Vergleich:** Klickbare Treemap (`Welt → Region → Land`), Regional-Boxplot & Multi-Länder-Benchmark (Standard: DACH vs. Estland, Singapur, Südkorea).
5. **ML Prediction & What-If Simulator:** 5-Fold GroupKFold Benchmark (Random Forest $R^2 = 70{,}3\,\%$), Permutation Importance (**KI-Forschungsintensität #3 Treiber mit 12 %!**), Walk-Forward 2025 Validierung ($R^2 = 91{,}3\,\%$), **PISA 2028 Prognose** inkl. 90 %-KI & Live-**What-If Policy/KI-Simulator**.
6. **Datenmodell & ETL:** Klickbares Star-Schema-SVG (inkl. `fact_ai_education`), Quellen- & DQ-Audit, Live-Tabellen-Explorer & 1-Klick-CSV-Export aller Star-Schema-Tabellen aus dem Python Data Warehouse.

---

## 4. Architektur (Django als zentrales Framework)

```text
manage.py                     # Standard Django CLI (runserver, run_etl, check)
config/                       # Django-Projektkonfiguration (settings.py, urls.py, wsgi.py, asgi.py)
dashboard/                    # Zentrale Django-App
  ├── models.py               # Django ORM-Modelle für alle 8 Star-Schema-Tabellen (SQLite)
  ├── services.py             # BI-Analytics-, KPI-, Statistik- & ML-Service-Layer
  ├── views.py & urls.py      # Django Template-View & 11 JSON-/CSV-API-Endpunkte
  ├── admin.py                # Django Admin-Ansicht für das Star Schema
  ├── management/commands/    # Custom Django Command: `python manage.py run_etl`
  ├── templates/dashboard/    # Django HTML-Template (`index.html` mit `{% static %}`)
  └── static/dashboard/       # Plotly.js, app.js & styles.css
etl/                          # Python ETL-Pipeline (8 Live-Quellen -> SQLite, Parquet & CSV)
analytics/                    # Hypothesentests (SciPy) & ML-Prognose 2028 (Scikit-Learn)
```

---

## 5. Installation & Starten

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Django BI-Dashboard direkt mit vorbefülltem Data Warehouse starten:
python manage.py runserver 8050
# (alternativ auch: python run.py --port 8050)

# Optional: ETL-Pipeline & ML-Training komplett frisch über Django ausführen:
python manage.py run_etl --force-download
```

Öffne im Browser: **http://127.0.0.1:8050** (Port beliebig wählbar, z. B. `8051`).
