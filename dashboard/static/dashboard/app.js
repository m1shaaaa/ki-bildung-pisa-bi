/* ==========================================================================
   KI & Bildung — Worldmap BI Lite (Django ORM + Plotly.js)
   Single-page interactive Choropleth Worldmap with 4 analytical modes.
   ========================================================================== */

const STATE = {
  mode: 'pisa',        // 'pisa' | 'ai_adoption' | 'ai_pubs' | 'delta_22_25'
  year: 2025,
  subject: 'COMP',
  gender: 'both',
  region: 'ALL',
  income: 'ALL',
  group: 'ALL',
  meta: null,
};

const PLOTLY_CFG = { responsive: true, displaylogo: false, modeBarButtonsToRemove: ['lasso2d', 'select2d'] };

const MODE_META = {
  pisa: {
    title: (y, subjName, isGap) =>
      isGap
        ? `Weltkarte: PISA Gender-Gap (♀ − ♂) ${y} — ${subjName}`
        : `Weltkarte: PISA-Leistungsniveau ${y} — ${subjName}`,
    sub: 'Farbskala nach PISA-Score · Hover zeigt Rang, OECD-Abstand, GenAI-Adoption %, BIP & HDI',
    avgLabel: 'Ø PISA im Filter',
    oecdLabel: 'OECD-Durchschnitt',
    unit: ' Pkt.',
    decimals: 1,
    barTitle: (isGap) => (isGap ? 'Gap (♀−♂)' : 'PISA-Score'),
  },
  ai_adoption: {
    title: () => 'Weltkarte: Globale Generative-KI-Adoption (Microsoft H2 2025)',
    sub: 'Anteil der bevölkerungsnormierten GenAI-Nutzung (%) · 2025 Querschnitt',
    avgLabel: 'Ø GenAI-Adoption',
    oecdLabel: 'OECD-Schnitt GenAI',
    unit: ' %',
    decimals: 1,
    barTitle: () => 'GenAI %',
  },
  ai_pubs: {
    title: () => 'Weltkarte: KI-Forschungsintensität (Publikationen / Mio. Einw.)',
    sub: 'Wissenschaftliche KI-Fachpublikationen pro Mio. Einwohner (Stanford AI Index / CSET 2024)',
    avgLabel: 'Ø KI-Pubs / Mio.',
    oecdLabel: 'OECD-Schnitt / Mio.',
    unit: '',
    decimals: 1,
    barTitle: () => 'Pubs/Mio.',
  },
  delta_22_25: {
    title: (_, subjName) => `Weltkarte: PISA-Trend in der GenAI-Ära (2022 → 2025) — ${subjName}`,
    sub: 'Veränderung seit Prä-ChatGPT (2022) in PISA-Punkten · Grün = Zugewinn, Rot = Rückgang',
    avgLabel: 'Ø Δ 2022→2025',
    oecdLabel: 'OECD Ø Δ 22→25',
    unit: ' Pkt.',
    decimals: 1,
    barTitle: () => 'Δ 22→25',
  },
};

function fmt(v, dec = 1) {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return '—';
  return Number(v).toLocaleString('de-DE', { minimumFractionDigits: dec, maximumFractionDigits: dec });
}

function fmtDelta(v, dec = 1, unit = ' Pkt.') {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return '—';
  const num = Number(v);
  return `${num >= 0 ? '+' : ''}${fmt(num, dec)}${unit}`;
}

function fmtMetric(v, mode, isGap) {
  if (v === null || v === undefined) return '—';
  if (mode === 'delta_22_25' || (mode === 'pisa' && isGap)) return fmtDelta(v, 1, ' Pkt.');
  if (mode === 'ai_adoption') return `${fmt(v, 1)} %`;
  if (mode === 'ai_pubs') return `${fmt(v, 1)} / Mio.`;
  return `${fmt(v, 1)} Pkt.`;
}

function subjectLabel(code) {
  const s = STATE.meta?.subjects?.find((x) => x.subject_code === code);
  return s ? s.subject_name_de : code;
}

function showNotice(msg) {
  const el = document.getElementById('globalNotice');
  if (!msg) {
    el.classList.add('hidden');
    el.textContent = '';
  } else {
    el.classList.remove('hidden');
    el.textContent = msg;
  }
}

function queryParams() {
  return new URLSearchParams({
    mode: STATE.mode,
    year: STATE.year,
    subject: STATE.subject,
    gender: STATE.gender,
    region: STATE.region,
    income: STATE.income,
    group: STATE.group,
  }).toString();
}

function updateSlicerAvailability() {
  const isPisa = STATE.mode === 'pisa';
  const usesSubject = STATE.mode === 'pisa' || STATE.mode === 'delta_22_25';
  document.getElementById('wrapYear').classList.toggle('dimmed', !isPisa);
  document.getElementById('slicerYear').disabled = !isPisa;
  document.getElementById('wrapGender').classList.toggle('dimmed', !isPisa);
  document.getElementById('slicerGender').disabled = !isPisa;
  document.getElementById('wrapSubject').classList.toggle('dimmed', !usesSubject);
  document.getElementById('slicerSubject').disabled = !usesSubject;
}

