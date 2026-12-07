# Power BI Desktop Integrations-Leitfaden (KI & Bildung — PISA BI Projekt)

Unsere Python-ETL-Pipeline exportiert das bereinigte **Star Schema** direkt als Power-BI-fertige CSV-Tabellen in `powerbi/star_schema/`.

## 1. Datenimport in Power BI Desktop
Lade alle Dateien aus `powerbi/star_schema/`:
- **Dimensionen:** `dim_country.csv`, `dim_year.csv`, `dim_subject.csv`
- **Fakten:** `fact_pisa_scores.csv`, `fact_ai_education.csv`, `fact_macro_indicators.csv`, `fact_covid_closures.csv`, `fact_predictions.csv`

## 2. Beziehungen im Datenmodell (Star Schema — 1:n / 1:1)
- `dim_country[country_key]` (1) -> `fact_pisa_scores[country_key]` (*)
- `dim_country[country_key]` (1) -> `fact_ai_education[country_key]` (1)
- `dim_country[country_key]` (1) -> `fact_macro_indicators[country_key]` (*)
- `dim_country[country_key]` (1) -> `fact_covid_closures[country_key]` (1)
- `dim_country[country_key]` (1) -> `fact_predictions[country_key]` (*)
- `dim_year[year_key]` (1) -> `fact_pisa_scores[year_key]` (*)
- `dim_year[year_key]` (1) -> `fact_macro_indicators[year_key]` (*)
- `dim_subject[subject_key]` (1) -> `fact_pisa_scores[subject_key]` (*)
- `dim_subject[subject_key]` (1) -> `fact_predictions[subject_key]` (*)

## 3. DAX-Measures einfügen
Kopiere die vorbereiteten Measures aus `powerbi/dax_measures.dax` in eine dedizierte Measure-Tabelle (`_Kennzahlen`).
