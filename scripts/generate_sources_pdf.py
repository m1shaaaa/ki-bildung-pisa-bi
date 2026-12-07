"""
Generates a clean, professor-ready German PDF overview of all 8 heterogeneous data sources
(with clickable hyperlinks) used in the "KI & Bildung — PISA BI Lab" project.
Output: Quellenuebersicht_KI_und_Bildung_PISA_BI.pdf
"""
from __future__ import annotations

from datetime import date
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUT_PDF = PROJECT_ROOT / "Quellenuebersicht_KI_und_Bildung_PISA_BI.pdf"

NAVY = colors.HexColor("#0f2942")
CRIMSON = colors.HexColor("#c83e3b")
TEAL = colors.HexColor("#0d9488")
SLATE_900 = colors.HexColor("#0f172a")
SLATE_600 = colors.HexColor("#475569")
SLATE_200 = colors.HexColor("#cbd5e1")
BG_LIGHT = colors.HexColor("#f8fafc")
LINK_BLUE = colors.HexColor("#1d4ed8")


def link(url: str, label: str | None = None) -> str:
    safe_url = url.replace("&", "&amp;")
    txt = (label or url).replace("&", "&amp;")
    return f'<font color="#1d4ed8"><u><link href="{safe_url}">{txt}</link></u></font>'


