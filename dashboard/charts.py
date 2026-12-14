"""
Pure Python Plotly Chart Builder for Worldmap BI Lite.
Creates the interactive Choropleth Worldmap server-side with plotly.graph_objects
and renders it directly into the Django template — zero custom JavaScript required.
"""
from __future__ import annotations

from typing import Any, Dict, Optional, Tuple

import plotly.graph_objects as go


def fmt_de(val: Optional[float], decimals: int = 1) -> str:
    if val is None:
        return "—"
    formatted = f"{val:,.{decimals}f}"
    return formatted.replace(",", "_").replace(".", ",").replace("_", ".")


def fmt_delta(val: Optional[float], decimals: int = 1, unit: str = " Pkt.") -> str:
    if val is None:
        return "—"
    sign = "+" if val >= 0 else ""
    return f"{sign}{fmt_de(val, decimals)}{unit}"


def fmt_metric(val: Optional[float], mode: str, is_gap: bool) -> str:
    if val is None:
        return "—"
    if mode == "delta_22_25" or (mode == "pisa" and is_gap):
        return fmt_delta(val, 1, " Pkt.")
    if mode == "ai_adoption":
        return f"{fmt_de(val, 1)} %"
    if mode == "ai_pubs":
        return f"{fmt_de(val, 1)} / Mio."
    return f"{fmt_de(val, 1)} Pkt."


def format_kpis_for_template(payload: Dict[str, Any], subject_label: str) -> Dict[str, Any]:
    mode = payload["mode"]
    is_gap = mode == "pisa" and payload["gender"] == "gap"
    k = payload["kpis"]

    labels = {
        "pisa": ("Ø PISA im Filter", "OECD-Durchschnitt"),
        "ai_adoption": ("Ø GenAI-Adoption", "OECD-Schnitt GenAI"),
        "ai_pubs": ("Ø KI-Pubs / Mio.", "OECD-Schnitt / Mio."),
        "delta_22_25": ("Ø Δ 2022→2025", "OECD Ø Δ 22→25"),
    }
    avg_label, oecd_label = labels[mode]

    deu = k.get("germany")
    if deu:
        deu_val = fmt_metric(deu["value"], mode, is_gap)
        deu_sub = f"Weltrang #{deu['rank']} / {deu['total']}"
        if mode == "pisa" and not is_gap and deu.get("delta_2022") is not None:
            deu_sub += f" · Δ22→25: {fmt_delta(deu['delta_2022'], 1, '')}"
        elif mode == "ai_adoption" and deu.get("stud_ai_edu") is not None:
            deu_sub += f" · Formale Bildung: {fmt_de(deu['stud_ai_edu'], 1)} %"
    else:
        deu_val = "—"
        deu_sub = "Keine Daten für DEU"

    top = k.get("top_country")
    if top:
        top_val = top["name"]
        top_sub = f"{fmt_metric(top['value'], mode, is_gap)} · {top['region']}"
    else:
        top_val = "—"
        top_sub = "Filter leer"

    return {
        "countries_count": k["countries_count"],
        "avg_label": avg_label,
        "avg_val": fmt_metric(k["filtered_avg"], mode, is_gap),
        "avg_sub": f"{k['countries_count']} von {k['global_count']} Ländern mit Daten",
        "deu_val": deu_val,
        "deu_sub": deu_sub,
        "top_val": top_val,
        "top_sub": top_sub,
        "oecd_label": oecd_label,
        "oecd_val": fmt_metric(k["oecd_avg"], mode, is_gap),
        "oecd_sub": f"Zyklus {payload['effective_year']} · {subject_label}",
    }


