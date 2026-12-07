"""
ETL Stage 1: EXTRACT
Fetches 8 real-world heterogeneous data sources across 4 distinct technical formats:
  1. OECD PISA Scores (2000-2025, Math/Reading/Science x Both/Boys/Girls) -> CSV (OWID / OECD)
  2. Eurostat GenAI in Education (isoc_ai_iaiu, 2025) -> REST API (JSON-STAT 2.0)
  3. Microsoft AI Diffusion Report H2 2025 & Stanford HAI -> REST API (JSON)
  4. Stanford / CSET Annual AI Scholarly Publications (2010-2024) -> CSV (OWID)
  5. World Bank Macroeconomic & Education Indicators -> REST API (JSON)
  6. World Bank Country & Region Classification -> REST API (XML)
  7. Oxford OxCGRT COVID-19 School Closures (2020-2022 daily) -> Time-Series CSV (OWID)
  8. UNDP Human Development Index (HDI) -> CSV (OWID)

All raw artifacts are persisted verbatim into data/raw/{csv,json,xml}/ for full auditability.
"""
from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

import requests

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [EXTRACT] %(levelname)s: %(message)s",
)
logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
RAW_CSV_DIR = RAW_DIR / "csv"
RAW_JSON_DIR = RAW_DIR / "json"
RAW_XML_DIR = RAW_DIR / "xml"

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "PISA-AI-BI-Masterkurs-ETL/2.0 (Hochschule Esslingen BI Lab)"})

PISA_SUBJECTS = ["mathematics", "reading", "science"]
PISA_SEXES = ["both", "boys", "girls"]

WB_INDICATORS: Dict[str, str] = {
    "gdp_per_capita_ppp": "NY.GDP.PCAP.PP.KD",
    "edu_exp_pct_gdp": "SE.XPD.TOTL.GD.ZS",
    "edu_exp_pct_gov": "SE.XPD.TOTL.GB.ZS",
    "internet_users_pct": "IT.NET.USER.ZS",
    "gini_index": "SI.POV.GINI",
    "population": "SP.POP.TOTL",
}


def ensure_dirs() -> None:
    for d in (RAW_CSV_DIR, RAW_JSON_DIR, RAW_XML_DIR):
        d.mkdir(parents=True, exist_ok=True)


def fetch_with_retry(url: str, timeout: int = 45, retries: int = 3) -> requests.Response:
    last_err = None
    for attempt in range(1, retries + 1):
        try:
            resp = SESSION.get(url, timeout=timeout)
            resp.raise_for_status()
            return resp
        except Exception as exc:
            last_err = exc
            logger.warning("Attempt %d/%d failed for %s: %s", attempt, retries, url, exc)
            time.sleep(1.5 * attempt)
    raise RuntimeError(f"Failed to fetch {url}: {last_err}")


def extract_pisa_csvs(force: bool = False) -> List[Dict]:
    """Source 1 (CSV): OECD PISA scores (2000-2025) across 3 subjects and 3 gender cuts."""
    records = []
    for subject in PISA_SUBJECTS:
        for sex in PISA_SEXES:
            filename = f"pisa_{subject}_{sex}.csv"
            out_path = RAW_CSV_DIR / filename
            url = (
                f"https://ourworldindata.org/grapher/academic-performance.csv"
                f"?sex={sex}&subject={subject}"
            )
            if out_path.exists() and not force:
                logger.info("Using cached %s", out_path.name)
            else:
                logger.info("Downloading PISA CSV: subject=%s, sex=%s", subject, sex)
                resp = fetch_with_retry(url)
                out_path.write_bytes(resp.content)
            line_count = max(0, len(out_path.read_text(encoding="utf-8").splitlines()) - 1)
            records.append(
                {
                    "source": "OECD PISA (via Our World in Data)",
                    "format": "CSV",
                    "file": str(out_path.relative_to(PROJECT_ROOT)),
                    "url": url,
                    "rows": line_count,
                }
            )
    return records