async function initApp() {
  try {
    const resp = await fetch('/api/meta');
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    STATE.meta = await resp.json();
    populateSlicers(STATE.meta);
    bindEvents();
    updateSlicerAvailability();
    await loadWorldMap();
  } catch (err) {
    console.error('Init failed:', err);
    showNotice(`Verbindungsfehler beim Laden der Metadaten: ${err.message}`);
  }
}

function populateSlicers(meta) {
  const setOpts = (id, items, valKey, lblKey, allLabel = null) => {
    const el = document.getElementById(id);
    el.innerHTML = '';
    if (allLabel) el.add(new Option(allLabel, 'ALL'));
    items.forEach((it) => {
      const val = typeof it === 'object' ? it[valKey] : it;
      const lbl = typeof it === 'object' ? it[lblKey] : it;
      el.add(new Option(lbl, val));
    });
  };

  setOpts('slicerYear', [...meta.years].reverse());
  document.getElementById('slicerYear').value = String(meta.default_year);
  setOpts('slicerSubject', meta.subjects, 'subject_code', 'subject_name_de');
  setOpts('slicerGender', meta.genders, 'code', 'label');
  setOpts('slicerRegion', meta.regions, null, null, 'Alle Regionen');
  setOpts('slicerIncome', meta.income_levels, null, null, 'Alle Einkommen');
  setOpts('slicerGroup', meta.groups, 'code', 'label');
}

function bindEvents() {
  const bind = (id, key, isInt = false) => {
    document.getElementById(id).addEventListener('change', (e) => {
      STATE[key] = isInt ? parseInt(e.target.value, 10) : e.target.value;
      loadWorldMap();
    });
  };
  bind('slicerYear', 'year', true);
  bind('slicerSubject', 'subject');
  bind('slicerGender', 'gender');
  bind('slicerRegion', 'region');
  bind('slicerIncome', 'income');
  bind('slicerGroup', 'group');

  document.getElementById('btnResetFilters').addEventListener('click', () => {
    STATE.year = STATE.meta?.default_year || 2025;
    STATE.subject = 'COMP';
    STATE.gender = 'both';
    STATE.region = 'ALL';
    STATE.income = 'ALL';
    STATE.group = 'ALL';
    document.getElementById('slicerYear').value = String(STATE.year);
    document.getElementById('slicerSubject').value = 'COMP';
    document.getElementById('slicerGender').value = 'both';
    document.getElementById('slicerRegion').value = 'ALL';
    document.getElementById('slicerIncome').value = 'ALL';
    document.getElementById('slicerGroup').value = 'ALL';
    loadWorldMap();
  });

  document.querySelectorAll('#mapModeToggle .seg-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('#mapModeToggle .seg-btn').forEach((b) => b.classList.remove('active'));
      btn.classList.add('active');
      STATE.mode = btn.dataset.mode;
      updateSlicerAvailability();
      loadWorldMap();
    });
  });
}

async function loadWorldMap() {
  showNotice(null);
  try {
    const resp = await fetch(`/api/worldmap?${queryParams()}`);
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const data = await resp.json();
    if (data.notice) showNotice(data.notice);
    renderKpis(data);
    renderMap(data);
  } catch (err) {
    console.error('Worldmap error:', err);
    showNotice(`Fehler beim Laden der Weltkarte: ${err.message}`);
  }
}

function renderKpis(data) {
  const k = data.kpis;
  const meta = MODE_META[data.mode];
  const isGap = data.mode === 'pisa' && data.gender === 'gap';

  document.getElementById('activeFilterBadge').textContent = `${k.countries_count} Länder im Filter`;
  document.getElementById('kpiAvgLabel').textContent = meta.avgLabel;
  document.getElementById('kpiAvgVal').textContent = fmtMetric(k.filtered_avg, data.mode, isGap);
  document.getElementById('kpiAvgSub').textContent = `${k.countries_count} von ${k.global_count} Ländern mit Daten`;

  if (k.germany) {
    document.getElementById('kpiDeuVal').textContent = fmtMetric(k.germany.value, data.mode, isGap);
    let sub = `Weltrang #${k.germany.rank} / ${k.germany.total}`;
    if (data.mode === 'pisa' && !isGap && k.germany.delta_2022 !== null) {
      sub += ` · Δ22→25: ${fmtDelta(k.germany.delta_2022, 1, '')}`;
    } else if (data.mode === 'ai_adoption' && k.germany.stud_ai_edu !== null) {
      sub += ` · Formale Bildung: ${fmt(k.germany.stud_ai_edu, 1)}%`;
    }
    document.getElementById('kpiDeuSub').textContent = sub;
  } else {
    document.getElementById('kpiDeuVal').textContent = '—';
    document.getElementById('kpiDeuSub').textContent = 'Keine Daten für DEU';
  }

  if (k.top_country) {
    document.getElementById('kpiTopVal').textContent = k.top_country.name;
    document.getElementById('kpiTopSub').textContent = `${fmtMetric(k.top_country.value, data.mode, isGap)} · ${k.top_country.region}`;
  } else {
    document.getElementById('kpiTopVal').textContent = '—';
    document.getElementById('kpiTopSub').textContent = 'Filter leer';
  }

  document.getElementById('kpiOecdLabel').textContent = meta.oecdLabel;
  document.getElementById('kpiOecdVal').textContent = fmtMetric(k.oecd_avg, data.mode, isGap);
  document.getElementById('kpiOecdSub').textContent = `Zyklus ${data.effective_year} · ${subjectLabel(data.subject)}`;
}