def build_worldmap_chart(payload: Dict[str, Any], subject_label: str) -> Tuple[str, str, str]:
    """Builds the Plotly Choropleth Figure in pure Python and returns (title, subtitle, html)."""
    mode = payload["mode"]
    year = payload["effective_year"]
    is_gap = mode == "pisa" and payload["gender"] == "gap"
    rows = payload["map_data"]

    if mode == "pisa":
        title = (
            f"Weltkarte: PISA Gender-Gap (♀ − ♂) {year} — {subject_label}"
            if is_gap
            else f"Weltkarte: PISA-Leistungsniveau {year} — {subject_label}"
        )
        subtitle = "Farbskala nach PISA-Score · Hover zeigt Rang, OECD-Abstand, GenAI-Adoption %, BIP & HDI"
        bar_title = "Gap (♀−♂)" if is_gap else "PISA-Score"
    elif mode == "ai_adoption":
        title = "Weltkarte: Globale Generative-KI-Adoption (Microsoft H2 2025)"
        subtitle = "Anteil der bevölkerungsnormierten GenAI-Nutzung (%) · 2025 Querschnitt"
        bar_title = "GenAI %"
    elif mode == "ai_pubs":
        title = "Weltkarte: KI-Forschungsintensität (Publikationen / Mio. Einw.)"
        subtitle = "Wissenschaftliche KI-Fachpublikationen pro Mio. Einwohner (Stanford AI Index / CSET 2024)"
        bar_title = "Pubs/Mio."
    else:
        title = f"Weltkarte: PISA-Trend in der GenAI-Ära (2022 → 2025) — {subject_label}"
        subtitle = "Veränderung seit Prä-ChatGPT (2022) in PISA-Punkten · Grün = Zugewinn, Rot = Rückgang"
        bar_title = "Δ 22→25"

    colorscale = [[0, "#c83e3b"], [0.45, "#f59e0b"], [0.75, "#14b8a6"], [1, "#0f2942"]]
    zmid = None
    if mode == "delta_22_25":
        colorscale = [[0, "#b91c1c"], [0.35, "#fca5a5"], [0.5, "#f8fafc"], [0.7, "#6ee7b7"], [1, "#047857"]]
        zmid = 0
    elif is_gap:
        colorscale = [[0, "#1d4ed8"], [0.5, "#f8fafc"], [1, "#c83e3b"]]
        zmid = 0
    elif mode == "ai_adoption":
        colorscale = [[0, "#f1f5f9"], [0.3, "#99f6e4"], [0.65, "#0d9488"], [1, "#0f2942"]]
    elif mode == "ai_pubs":
        colorscale = [[0, "#eef2ff"], [0.35, "#a5b4fc"], [0.7, "#4f46e5"], [1, "#1e1b4b"]]

    hover_texts = []
    for r in rows:
        lines = [
            f"<b>{r['country']}</b> (#{r['global_rank']} global)",
            f"{r['region']} · {r['income']}",
            f"<b>Aktiver Wert: {fmt_metric(r['value'], mode, is_gap)}</b>",
        ]
        if mode != "pisa" and r["pisa_score"] is not None:
            lines.append(f"PISA 2025 (Gesamt): {fmt_de(r['pisa_score'], 1)} Pkt.")
        if mode == "pisa" and r["diff_oecd"] is not None and not is_gap:
            lines.append(f"Abstand OECD: {fmt_delta(r['diff_oecd'], 1, ' Pkt.')}")
        if mode != "delta_22_25" and r["delta_2022"] is not None:
            lines.append(f"Trend 2022→2025: {fmt_delta(r['delta_2022'], 1, ' Pkt.')}")
        if mode != "ai_adoption" and r["ai_adoption"] is not None:
            lines.append(f"GenAI-Adoption: {fmt_de(r['ai_adoption'], 1)} %")
        if r["stud_ai_edu"] is not None:
            lines.append(f"Lernende KI (formale Bildung): {fmt_de(r['stud_ai_edu'], 1)} %")
        if mode != "ai_pubs" and r["ai_pubs_per_mio"] is not None:
            lines.append(f"KI-Publikationen: {fmt_de(r['ai_pubs_per_mio'], 1)} / Mio.")
        if r["gdp"] is not None:
            lines.append(f"BIP/Kopf (PPP): {fmt_de(r['gdp'], 0)} $")
        if r["hdi"] is not None:
            lines.append(f"HDI: {fmt_de(r['hdi'], 3)}")
        hover_texts.append("<br>".join(lines))

    trace_kwargs: Dict[str, Any] = {
        "locationmode": "ISO-3",
        "locations": [r["iso3"] for r in rows],
        "z": [r["value"] for r in rows],
        "text": hover_texts,
        "hoverinfo": "text",
        "colorscale": colorscale,
        "marker_line_color": "#ffffff",
        "marker_line_width": 0.7,
        "colorbar": {"title": bar_title, "thickness": 13, "len": 0.82},
    }
    if zmid is not None:
        trace_kwargs["zmid"] = zmid

    fig = go.Figure(data=[go.Choropleth(**trace_kwargs)])
    fig.update_layout(
        font={"family": "Inter, -apple-system, sans-serif", "size": 12, "color": "#334155"},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin={"t": 4, "r": 8, "b": 4, "l": 8},
        height=560,
        autosize=True,
        geo={
            "showframe": False,
            "showcoastlines": True,
            "coastlinecolor": "#cbd5e1",
            "showland": True,
            "landcolor": "#f1f5f9",
            "showocean": True,
            "oceancolor": "#f8fafc",
            "projection_type": "natural earth",
        },
    )

    chart_html = fig.to_html(
        full_html=False,
        include_plotlyjs=False,
        div_id="chartWorldMap",
        config={
            "responsive": True,
            "displaylogo": False,
            "modeBarButtonsToRemove": ["lasso2d", "select2d"],
        },
    )
    return title, subtitle, chart_html