def extract_eurostat_genai_json(force: bool = False) -> Dict:
    """Source 2 (REST API JSON-STAT 2.0): Eurostat 2025 Generative AI usage (Students, Formal Education, AI Divide)."""
    out_path = RAW_JSON_DIR / "eurostat_genai_2025.json"
    url = (
        "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/isoc_ai_iaiu"
        "?format=JSON&lang=EN&time=2025&unit=PC_IND"
    )
    if out_path.exists() and not force:
        logger.info("Using cached %s", out_path.name)
        payload = json.loads(out_path.read_text(encoding="utf-8"))
    else:
        logger.info("Fetching Eurostat Official API (isoc_ai_iaiu, 2025 GenAI in Education)")
        resp = fetch_with_retry(url)
        payload = resp.json()
        out_path.write_text(json.dumps(payload), encoding="utf-8")
    return {
        "source": "Eurostat Official API (isoc_ai_iaiu — GenAI in Bildung & Gesellschaft 2025)",
        "format": "REST API (JSON-STAT 2.0)",
        "file": str(out_path.relative_to(PROJECT_ROOT)),
        "url": url,
        "rows": len(payload.get("value", {})),
    }


def extract_microsoft_ai_diffusion_json(force: bool = False) -> Dict:
    """Source 3 (REST API JSON): Microsoft AI Diffusion Report H2 2025 & Stanford HAI global AI adoption (147 countries)."""
    out_path = RAW_JSON_DIR / "microsoft_ai_diffusion_2025.json"
    url = "https://raw.githubusercontent.com/mfrashad/aiadoption/main/api/v1/countries.json"
    if out_path.exists() and not force:
        logger.info("Using cached %s", out_path.name)
        payload = json.loads(out_path.read_text(encoding="utf-8"))
    else:
        logger.info("Fetching Microsoft AI Diffusion Report H2 2025 JSON (147 countries)")
        resp = fetch_with_retry(url)
        payload = resp.json()
        out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return {
        "source": "Microsoft AI Diffusion Report H2 2025 / Stanford HAI (Global AI Adoption)",
        "format": "REST API (JSON)",
        "file": str(out_path.relative_to(PROJECT_ROOT)),
        "url": url,
        "rows": len(payload.get("countries", [])),
    }


def extract_ai_publications_csv(force: bool = False) -> Dict:
    """Source 4 (CSV): Stanford AI Index / CSET Annual Scholarly Publications on AI (180+ countries)."""
    out_path = RAW_CSV_DIR / "ai_scholarly_publications.csv"
    url = "https://ourworldindata.org/grapher/annual-scholarly-publications-on-artificial-intelligence.csv"
    if out_path.exists() and not force:
        logger.info("Using cached %s", out_path.name)
    else:
        logger.info("Downloading Stanford/CSET AI Scholarly Publications CSV")
        resp = fetch_with_retry(url)
        out_path.write_bytes(resp.content)
    line_count = max(0, len(out_path.read_text(encoding="utf-8").splitlines()) - 1)
    return {
        "source": "Stanford AI Index / CSET (Wissenschaftliche KI-Publikationen)",
        "format": "CSV",
        "file": str(out_path.relative_to(PROJECT_ROOT)),
        "url": url,
        "rows": line_count,
    }


def extract_worldbank_json(force: bool = False) -> List[Dict]:
    """Source 5 (REST API JSON): World Bank macro & education indicators (1998-2025)."""
    records = []
    for alias, code in WB_INDICATORS.items():
        out_path = RAW_JSON_DIR / f"wb_{alias}.json"
        base_url = (
            f"https://api.worldbank.org/v2/country/all/indicator/{code}"
            f"?format=json&date=1998:2025&per_page=10000"
        )
        if out_path.exists() and not force:
            logger.info("Using cached %s", out_path.name)
            data = json.loads(out_path.read_text(encoding="utf-8"))
        else:
            logger.info("Fetching World Bank JSON API: %s (%s)", alias, code)
            all_rows = []
            page = 1
            while True:
                url = f"{base_url}&page={page}"
                resp = fetch_with_retry(url)
                payload = resp.json()
                if not isinstance(payload, list) or len(payload) < 2 or payload[1] is None:
                    break
                meta, rows = payload[0], payload[1]
                all_rows.extend(rows)
                total_pages = int(meta.get("pages", 1))
                if page >= total_pages:
                    break
                page += 1
            data = {
                "indicator_alias": alias,
                "indicator_code": code,
                "fetched_at": datetime.now(timezone.utc).isoformat(),
                "source_url": base_url,
                "row_count": len(all_rows),
                "rows": all_rows,
            }
            out_path.write_text(json.dumps(data), encoding="utf-8")
        records.append(
            {
                "source": f"World Bank API ({code})",
                "format": "REST API (JSON)",
                "file": str(out_path.relative_to(PROJECT_ROOT)),
                "url": base_url,
                "rows": data["row_count"],
            }
        )
    return records