def build_pdf() -> Path:
    doc = SimpleDocTemplate(
        str(OUT_PDF),
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        title="Datenquellen-Übersicht — KI & Bildung (PISA BI Projekt)",
        author="BI Lab Masterkurs — Hochschule Esslingen",
    )

    base = getSampleStyleSheet()
    s_eyebrow = ParagraphStyle(
        "Eyebrow", parent=base["Normal"], fontName="Helvetica-Bold",
        fontSize=8.5, textColor=CRIMSON, spaceAfter=2, leading=11,
    )
    s_title = ParagraphStyle(
        "Title", parent=base["Normal"], fontName="Helvetica-Bold",
        fontSize=16.5, textColor=NAVY, spaceAfter=4, leading=20,
    )
    s_subtitle = ParagraphStyle(
        "Subtitle", parent=base["Normal"], fontName="Helvetica",
        fontSize=9.5, textColor=SLATE_600, spaceAfter=8, leading=13,
    )
    s_h2 = ParagraphStyle(
        "H2", parent=base["Normal"], fontName="Helvetica-Bold",
        fontSize=11.5, textColor=NAVY, spaceBefore=10, spaceAfter=5, leading=14,
    )
    s_body = ParagraphStyle(
        "Body", parent=base["Normal"], fontName="Helvetica",
        fontSize=8.8, textColor=SLATE_900, spaceAfter=4, leading=12.5,
    )
    s_cell = ParagraphStyle(
        "Cell", parent=base["Normal"], fontName="Helvetica",
        fontSize=7.8, textColor=SLATE_900, leading=10.5,
    )
    s_cell_bold = ParagraphStyle(
        "CellBold", parent=s_cell, fontName="Helvetica-Bold", textColor=NAVY,
    )
    s_th = ParagraphStyle(
        "TH", parent=base["Normal"], fontName="Helvetica-Bold",
        fontSize=8.2, textColor=colors.white, leading=10.5,
    )
    s_foot = ParagraphStyle(
        "Foot", parent=base["Normal"], fontName="Helvetica",
        fontSize=7.5, textColor=SLATE_600, leading=10,
    )

    story = []

    # Header Block
    story.append(Paragraph("BI LAB MASTERKURS · DATENQUELLEN-ÜBERSICHT (MIT DIREKT-LINKS)", s_eyebrow))
    story.append(Paragraph("Wie verändert Künstliche Intelligenz die Bildung?", s_title))
    story.append(Paragraph(
        f"Business-Intelligence-Projekt auf Basis von OECD PISA (2000–2025) &amp; aktuellen KI-Bildungsdaten · "
        f"Stand: {date.today().strftime('%d.%m.%Y')} · 8 heterogene Quellen (CSV, REST JSON, REST JSON-STAT 2.0, REST XML)",
        s_subtitle,
    ))
    story.append(HRFlowable(width="100%", thickness=1.5, color=NAVY, spaceAfter=8))

    # Intro / Thesis Box
    story.append(Paragraph(
        "<b>Überprüfbare Leitthese:</b> „Generative KI wirkt kurzfristig als Turbo für die schulischen PISA-Leistungen "
        "(2022→2025) und gleicht Bildungsdefizite aus — doch empirisch korreliert ungesteuerte GenAI-Nutzung kurzfristig "
        "negativ mit dem PISA-Trend, vergrößert den KI-Bildungsgraben (+41,3 PP), während erst starke MINT-Fundamente "
        "erfolgreiche KI-Ökosysteme ermöglichen.“",
        s_body,
    ))
    story.append(Spacer(1, 3 * mm))

    # Section 1: All 8 integrated heterogeneous sources
    story.append(Paragraph("1. Alle 8 im ETL-Prozess integrierten Datenquellen (klickbare Direkt-Links)", s_h2))

    sources_rows = [
        [
            Paragraph("#", s_th),
            Paragraph("Datenquelle &amp; Anbieter", s_th),
            Paragraph("Format &amp; Umfang", s_th),
            Paragraph("Enthaltene Kennzahlen &amp; Direkt-Links", s_th),
        ],
        [
            Paragraph("<b>1</b>", s_cell_bold),
            Paragraph("<b>OECD PISA (2000–2025)</b><br/>OECD / Our World in Data", s_cell),
            Paragraph("<b>CSV</b> (9 Dateien)<br/>96 Länder · 2.127 Fakten", s_cell),
            Paragraph(
                "Mathematik, Lesen &amp; Naturwissenschaften (Gesamt, Jungen, Mädchen; inkl. Prä-KI 2022 → GenAI-Ära 2025).<br/>"
                "• Portal: " + link("https://ourworldindata.org/grapher/academic-performance", "ourworldindata.org/grapher/academic-performance") + "<br/>"
                "• CSV Mathe: " + link("https://ourworldindata.org/grapher/academic-performance.csv?sex=both&subject=mathematics", "academic-performance.csv?subject=mathematics") + "<br/>"
                "• CSV Lesen: " + link("https://ourworldindata.org/grapher/academic-performance.csv?sex=both&subject=reading", "academic-performance.csv?subject=reading") + "<br/>"
                "• CSV NaWi: " + link("https://ourworldindata.org/grapher/academic-performance.csv?sex=both&subject=science", "academic-performance.csv?subject=science") + "<br/>"
                "• Primärquelle OECD: " + link("https://www.oecd.org/en/about/programmes/pisa/pisa-data.html", "oecd.org/en/about/programmes/pisa/pisa-data.html"),
                s_cell,
            ),
        ],
        [
            Paragraph("<b>2</b>", s_cell_bold),
            Paragraph("<b>Eurostat Official API</b><br/>Datensatz <i>isoc_ai_iaiu</i> (2025)", s_cell),
            Paragraph("<b>REST API<br/>(JSON-STAT 2.0)</b><br/>13.162 Werte · 37 Länder", s_cell),
            Paragraph(
                "Offizielle EU-Erhebung zur Nutzung generativer KI nach Zweck (<b>Formale Bildung I_IUAIFE</b>, Privat, Beruf), "
                "Zielgruppe (<b>Lernende STUD</b>, Jugend 16–24, Gesamt) &amp; Bildungsniveau (KI-Bildungsgraben &amp; Schatten-KI).<br/>"
                "• API-Link: " + link("https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/isoc_ai_iaiu?format=JSON&lang=EN&time=2025&unit=PC_IND", "ec.europa.eu/eurostat/api/.../isoc_ai_iaiu (JSON 2025)") + "<br/>"
                "• Datenbank-Portal: " + link("https://ec.europa.eu/eurostat/de/data/database", "ec.europa.eu/eurostat/de/data/database"),
                s_cell,
            ),
        ],
        [
            Paragraph("<b>3</b>", s_cell_bold),
            Paragraph("<b>Microsoft AI Diffusion Report H2 2025</b><br/>Microsoft AI Economy Inst. / Stanford HAI", s_cell),
            Paragraph("<b>REST API (JSON)</b><br/>147 Länder global<br/>(74 PISA-Länder)", s_cell),
            Paragraph(
                "Globale bevölkerungsnormierte <b>GenAI-Adoption (%)</b>, bezahlte KI-Nutzung (%), KI-Fachkräfteanteil (%) &amp; KI-Forscher (%).<br/>"
                "• JSON-API: " + link("https://raw.githubusercontent.com/mfrashad/aiadoption/main/api/v1/countries.json", "github.com/mfrashad/aiadoption/.../countries.json") + "<br/>"
                "• Original-Report: " + link("https://www.microsoft.com/en-us/corporate-responsibility/topics/ai-economy-institute/reports/global-ai-adoption-2025/", "microsoft.com/.../global-ai-adoption-2025"),
                s_cell,
            ),
        ],
        [
            Paragraph("<b>4</b>", s_cell_bold),
            Paragraph("<b>Stanford AI Index / CSET</b><br/>KI-Publikationen (via OWID)", s_cell),
            Paragraph("<b>CSV</b><br/>1.613 Zeilen · 180+ Länder<br/>(2010–2024)", s_cell),
            Paragraph(
                "Jährliche wissenschaftliche KI-Fachpublikationen pro Land (im ETL normiert pro Mio. Einwohner + Wachstum 2018→2024).<br/>"
                "• CSV-Link: " + link("https://ourworldindata.org/grapher/annual-scholarly-publications-on-artificial-intelligence.csv", "ourworldindata.org/.../annual-scholarly-publications-on-artificial-intelligence.csv"),
                s_cell,
            ),
        ],
        [
            Paragraph("<b>5</b>", s_cell_bold),
            Paragraph("<b>World Bank Open Data API v2</b><br/>Bildungsfinanzierung &amp; Makro", s_cell),
            Paragraph("<b>REST API (JSON)</b><br/>6 Indikatoren · 1998–2025<br/>je 7.448 Zeilen", s_cell),
            Paragraph(
                "Bildungsausgaben % BIP (<i>SE.XPD.TOTL.GD.ZS</i>) &amp; % Staat (<i>SE.XPD.TOTL.GB.ZS</i>), BIP/Kopf PPP (<i>NY.GDP.PCAP.PP.KD</i>), "
                "Internetnutzung % (<i>IT.NET.USER.ZS</i>), Gini-Index (<i>SI.POV.GINI</i>), Bevölkerung (<i>SP.POP.TOTL</i>).<br/>"
                "• Beispiel-API (Bildung % BIP): " + link("https://api.worldbank.org/v2/country/all/indicator/SE.XPD.TOTL.GD.ZS?format=json&date=1998:2025", "api.worldbank.org/v2/.../SE.XPD.TOTL.GD.ZS?format=json") + "<br/>"
                "• Beispiel-API (BIP PPP): " + link("https://api.worldbank.org/v2/country/all/indicator/NY.GDP.PCAP.PP.KD?format=json&date=1998:2025", "api.worldbank.org/v2/.../NY.GDP.PCAP.PP.KD?format=json"),
                s_cell,
            ),
        ],
        [
            Paragraph("<b>6</b>", s_cell_bold),
            Paragraph("<b>World Bank Country API v2</b><br/>Länder- &amp; Regions-Stammdaten", s_cell),
            Paragraph("<b>REST API (XML)</b><br/>296 Einträge → 96 Länder", s_cell),
            Paragraph(
                "Offizielle Hierarchie für Drilldowns: ISO-2/ISO-3, Weltregion, Einkommensgruppe (High/Middle/Low), Hauptstadt &amp; Geo-Koordinaten.<br/>"
                "• XML-API: " + link("https://api.worldbank.org/v2/country?format=xml&per_page=400", "api.worldbank.org/v2/country?format=xml&per_page=400"),
                s_cell,
            ),
        ],
        [
            Paragraph("<b>7</b>", s_cell_bold),
            Paragraph("<b>Oxford OxCGRT (via OWID)</b><br/>COVID-19 Schulschließungen", s_cell),
            Paragraph("<b>Zeitreihen-CSV</b><br/>199.060 Tageszeilen<br/>(2020–2022)", s_cell),
            Paragraph(
                "Tägliche Schulschließungsstufen (0–3), im ETL aggregiert auf Schließungswochen — Kontrollvariable zur Trennung von COVID-Schock vs. KI-Ära.<br/>"
                "• CSV-Link: " + link("https://ourworldindata.org/grapher/school-closures-covid.csv", "ourworldindata.org/grapher/school-closures-covid.csv"),
                s_cell,
            ),
        ],
        [
            Paragraph("<b>8</b>", s_cell_bold),
            Paragraph("<b>UNDP Human Development Index</b><br/>HDI (via OWID)", s_cell),
            Paragraph("<b>CSV</b><br/>6.604 Zeilen · 205 Länder", s_cell),
            Paragraph(
                "Ganzheitlicher Entwicklungsindex der Vereinten Nationen (Lebenserwartung, Bildungsjahre, Lebensstandard).<br/>"
                "• CSV-Link: " + link("https://ourworldindata.org/grapher/human-development-index.csv", "ourworldindata.org/grapher/human-development-index.csv"),
                s_cell,
            ),
        ],
    ]

    t1 = Table(sources_rows, colWidths=[8 * mm, 38 * mm, 31 * mm, 101 * mm], repeatRows=1)
    t1.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.4, SLATE_200),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BG_LIGHT]),
        ("TOPPADDING", (0, 0), (-1, -1), 4.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 4.5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4.5),
    ]))
    story.append(t1)
    story.append(PageBreak())

    # Section 2: Mapping to Professor's suggested sources
    story.append(Paragraph("2. Abgleich mit den empfohlenen Kurs-Datenquellen", s_h2))
    map_rows = [
        [
            Paragraph("Empfohlene Quelle", s_th),
            Paragraph("Status im Projekt", s_th),
            Paragraph("Konkrete Umsetzung / Unterschied &amp; Mehrwert", s_th),
        ],
        [
            Paragraph("<b>OECD PISA 2025</b><br/>(Hauptdatenquelle)", s_cell),
            Paragraph('<font color="#0d9488"><b>✓ Integriert</b></font>', s_cell),
            Paragraph(
                "Vollständige OECD-PISA-Länderzeitreihe <b>2000–2025</b> (inkl. Prä-KI 2022 &amp; KI-Ära 2025, 3 Fächer × Geschlecht). "
                "Ermöglicht historische Trends &amp; ML-Prognose 2028 (statt reinem 2025-Querschnitt).", s_cell,
            ),
        ],
        [
            Paragraph("<b>Eurostat</b><br/>(EU-/DE-Kontext)", s_cell),
            Paragraph('<font color="#0d9488"><b>✓ Integriert</b></font>', s_cell),
            Paragraph(
                "Direkte Live-Abfrage der Eurostat REST API (JSON-STAT 2.0) für das topaktuelle 2025er-GenAI-Modul <b>isoc_ai_iaiu</b> "
                "(formale Bildung, Lernende, KI-Bildungsgraben). Optional jederzeit um <i>isoc_sk_dskl_i21</i> (Digital Skills) erweiterbar: "
                + link("https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/isoc_sk_dskl_i21?format=JSON&lang=EN", "Eurostat Digital Skills API"),
                s_cell,
            ),
        ],
        [
            Paragraph("<b>World Bank / EdStats</b><br/>(Makro &amp; Bildung)", s_cell),
            Paragraph('<font color="#0d9488"><b>✓ Integriert</b></font>', s_cell),
            Paragraph(
                "Direkte Abfrage über World Bank API v2 (JSON + XML) statt veraltetem EdStats-Portal — liefert aktuelle Bildungsausgaben, "
                "BIP (PPP), Internet, Gini &amp; Länder-Taxonomie bis 2024/2025.", s_cell,
            ),
        ],
        [
            Paragraph("<b>UNESCO UIS</b><br/>(Ergänzende Länderdaten)", s_cell),
            Paragraph('<font color="#d97706"><b>Optional erweiterbar</b></font>', s_cell),
            Paragraph(
                "Statt UNESCO wurden für den KI-Fokus direkt <b>Microsoft AI Diffusion H2 2025</b> (147 Länder) &amp; "
                "<b>Stanford/CSET KI-Publikationen</b> (180+ Länder) integriert. UNESCO UIS API/Bulk-CSV bei Bedarf ergänzbar: "
                + link("https://databrowser.uis.unesco.org/", "databrowser.uis.unesco.org"),
                s_cell,
            ),
        ],
    ]

    t2 = Table(map_rows, colWidths=[36 * mm, 28 * mm, 114 * mm], repeatRows=1)
    t2.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.4, SLATE_200),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BG_LIGHT]),
        ("TOPPADDING", (0, 0), (-1, -1), 4.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 4.5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4.5),
    ]))
    story.append(t2)
    story.append(Spacer(1, 5 * mm))

    # Section 3: Technical BI Summary
    story.append(Paragraph("3. Datenmodell &amp; BI-Architektur im Überblick", s_h2))
    story.append(Paragraph(
        "• <b>ETL-Pipeline (Python):</b> Automatisierter Extract → ISO-2/ISO-3-Harmonisierung (u. a. OWID_KOS→XKX, Eurostat EL→GR, UK→GB, "
        "Taiwan-Ergänzung) → Bereinigung &amp; automatisierter Datenqualitäts-Audit → Load in SQLite Data Warehouse &amp; Parquet.<br/>"
        "• <b>Dimensionales Star Schema:</b> 3 Dimensionen (<i>dim_country, dim_year, dim_subject</i>) verknüpft (1:n / 1:1) mit "
        "5 Faktentabellen (<i>fact_pisa_scores, fact_ai_education, fact_macro_indicators, fact_covid_closures, fact_predictions</i>).<br/>"
        "• <b>Frontend &amp; Django-BI-Architektur:</b> Interaktives 6-Seiten-Web-Dashboard auf Basis von <b>Django</b> (ORM, Templates, REST-Views) + Plotly.js mit globalen Slicern, "
        "Hierarchie-Drilldown, Live-Hypothesentests, Scikit-Learn ML-Prognose (2028) &amp; direktem CSV-Export aus dem Star Schema.",
        s_body,
    ))
    story.append(Spacer(1, 4 * mm))
    story.append(HRFlowable(width="100%", thickness=0.5, color=SLATE_200, spaceAfter=4))
    story.append(Paragraph(
        "Hinweis: Alle Links in diesem Dokument sind direkt anklickbar. Sämtliche Rohdateien sind zusätzlich unverändert in data/raw/ archiviert.",
        s_foot,
    ))

    doc.build(story)
    print(f"PDF generated: {OUT_PDF} ({OUT_PDF.stat().st_size:,} bytes)")
    return OUT_PDF


if __name__ == "__main__":
    build_pdf()