function renderMap(data) {
  const rows = data.map_data || [];
  const meta = MODE_META[data.mode];
  const isGap = data.mode === 'pisa' && data.gender === 'gap';

  document.getElementById('mapTitle').textContent = meta.title(
    data.effective_year,
    subjectLabel(data.subject),
    isGap
  );
  document.getElementById('mapSubtitle').textContent = meta.sub;

  let colorscale = [[0, '#c83e3b'], [0.45, '#f59e0b'], [0.75, '#14b8a6'], [1, '#0f2942']];
  let zmid;
  if (data.mode === 'delta_22_25') {
    colorscale = [[0, '#b91c1c'], [0.35, '#fca5a5'], [0.5, '#f8fafc'], [0.7, '#6ee7b7'], [1, '#047857']];
    zmid = 0;
  } else if (isGap) {
    colorscale = [[0, '#1d4ed8'], [0.5, '#f8fafc'], [1, '#c83e3b']];
    zmid = 0;
  } else if (data.mode === 'ai_adoption') {
    colorscale = [[0, '#f1f5f9'], [0.3, '#99f6e4'], [0.65, '#0d9488'], [1, '#0f2942']];
  } else if (data.mode === 'ai_pubs') {
    colorscale = [[0, '#eef2ff'], [0.35, '#a5b4fc'], [0.7, '#4f46e5'], [1, '#1e1b4b']];
  }

  const hoverText = rows.map((r) => {
    const lines = [
      `<b>${r.country}</b> (#${r.global_rank} global)`,
      `${r.region} · ${r.income}`,
      `<b>Aktiver Wert: ${fmtMetric(r.value, data.mode, isGap)}</b>`,
    ];
    if (data.mode !== 'pisa' && r.pisa_score !== null) lines.push(`PISA 2025 (Gesamt): ${fmt(r.pisa_score, 1)} Pkt.`);
    if (data.mode === 'pisa' && r.diff_oecd !== null && !isGap) lines.push(`Abstand OECD: ${fmtDelta(r.diff_oecd, 1, ' Pkt.')}`);
    if (data.mode !== 'delta_22_25' && r.delta_2022 !== null) lines.push(`Trend 2022→2025: ${fmtDelta(r.delta_2022, 1, ' Pkt.')}`);
    if (data.mode !== 'ai_adoption' && r.ai_adoption !== null) lines.push(`GenAI-Adoption: ${fmt(r.ai_adoption, 1)} %`);
    if (r.stud_ai_edu !== null) lines.push(`Lernende KI (formale Bildung): ${fmt(r.stud_ai_edu, 1)} %`);
    if (data.mode !== 'ai_pubs' && r.ai_pubs_per_mio !== null) lines.push(`KI-Publikationen: ${fmt(r.ai_pubs_per_mio, 1)} / Mio.`);
    if (r.gdp !== null) lines.push(`BIP/Kopf (PPP): ${fmt(r.gdp, 0)} $`);
    if (r.hdi !== null) lines.push(`HDI: ${fmt(r.hdi, 3)}`);
    return lines.join('<br>');
  });

  const trace = {
    type: 'choropleth',
    locationmode: 'ISO-3',
    locations: rows.map((r) => r.iso3),
    z: rows.map((r) => r.value),
    text: hoverText,
    hoverinfo: 'text',
    colorscale,
    zmid,
    marker: { line: { color: '#ffffff', width: 0.7 } },
    colorbar: { title: meta.barTitle(isGap), thickness: 13, len: 0.82 },
  };

  Plotly.newPlot('chartWorldMap', [trace], {
    font: { family: 'Inter, -apple-system, sans-serif', size: 12, color: '#334155' },
    paper_bgcolor: 'rgba(0,0,0,0)',
    plot_bgcolor: 'rgba(0,0,0,0)',
    margin: { t: 4, r: 8, b: 4, l: 8 },
    geo: {
      showframe: false,
      showcoastlines: true,
      coastlinecolor: '#cbd5e1',
      showland: true,
      landcolor: '#f1f5f9',
      showocean: true,
      oceancolor: '#f8fafc',
      projection: { type: 'natural earth' },
    },
  }, PLOTLY_CFG);
}

document.addEventListener('DOMContentLoaded', initApp);