def extract_worldbank_countries_xml(force: bool = False) -> Dict:
    """Source 6 (REST API XML): Official World Bank country/region/income taxonomy."""
    out_path = RAW_XML_DIR / "wb_countries.xml"
    url = "https://api.worldbank.org/v2/country?format=xml&per_page=400"
    if out_path.exists() and not force:
        logger.info("Using cached %s", out_path.name)
    else:
        logger.info("Fetching World Bank Countries XML API")
        resp = fetch_with_retry(url)
        out_path.write_bytes(resp.content)
    xml_text = out_path.read_text(encoding="utf-8")
    approx_countries = xml_text.count("<wb:country ")
    return {
        "source": "World Bank Country Classification API",
        "format": "REST API (XML)",
        "file": str(out_path.relative_to(PROJECT_ROOT)),
        "url": url,
        "rows": approx_countries,
    }


def extract_covid_school_closures_csv(force: bool = False) -> Dict:
    """Source 7 (Time-Series CSV): Oxford OxCGRT COVID-19 daily school closures (2020-2022)."""
    out_path = RAW_CSV_DIR / "covid_school_closures.csv"
    url = "https://ourworldindata.org/grapher/school-closures-covid.csv"
    if out_path.exists() and not force:
        logger.info("Using cached %s", out_path.name)
    else:
        logger.info("Downloading Oxford OxCGRT COVID-19 School Closures CSV")
        resp = fetch_with_retry(url)
        out_path.write_bytes(resp.content)
    line_count = max(0, len(out_path.read_text(encoding="utf-8").splitlines()) - 1)
    return {
        "source": "Oxford OxCGRT COVID-19 School Closures (via OWID)",
        "format": "Time-Series CSV",
        "file": str(out_path.relative_to(PROJECT_ROOT)),
        "url": url,
        "rows": line_count,
    }


def extract_undp_hdi_csv(force: bool = False) -> Dict:
    """Source 8 (CSV): UNDP Human Development Index (HDI)."""
    out_path = RAW_CSV_DIR / "undp_hdi.csv"
    url = "https://ourworldindata.org/grapher/human-development-index.csv"
    if out_path.exists() and not force:
        logger.info("Using cached %s", out_path.name)
    else:
        logger.info("Downloading UNDP Human Development Index CSV")
        resp = fetch_with_retry(url)
        out_path.write_bytes(resp.content)
    line_count = max(0, len(out_path.read_text(encoding="utf-8").splitlines()) - 1)
    return {
        "source": "UNDP Human Development Index (via OWID)",
        "format": "CSV",
        "file": str(out_path.relative_to(PROJECT_ROOT)),
        "url": url,
        "rows": line_count,
    }


def run_extract(force: bool = False) -> Dict:
    ensure_dirs()
    manifest = {
        "extracted_at": datetime.now(timezone.utc).isoformat(),
        "sources": [],
    }
    manifest["sources"].extend(extract_pisa_csvs(force=force))
    manifest["sources"].append(extract_eurostat_genai_json(force=force))
    manifest["sources"].append(extract_microsoft_ai_diffusion_json(force=force))
    manifest["sources"].append(extract_ai_publications_csv(force=force))
    manifest["sources"].extend(extract_worldbank_json(force=force))
    manifest["sources"].append(extract_worldbank_countries_xml(force=force))
    manifest["sources"].append(extract_covid_school_closures_csv(force=force))
    manifest["sources"].append(extract_undp_hdi_csv(force=force))

    manifest_path = RAW_DIR / "extract_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    logger.info("Extract complete. Total source artifacts: %d", len(manifest["sources"]))
    return manifest


if __name__ == "__main__":
    run_extract(force=False)
