/* ==========================================================================
   KI & Bildung — PISA BI Lab Frontend Controller (6 Interactive Report Pages)
   ========================================================================== */

const STATE = {
  page: 'overview',
  year: 2025,
  subject: 'COMP',
  gender: 'both',
  region: 'ALL',
  income: 'ALL',
  group: 'ALL',
  rankingMode: 'top',
  aiMapMode: 'adoption',
  aiDivideMode: 'edu',
  h1Mode: 'eu',
  h2Mode: 'pubs',
  h3Mode: 'shadow',
  h4Mode: 'edu',
  forecastListMode: 'risers',
  forecastCountry: 'DEU',
  simCountry: 'DEU',
  compareCountries: ['DEU', 'CHE', 'AUT', 'EST', 'SGP', 'KOR'],
  meta: null,
  lastOverview: null,
  lastAi: null,
  lastTheses: null,
  lastDrilldown: null,
  lastPredictions: null,
  simBaseline: null,
  dataModelLoaded: false,
};

const PALETTE = {
  navy: '#0f2942',
  navyLight: '#224d78',
  crimson: '#c83e3b',
  teal: '#0d9488',
  amber: '#d97706',
  purple: '#7c3aed',
  slate: '#64748b',
  grid: '#e2e8f0',
  regions: {
    'Ostasien & Pazifik': '#0d9488',
    'Europa & Zentralasien': '#1d4ed8',
    'Nordamerika': '#7c3aed',
    'Lateinamerika & Karibik': '#d97706',
    'Naher Osten & Nordafrika': '#db2777',
    'Subsahara-Afrika': '#c83e3b',
    'Südasien': '#475569',
  },
};

const PLOTLY_CFG = {
  responsive: true,
  displaylogo: false,
  modeBarButtonsToRemove: ['lasso2d', 'select2d', 'autoScale2d'],
};

const BASE_LAYOUT = {
  font: { family: 'Inter, -apple-system, sans-serif', size: 12, color: '#334155' },
  paper_bgcolor: 'rgba(0,0,0,0)',
  plot_bgcolor: 'rgba(0,0,0,0)',
  margin: { t: 16, r: 18, b: 42, l: 50 },
};

// --------------------------------------------------------------------------
// Formatting Helpers
// --------------------------------------------------------------------------
function fmt(val, decimals = 1) {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return '—';
  return Number(val).toLocaleString('de-DE', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

function fmtInt(val) {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return '—';
  return Math.round(Number(val)).toLocaleString('de-DE');
}

function fmtDelta(val, decimals = 1, suffix = ' Pkt.') {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return '—';
  const n = Number(val);
  const sign = n > 0 ? '+' : '';
  return `${sign}${fmt(n, decimals)}${suffix}`;
}

function deltaSpan(val, decimals = 1, suffix = '') {
  if (val === null || val === undefined || Number.isNaN(Number(val))) {
    return '<span class="delta-neu">—</span>';
  }
  const n = Number(val);
  const cls = n > 0.05 ? 'delta-pos' : n < -0.05 ? 'delta-neg' : 'delta-neu';
  return `<span class="${cls}">${fmtDelta(n, decimals, suffix)}</span>`;
}

function subjectLabel(code) {
  const map = { COMP: 'Gesamt (PISA-Index Ø)', MATH: 'Mathematik', READ: 'Lesen', SCIE: 'Naturwissenschaften' };
  return map[code] || code;
}

function genderLabel(code) {
  const map = { both: 'Alle Schüler:innen', girls: 'Mädchen', boys: 'Jungen', gap: 'Gender-Gap (♀ − ♂)' };
  return map[code] || code;
}

function queryParams(extra = {}) {
  return new URLSearchParams({
    year: String(STATE.year),
    subject: STATE.subject,
    gender: STATE.gender,
    region: STATE.region,
    income: STATE.income,
    group: STATE.group,
    ...extra,
  }).toString();
}

function showNotice(msg) {
  const el = document.getElementById('globalNotice');
  if (!msg) {
    el.hidden = true;
    el.textContent = '';
  } else {
    el.hidden = false;
    el.textContent = msg;
  }
}

function updateFilterBadge() {
  let count = 0;
  if (STATE.region !== 'ALL') count++;
  if (STATE.income !== 'ALL') count++;
  if (STATE.group !== 'ALL') count++;
  if (STATE.gender !== 'both') count++;
  const badge = document.getElementById('activeFilterBadge');
  badge.hidden = count === 0;
  if (count > 0) badge.textContent = `${count} Filter aktiv`;
}

// --------------------------------------------------------------------------
// Initialization & Event Wiring
// --------------------------------------------------------------------------
async function initApp() {
  try {
    const resp = await fetch('/api/meta');
    if (!resp.ok) throw new Error(`HTTP ${resp.status} bei /api/meta`);
    STATE.meta = await resp.json();
    populateSlicers(STATE.meta);
    wireEvents();
    updateFilterBadge();

    document.getElementById('sidebarMeta').innerHTML = `
      <div>${STATE.meta.stats.source_count} heterogene Quellen</div>
      <div>CSV · JSON-STAT · JSON · XML</div>
      <div>${STATE.meta.stats.total_countries} Länder · ${fmtInt(STATE.meta.stats.total_fact_rows)} Fakten</div>
    `;

    await refreshCurrentPage();
  } catch (err) {
    console.error('Init error:', err);
    showNotice(`Fehler beim Laden der BI-Daten: ${err.message}. Bitte Seite mit Strg/Cmd+Shift+R neu laden.`);
  }
}

function populateSlicers(meta) {
  document.getElementById('slicerYear').innerHTML = [...meta.years]
    .reverse()
    .map((y) => `<option value="${y}" ${y === STATE.year ? 'selected' : ''}>PISA ${y}</option>`)
    .join('');

  document.getElementById('slicerSubject').innerHTML = meta.subjects
    .map((s) => `<option value="${s.subject_code}" ${s.subject_code === STATE.subject ? 'selected' : ''}>${s.subject_name_de}</option>`)
    .join('');

  document.getElementById('slicerGender').innerHTML = meta.genders
    .map((g) => `<option value="${g.code}" ${g.code === STATE.gender ? 'selected' : ''}>${g.label}</option>`)
    .join('');

  document.getElementById('slicerRegion').innerHTML = `<option value="ALL">Alle Regionen</option>` +
    meta.regions.map((r) => `<option value="${r}">${r}</option>`).join('');

  document.getElementById('slicerIncome').innerHTML = `<option value="ALL">Alle Gruppen</option>` +
    meta.income_levels.map((i) => `<option value="${i}">${i}</option>`).join('');

  document.getElementById('slicerGroup').innerHTML = meta.groups
    .map((g) => `<option value="${g.code}">${g.label}</option>`)
    .join('');

  const countryOpts = meta.countries
    .map((c) => `<option value="${c.iso3}">${c.country_name_de} (${c.iso3})</option>`)
    .join('');

  document.getElementById('compareAddSelect').innerHTML = countryOpts;
  document.getElementById('compareAddSelect').value = 'FIN';

  document.getElementById('forecastCountrySelect').innerHTML = countryOpts;
  document.getElementById('forecastCountrySelect').value = STATE.forecastCountry;

  document.getElementById('simCountrySelect').innerHTML = countryOpts;
  document.getElementById('simCountrySelect').value = STATE.simCountry;
}

function bindSegmented(containerId, onChange) {
  document.querySelectorAll(`#${containerId} .seg-btn`).forEach((btn) => {
    btn.addEventListener('click', () => {
      document.querySelectorAll(`#${containerId} .seg-btn`).forEach((b) => b.classList.remove('active'));
      btn.classList.add('active');
      onChange(btn.dataset.mode);
    });
  });
}

function wireEvents() {
  document.querySelectorAll('.nav-item').forEach((btn) => {
    btn.addEventListener('click', () => switchPage(btn.dataset.page));
  });

  document.getElementById('slicerYear').addEventListener('change', (e) => { STATE.year = Number(e.target.value); refreshCurrentPage(); });
  document.getElementById('slicerSubject').addEventListener('change', (e) => { STATE.subject = e.target.value; refreshCurrentPage(); });
  document.getElementById('slicerGender').addEventListener('change', (e) => { STATE.gender = e.target.value; updateFilterBadge(); refreshCurrentPage(); });
  document.getElementById('slicerRegion').addEventListener('change', (e) => { STATE.region = e.target.value; updateFilterBadge(); refreshCurrentPage(); });
  document.getElementById('slicerIncome').addEventListener('change', (e) => { STATE.income = e.target.value; updateFilterBadge(); refreshCurrentPage(); });
  document.getElementById('slicerGroup').addEventListener('change', (e) => { STATE.group = e.target.value; updateFilterBadge(); refreshCurrentPage(); });

  document.getElementById('btnResetFilters').addEventListener('click', () => {
    STATE.year = 2025; STATE.subject = 'COMP'; STATE.gender = 'both';
    STATE.region = 'ALL'; STATE.income = 'ALL'; STATE.group = 'ALL';
    document.getElementById('slicerYear').value = '2025';
    document.getElementById('slicerSubject').value = 'COMP';
    document.getElementById('slicerGender').value = 'both';
    document.getElementById('slicerRegion').value = 'ALL';
    document.getElementById('slicerIncome').value = 'ALL';
    document.getElementById('slicerGroup').value = 'ALL';
    updateFilterBadge();
    refreshCurrentPage();
  });

  // Page 1 toggle
  bindSegmented('rankingToggle', (mode) => { STATE.rankingMode = mode; if (STATE.lastOverview) renderRankingChart(STATE.lastOverview); });

  // Page 2 AI toggles
  bindSegmented('aiMapToggle', (mode) => { STATE.aiMapMode = mode; if (STATE.lastAi) renderAiWorldMap(STATE.lastAi); });
  bindSegmented('aiDivideToggle', (mode) => { STATE.aiDivideMode = mode; if (STATE.lastAi) renderAiDivideChart(STATE.lastAi); });

  // Page 3 Theses toggles
  bindSegmented('h1Toggle', (mode) => { STATE.h1Mode = mode; if (STATE.lastTheses) renderH1Chart(STATE.lastTheses.hypotheses[0]); });
  bindSegmented('h2Toggle', (mode) => { STATE.h2Mode = mode; if (STATE.lastTheses) renderH2Chart(STATE.lastTheses.hypotheses[1]); });
  bindSegmented('h3Toggle', (mode) => { STATE.h3Mode = mode; if (STATE.lastTheses) renderH3Chart(STATE.lastTheses.hypotheses[2]); });
  bindSegmented('h4Toggle', (mode) => { STATE.h4Mode = mode; if (STATE.lastTheses) renderH4Chart(STATE.lastTheses.hypotheses[3]); });

  // Page 4 Drilldown / Compare
  document.getElementById('btnAddCompare').addEventListener('click', () => {
    const iso = document.getElementById('compareAddSelect').value;
    if (iso && !STATE.compareCountries.includes(iso) && STATE.compareCountries.length < 8) {
      STATE.compareCountries.push(iso);
      loadCompareStudio();
    }
  });
  document.getElementById('countrySearchInput').addEventListener('input', () => {
    if (STATE.lastDrilldown) renderDrillCountryTable(STATE.lastDrilldown.countries);
  });

  // Page 5 Forecast & What-If
  document.getElementById('forecastCountrySelect').addEventListener('change', (e) => {
    STATE.forecastCountry = e.target.value;
    loadPredictionsPage();
  });
  bindSegmented('forecastListToggle', (mode) => { STATE.forecastListMode = mode; if (STATE.lastPredictions) renderForecastRankTable(STATE.lastPredictions); });

  document.getElementById('simCountrySelect').addEventListener('change', async (e) => {
    STATE.simCountry = e.target.value;
    const res = await fetch(`/api/predictions?${queryParams({ focus_iso3: STATE.simCountry })}`);
    const data = await res.json();
    initSimulatorSliders(data.whatif_defaults);
    runWhatIfSimulation();
  });

  document.getElementById('btnSimReset').addEventListener('click', () => {
    if (STATE.simBaseline) {
      initSimulatorSliders(STATE.simBaseline);
      runWhatIfSimulation();
    }
  });

  let simTimer = null;
  ['slAiAdopt', 'slAiPubs', 'slHdi', 'slGdp', 'slGini', 'slEdu'].forEach((id) => {
    document.getElementById(id).addEventListener('input', () => {
      updateSliderReadouts();
      clearTimeout(simTimer);
      simTimer = setTimeout(runWhatIfSimulation, 60);
    });
  });

  // Page 6 Star Schema & Data Explorer
  document.querySelectorAll('.erd-node').forEach((node) => {
    node.addEventListener('click', () => {
      const tbl = node.dataset.table;
      document.getElementById('explorerTableSelect').value = tbl;
      loadTablePreview(tbl);
    });
  });
  document.getElementById('explorerTableSelect').addEventListener('change', (e) => loadTablePreview(e.target.value));
}

async function switchPage(pageId) {
  STATE.page = pageId;
  document.querySelectorAll('.nav-item').forEach((b) => b.classList.toggle('active', b.dataset.page === pageId));
  document.querySelectorAll('.page').forEach((p) => p.classList.toggle('active', p.id === `page-${pageId}`));
  await refreshCurrentPage();
  window.dispatchEvent(new Event('resize'));
}

async function refreshCurrentPage() {
  showNotice(null);
  try {
    if (STATE.page === 'overview') await loadOverviewPage();
    else if (STATE.page === 'ai') await loadAiEducationPage();
    else if (STATE.page === 'theses') await loadThesesPage();
    else if (STATE.page === 'drilldown') await loadDrilldownPage();
    else if (STATE.page === 'predictions') await loadPredictionsPage();
    else if (STATE.page === 'datamodel') await loadDataModelPage();
  } catch (err) {
    console.error('Page load error:', err);
    showNotice(`Fehler auf Seite „${STATE.page}“: ${err.message}`);
  }
}

// ==========================================================================
// PAGE 1: EXECUTIVE OVERVIEW
// ==========================================================================
async function loadOverviewPage() {
  const resp = await fetch(`/api/overview?${queryParams()}`);
  const data = await resp.json();
  STATE.lastOverview = data;

  if (data.notice) showNotice(data.notice);
  document.getElementById('overviewContextTag').textContent =
    `Zyklus ${data.effective_year} · ${subjectLabel(data.subject)} · ${genderLabel(data.gender)}`;

  const isGap = data.gender === 'gap';
  const k = data.kpis;

  document.getElementById('kpiAvgScore').textContent = isGap ? fmtDelta(k.filtered_avg, 1, '') : fmt(k.filtered_avg, 1);
  document.getElementById('kpiAvgDelta').innerHTML = (k.filtered_delta_prev !== null && data.prev_year)
    ? `${deltaSpan(k.filtered_delta_prev, 1, ' Pkt.')} vs. PISA ${data.prev_year}`
    : 'Kein Vorzyklus im Filter';

  document.getElementById('kpiOecdAvg').textContent = isGap ? fmtDelta(k.oecd_avg, 1, '') : fmt(k.oecd_avg, 1);

  document.getElementById('kpiDeuScore').textContent =
    k.germany.score !== null ? (isGap ? fmtDelta(k.germany.score, 1, '') : fmt(k.germany.score, 1)) : '—';
  if (k.germany.rank) {
    const d22 = k.germany.delta_2022 !== null && data.effective_year === 2025
      ? ` · ${deltaSpan(k.germany.delta_2022, 1)} in GenAI-Ära`
      : (k.germany.delta_2018 !== null ? ` · ${deltaSpan(k.germany.delta_2018, 1)} vs. 2018` : '');
    document.getElementById('kpiDeuMeta').innerHTML = `Rang ${k.germany.rank} / ${k.germany.total}${d22}`;
  } else {
    document.getElementById('kpiDeuMeta').textContent = 'Nicht im Zyklus vertreten';
  }

  if (k.top_country) {
    document.getElementById('kpiTopScore').textContent = isGap ? fmtDelta(k.top_country.score, 1, '') : fmt(k.top_country.score, 1);
    document.getElementById('kpiTopCountry').textContent = `${k.top_country.name} (${k.top_country.region})`;
  } else {
    document.getElementById('kpiTopScore').textContent = '—';
    document.getElementById('kpiTopCountry').textContent = '—';
  }

  document.getElementById('kpiCount').textContent = fmtInt(k.countries_in_filter);
  document.getElementById('mapLegendHint').textContent = isGap ? 'Positiv = Mädchen vorn · Negativ = Jungen vorn' : 'OECD-Skala (Ø ≈ 500 Pkt.)';

  renderWorldMap(data);
  renderRankingChart(data);
  renderTrendChart(data);
}

function renderWorldMap(data) {
  const pts = data.map_data;
  const isGap = data.gender === 'gap';

  const trace = {
    type: 'choropleth',
    locations: pts.map((d) => d.iso3),
    z: pts.map((d) => d.value),
    text: pts.map((d) =>
      `<b>${d.country}</b> (${d.region})<br>` +
      `${isGap ? 'Gender-Gap (♀−♂)' : 'PISA-Score'}: <b>${isGap ? fmtDelta(d.value, 1, ' Pkt.') : fmt(d.value, 1)}</b> (#${d.rank})<br>` +
      (d.delta_2022 !== null ? `Δ GenAI-Ära (2022→25): ${fmtDelta(d.delta_2022, 1, ' Pkt.')}<br>` : '') +
      (d.ai_adoption !== null ? `Globale GenAI-Adoption: ${fmt(d.ai_adoption, 1)}%<br>` : '') +
      (d.stud_ai_edu !== null ? `Lernende KI formale Bildung (EU): ${fmt(d.stud_ai_edu, 1)}%<br>` : '') +
      (d.hdi !== null ? `HDI: ${fmt(d.hdi, 3)}` : '')
    ),
    hoverinfo: 'text',
    colorscale: isGap
      ? [[0, '#1d4ed8'], [0.5, '#f8fafc'], [1, '#be185d']]
      : [[0, '#c83e3b'], [0.35, '#f59e0b'], [0.68, '#14b8a6'], [1, '#0f2942']],
    zmid: isGap ? 0 : undefined,
    marker: { line: { color: '#ffffff', width: 0.7 } },
    colorbar: { title: { text: isGap ? '♀ − ♂' : 'PISA', font: { size: 11 } }, thickness: 14, len: 0.78 },
  };

  const div = document.getElementById('chartWorldMap');
  Plotly.newPlot(div, [trace], {
    ...BASE_LAYOUT,
    margin: { t: 4, r: 4, b: 4, l: 4 },
    geo: { showframe: false, showcoastlines: true, coastlinecolor: '#cbd5e1', showland: true, landcolor: '#f1f5f9', showocean: true, oceancolor: '#f8fafc', projection: { type: 'natural earth' } },
  }, PLOTLY_CFG);

  div.on('plotly_click', (evt) => {
    const iso = evt.points?.[0]?.location;
    if (iso) {
      if (!STATE.compareCountries.includes(iso)) STATE.compareCountries = [iso, ...STATE.compareCountries].slice(0, 8);
      switchPage('drilldown');
    }
  });
}

function renderRankingChart(data) {
  const isTop = STATE.rankingMode === 'top';
  const rows = isTop ? data.top_15 : data.bottom_12;
  document.getElementById('rankingTitle').textContent = isTop ? `Top ${rows.length} Länder im Ranking` : `Untere ${rows.length} Länder im Ranking`;

  const reversed = [...rows].reverse();
  const colors = reversed.map((r) => (r.iso3 === 'DEU' ? PALETTE.crimson : r.is_oecd ? PALETTE.navy : PALETTE.teal));
  const shapes = [];
  if (data.kpis.oecd_avg !== null && data.gender !== 'gap') {
    shapes.push({ type: 'line', x0: data.kpis.oecd_avg, x1: data.kpis.oecd_avg, y0: -0.5, y1: reversed.length - 0.5, line: { color: PALETTE.amber, width: 2, dash: 'dash' } });
  }
  const vals = reversed.map((r) => r.value || 0);
  const maxX = Math.max(...vals, data.kpis.oecd_avg || 0);
  const minX = Math.min(...vals, 0);

  Plotly.newPlot('chartRanking', [{
    type: 'bar', orientation: 'h',
    x: reversed.map((r) => r.value),
    y: reversed.map((r) => `${r.country} (#${r.rank})`),
    text: reversed.map((r) => (data.gender === 'gap' ? fmtDelta(r.value, 1, '') : fmt(r.value, 1))),
    textposition: 'outside',
    marker: { color: colors, opacity: 0.92 },
  }], {
    ...BASE_LAYOUT,
    margin: { t: 10, r: 46, b: 36, l: 155 },
    xaxis: { gridcolor: PALETTE.grid, range: data.gender === 'gap' ? [minX - 10, maxX + 12] : [Math.max(250, Math.min(...vals) - 35), maxX + 32] },
    yaxis: { automargin: true },
    shapes,
  }, PLOTLY_CFG);
}

function renderTrendChart(data) {
  const t = data.trends;
  Plotly.newPlot('chartTrend', [
    { name: 'Singapur (#1 PISA & #2 KI)', x: t.years, y: t.singapore, mode: 'lines+markers', line: { color: PALETTE.teal, width: 2, dash: 'dot' }, marker: { size: 6 } },
    { name: 'Estland (EU KI-Vorreiter)', x: t.years, y: t.estonia, mode: 'lines+markers', line: { color: PALETTE.purple, width: 2, dash: 'dash' }, marker: { size: 6 } },
    { name: 'Deutschland', x: t.years, y: t.germany, mode: 'lines+markers', line: { color: PALETTE.crimson, width: 3.2 }, marker: { size: 8 } },
    { name: 'OECD-Durchschnitt', x: t.years, y: t.oecd_avg, mode: 'lines+markers', line: { color: PALETTE.navy, width: 2.6 }, marker: { size: 6 } },
    { name: 'Aktiver Slicer Ø', x: t.years, y: t.filtered_avg, mode: 'lines+markers', line: { color: PALETTE.amber, width: 2.2 }, marker: { size: 5 } },
  ], {
    ...BASE_LAYOUT,
    margin: { t: 28, r: 16, b: 40, l: 48 },
    legend: { orientation: 'h', y: 1.18, x: 0, font: { size: 10.5 } },
    xaxis: { tickmode: 'array', tickvals: t.years, gridcolor: PALETTE.grid },
    yaxis: { gridcolor: PALETTE.grid, title: data.gender === 'gap' ? 'Gender-Gap (♀−♂)' : 'PISA-Punkte' },
    shapes: [
      { type: 'rect', xref: 'x', yref: 'paper', x0: 2020, x1: 2022, y0: 0, y1: 1, fillcolor: 'rgba(200, 62, 59, 0.08)', line: { width: 0 } },
      { type: 'rect', xref: 'x', yref: 'paper', x0: 2022.8, x1: 2025.3, y0: 0, y1: 1, fillcolor: 'rgba(13, 148, 136, 0.11)', line: { width: 0 } },
    ],
    annotations: [
      { x: 2021, y: 0.96, yref: 'paper', text: 'COVID', showarrow: false, font: { size: 10, color: PALETTE.crimson } },
      { x: 2024, y: 0.96, yref: 'paper', text: '✦ GenAI-Ära', showarrow: false, font: { size: 10, color: PALETTE.teal } },
    ],
  }, PLOTLY_CFG);
}

// ==========================================================================
// PAGE 2: KI & BILDUNG — DEEP DIVE (NEW!)
// ==========================================================================
async function loadAiEducationPage() {
  const resp = await fetch(`/api/ai-education?${queryParams()}`);
  const data = await resp.json();
  STATE.lastAi = data;

  document.getElementById('aiContextTag').textContent = `GenAI-Ära 2025 · ${subjectLabel(data.subject)}`;
  const k = data.kpis;

  document.getElementById('kpiAiGlobal').textContent = `${fmt(k.global_ai_adoption_avg, 1)}%`;
  document.getElementById('kpiAiGlobalSub').textContent = `Ø über ${k.global_ai_adoption_n} Länder (Microsoft H2 2025)`;
  document.getElementById('kpiAiStudAny').textContent = `${fmt(k.eu_stud_any_avg, 1)}%`;
  document.getElementById('kpiAiStudEdu').textContent = `${fmt(k.eu_stud_edu_avg, 1)}%`;
  document.getElementById('kpiAiDeuEdu').textContent = k.deu_stud_edu !== null ? `${fmt(k.deu_stud_edu, 1)}%` : '—';
  document.getElementById('kpiAiDeuSub').innerHTML = k.deu_edu_rank
    ? `<span class="delta-neg">Platz ${k.deu_edu_rank}/${k.eu_total_ranked}</span> · Schatten-KI: +${fmt(k.deu_shadow_gap, 1)} PP`
    : 'Eurostat 2025';
  document.getElementById('kpiAiDivide').textContent = `+${fmt(k.eu_ai_divide_avg, 1)} PP`;

  renderAiWorldMap(data);
  renderShadowAiChart(data);
  renderAiDivideChart(data);
  renderAiMatrixChart(data);
}

function renderAiWorldMap(data) {
  const mode = STATE.aiMapMode;
  let rows = [];
  let title = '';
  let cbTitle = '';
  let colorscale;
  let zmid;

  if (mode === 'adoption') {
    rows = data.map_rows.filter((r) => r.ai_adoption !== null);
    title = 'Weltkarte: Globale Generative-KI-Adoption (Microsoft AI Diffusion H2 2025)';
    cbTitle = 'GenAI %';
    colorscale = [[0, '#f1f5f9'], [0.3, '#99f6e4'], [0.65, '#0d9488'], [1, '#0f2942']];
  } else if (mode === 'pubs') {
    rows = data.map_rows.filter((r) => r.ai_pubs_per_mio !== null);
    title = 'Weltkarte: KI-Forschungsintensität (Stanford/CSET Publikationen pro Mio. Einw., 2024)';
    cbTitle = 'Pubs/Mio.';
    colorscale = [[0, '#eff6ff'], [0.35, '#93c5fd'], [0.7, '#2563eb'], [1, '#0f2942']];
  } else {
    rows = data.map_rows.filter((r) => r.delta_22_25 !== null);
    title = `Weltkarte: PISA-Veränderung in der GenAI-Ära (2022 → 2025 · ${subjectLabel(data.subject)})`;
    cbTitle = 'Δ 22→25';
    colorscale = [[0, '#c83e3b'], [0.5, '#f8fafc'], [1, '#0d9488']];
    zmid = 0;
  }

  document.getElementById('aiMapTitle').textContent = title;
  const zVals = rows.map((r) => (mode === 'adoption' ? r.ai_adoption : mode === 'pubs' ? Math.min(r.ai_pubs_per_mio, 500) : r.delta_22_25));

  Plotly.newPlot('chartAiMap', [{
    type: 'choropleth',
    locations: rows.map((r) => r.iso3),
    z: zVals,
    text: rows.map((r) =>
      `<b>${r.country}</b> (${r.region})<br>` +
      (r.ai_adoption !== null ? `GenAI-Adoption (Microsoft): <b>${fmt(r.ai_adoption, 1)}%</b><br>` : '') +
      (r.stud_ai_edu !== null ? `Lernende KI formale Bildung (EU): <b>${fmt(r.stud_ai_edu, 1)}%</b><br>` : '') +
      (r.ai_pubs_per_mio !== null ? `KI-Publikationen/Mio.: <b>${fmt(r.ai_pubs_per_mio, 1)}</b><br>` : '') +
      (r.score_2025 !== null ? `PISA 2025: <b>${fmt(r.score_2025, 1)}</b><br>` : '') +
      (r.delta_22_25 !== null ? `Δ GenAI-Ära (2022→25): <b>${fmtDelta(r.delta_22_25, 1, ' Pkt.')}</b>` : '')
    ),
    hoverinfo: 'text',
    colorscale,
    zmid,
    marker: { line: { color: '#fff', width: 0.7 } },
    colorbar: { title: { text: cbTitle, font: { size: 11 } }, thickness: 14, len: 0.78 },
  }], {
    ...BASE_LAYOUT,
    margin: { t: 4, r: 4, b: 4, l: 4 },
    geo: { showframe: false, showcoastlines: true, coastlinecolor: '#cbd5e1', showland: true, landcolor: '#f1f5f9', showocean: true, oceancolor: '#f8fafc', projection: { type: 'natural earth' } },
  }, PLOTLY_CFG);
}

function renderShadowAiChart(data) {
  // Show key European countries (or top/bottom 18 for crisp readability)
  let rows = data.shadow_chart;
  if (rows.length > 20) {
    // Always keep bottom 10 (incl. Germany) and top 10
    const bot = rows.slice(0, 10);
    const top = rows.slice(-10);
    rows = [...bot, ...top];
  }

  Plotly.newPlot('chartShadowAi', [
    {
      name: 'Formale Bildung (Eurostat I_IUAIFE)',
      type: 'bar', orientation: 'h',
      y: rows.map((r) => (r.iso3 === 'DEU' ? `★ ${r.country}` : r.country)),
      x: rows.map((r) => r.stud_edu),
      marker: { color: rows.map((r) => (r.iso3 === 'DEU' ? PALETTE.crimson : PALETTE.navy)) },
      hovertemplate: '<b>%{y}</b><br>Formale Bildung: %{x:.1f}%<extra></extra>',
    },
    {
      name: 'Schatten-KI-Lücke (Privat/Ungesteuert)',
      type: 'bar', orientation: 'h',
      y: rows.map((r) => (r.iso3 === 'DEU' ? `★ ${r.country}` : r.country)),
      x: rows.map((r) => r.shadow_gap),
      marker: { color: rows.map((r) => (r.iso3 === 'DEU' ? '#fca5a5' : '#cbd5e1')) },
      text: rows.map((r) => `+${fmt(r.shadow_gap, 0)} PP`),
      textposition: 'outside',
      hovertemplate: '<b>%{y}</b><br>Schatten-KI-Lücke: +%{x:.1f} PP<extra></extra>',
    },
  ], {
    ...BASE_LAYOUT,
    barmode: 'stack',
    margin: { t: 28, r: 48, b: 36, l: 135 },
    legend: { orientation: 'h', y: 1.1, x: 0, font: { size: 11 } },
    xaxis: { title: 'Anteil Lernende / Studierende (%)', gridcolor: PALETTE.grid, range: [0, 108] },
    yaxis: { automargin: true },
  }, PLOTLY_CFG);
}

function renderAiDivideChart(data) {
  let rows = data.divide_chart;
  if (rows.length > 18) {
    const keepIso = new Set(['DEU', 'CHE', 'AUT', 'EST', 'FIN', 'NOR', 'DNK', 'NLD', 'FRA', 'ESP', 'ITA', 'POL', 'CZE', 'SWE', 'BEL', 'MLT', 'ROU', 'BGR']);
    const filt = rows.filter((r) => keepIso.has(r.iso3));
    rows = filt.length >= 10 ? filt : rows.slice(-18);
  }

  const isEdu = STATE.aiDivideMode === 'edu';
  const lowVals = rows.map((r) => (isEdu ? r.edu_low : r.total_any));
  const highVals = rows.map((r) => (isEdu ? r.edu_high : r.youth_any));
  const yLabels = rows.map((r) => (r.iso3 === 'DEU' ? `★ ${r.country}` : r.country));

  // Build dumbbell connector segments
  const segX = [];
  const segY = [];
  rows.forEach((r, i) => {
    segX.push(lowVals[i], highVals[i], null);
    segY.push(yLabels[i], yLabels[i], null);
  });

  Plotly.newPlot('chartAiDivide', [
    {
      name: 'Kluft (PP)',
      type: 'scatter', mode: 'lines',
      x: segX, y: segY,
      line: { color: '#cbd5e1', width: 3 },
      hoverinfo: 'skip',
      showlegend: false,
    },
    {
      name: isEdu ? 'Niedrige Bildung (25–54 J.)' : 'Gesamtbevölkerung (16–74 J.)',
      type: 'scatter', mode: 'markers',
      x: lowVals, y: yLabels,
      marker: { color: PALETTE.crimson, size: 10 },
    },
    {
      name: isEdu ? 'Hohe Bildung (25–54 J.)' : 'Jugendliche (16–24 J.)',
      type: 'scatter', mode: 'markers',
      x: highVals, y: yLabels,
      marker: { color: PALETTE.teal, size: 10 },
    },
  ], {
    ...BASE_LAYOUT,
    margin: { t: 28, r: 22, b: 36, l: 125 },
    legend: { orientation: 'h', y: 1.1, x: 0, font: { size: 11 } },
    xaxis: { title: 'Anteil GenAI-Nutzender (%) — Eurostat 2025', gridcolor: PALETTE.grid, range: [0, 96] },
    yaxis: { automargin: true },
  }, PLOTLY_CFG);
}

function renderAiMatrixChart(data) {
  const pts = data.matrix.points;
  const avgX = data.matrix.avg_adoption;
  const avgY = data.matrix.avg_score;
  const highlight = new Set(['DEU', 'SGP', 'KOR', 'JPN', 'CHE', 'AUT', 'FRA', 'NLD', 'NOR', 'FIN', 'USA', 'GBR', 'ARE', 'BRA', 'TUR', 'POL']);

  Plotly.newPlot('chartAiMatrix', [{
    type: 'scatter',
    mode: 'markers+text',
    x: pts.map((p) => p.ai_adoption),
    y: pts.map((p) => p.score_2025),
    text: pts.map((p) => (highlight.has(p.iso3) ? p.country : '')),
    textposition: 'top center',
    textfont: { size: 10.5, color: '#0f172a' },
    marker: {
      size: pts.map((p) => Math.max(10, Math.min(34, 8 + Math.sqrt(p.ai_pubs_pm || 20) * 1.1))),
      color: pts.map((p) => (p.delta_22_25 !== null ? p.delta_22_25 : 0)),
      colorscale: [[0, '#c83e3b'], [0.5, '#f59e0b'], [1, '#0d9488']],
      cmin: -30,
      cmax: 20,
      line: { color: pts.map((p) => (p.iso3 === 'DEU' ? '#0f172a' : '#ffffff')), width: pts.map((p) => (p.iso3 === 'DEU' ? 2.8 : 1.2)) },
      colorbar: { title: 'Δ 22→25', thickness: 13 },
      opacity: 0.88,
    },
    customdata: pts.map((p) => [
      p.country,
      p.delta_22_25 !== null ? fmtDelta(p.delta_22_25, 1, ' Pkt.') : '—',
      p.ai_pubs_pm !== null ? fmt(p.ai_pubs_pm, 1) : '—',
      p.ai_workforce !== null ? `${fmt(p.ai_workforce, 2)}%` : '—',
    ]),
    hovertemplate: '<b>%{customdata[0]}</b><br>GenAI-Adoption: %{x:.1f}%<br>PISA 2025: %{y:.1f}<br>Δ 2022→25: %{customdata[1]}<br>KI-Pubs/Mio.: %{customdata[2]}<br>KI-Fachkräfte: %{customdata[3]}<extra></extra>',
  }], {
    ...BASE_LAYOUT,
    margin: { t: 24, r: 24, b: 46, l: 56 },
    xaxis: { title: 'Globale GenAI-Adoption (% der Erwerbsbevölkerung · Microsoft H2 2025)', gridcolor: PALETTE.grid },
    yaxis: { title: `PISA 2025 Score (${subjectLabel(data.subject)})`, gridcolor: PALETTE.grid },
    shapes: [
      { type: 'line', x0: avgX, x1: avgX, y0: 0, y1: 1, yref: 'paper', line: { color: '#94a3b8', width: 1.5, dash: 'dash' } },
      { type: 'line', y0: avgY, y1: avgY, x0: 0, x1: 1, xref: 'paper', line: { color: '#94a3b8', width: 1.5, dash: 'dash' } },
    ],
    annotations: [
      { x: 0.98, y: 0.97, xref: 'paper', yref: 'paper', text: '✦ KI- & Bildungs-Champions', showarrow: false, font: { size: 11, color: PALETTE.teal }, xanchor: 'right' },
      { x: 0.02, y: 0.97, xref: 'paper', yref: 'paper', text: 'Starke Basics · Aufholpotenzial KI', showarrow: false, font: { size: 11, color: PALETTE.navy }, xanchor: 'left' },
      { x: 0.98, y: 0.03, xref: 'paper', yref: 'paper', text: 'Hohe KI-Nutzung · Risiko Basics', showarrow: false, font: { size: 11, color: PALETTE.amber }, xanchor: 'right' },
      { x: 0.02, y: 0.03, xref: 'paper', yref: 'paper', text: 'Digital & strukturell zurück', showarrow: false, font: { size: 11, color: PALETTE.crimson }, xanchor: 'left' },
    ],
  }, PLOTLY_CFG);
}

// ==========================================================================
// PAGE 3: THESEN-PRÜFUNG (KI x PISA)
// ==========================================================================
async function loadThesesPage() {
  const resp = await fetch(`/api/theses?${queryParams()}`);
  const data = await resp.json();
  STATE.lastTheses = data;

  if (data.filter_note) showNotice(data.filter_note);
  document.getElementById('thesesContextTag').textContent = `Zyklus ${data.evaluated_year} · ${subjectLabel(data.evaluated_subject)}`;

  document.getElementById('masterThesisText').textContent = `„${data.master_thesis.statement}“`;
  const c = data.master_thesis.counts;
  document.getElementById('masterVerdictPills').innerHTML = `
    <span class="verdict-badge verdict-verified">✓ ${c.verified} VERIFIZIERT</span>
    <span class="verdict-badge verdict-falsified">✕ ${c.falsified} FALSIFIZIERT</span>
    ${c.partial ? `<span class="verdict-badge verdict-partial">◐ ${c.partial} TEILWEISE</span>` : ''}
  `;

  const [h1, h2, h3, h4] = data.hypotheses;
  populateThesisCard('h1', h1, [
    ['EU Lernende r', `${fmtDelta(h1.metrics.eu_r, 2, '')} (p=${h1.metrics.eu_p_display})`],
    ['n (EU)', h1.metrics.n_eu],
    ['Global ρ', `${fmtDelta(h1.metrics.global_rho, 2, '')} (p=${h1.metrics.global_p_display})`],
    ['n (Global)', h1.metrics.n_global],
  ]);
  populateThesisCard('h2', h2, [
    ['KI-Forschung r', `${fmtDelta(h2.metrics.pubs_log_r, 2, '')} (R²=${fmt((h2.metrics.pubs_log_r2 || 0) * 100, 1)}%)`],
    ['GenAI-Adoption r', `${fmtDelta(h2.metrics.adoption_r, 2, '')} (ρ=${fmtDelta(h2.metrics.adoption_rho, 2, '')})`],
    ['p-Wert', h2.metrics.pubs_p_display],
  ]);
  populateThesisCard('h3', h3, [
    ['Bildungsgraben', `+${fmt(h3.metrics.edu_divide_mean, 1)} PP (p=${h3.metrics.edu_divide_p_display})`],
    ['EU Formale KI', `${fmt(h3.metrics.stud_edu_mean, 1)}%`],
    ['DE Formale KI', `${fmt(h3.metrics.deu_stud_edu, 1)}%`],
    ['DE Schatten-KI', `+${fmt(h3.metrics.deu_shadow_gap, 1)} PP`],
  ]);
  populateThesisCard('h4', h4, [
    ['Ausgaben % BIP r', `${fmtDelta(h4.metrics.edu_r, 2, '')} (p=${h4.metrics.edu_p_display})`],
    ['OECD r', fmtDelta(h4.metrics.oecd_r, 2, '')],
    ['HDI r', fmtDelta(h4.metrics.hdi_r, 2, '')],
    ['Log-BIP R²', `${fmt((h4.metrics.log_gdp_r2 || 0) * 100, 1)}%`],
  ]);

  renderH1Chart(h1);
  renderH2Chart(h2);
  renderH3Chart(h3);
  renderH4Chart(h4);
}

function populateThesisCard(prefix, h, statPairs) {
  document.getElementById(`${prefix}Title`).textContent = h.title;
  document.getElementById(`${prefix}Claim`).textContent = `These: „${h.claim}“`;
  document.getElementById(`${prefix}Summary`).textContent = h.summary;
  const badge = document.getElementById(`${prefix}Verdict`);
  badge.textContent = h.verdict;
  badge.className = 'verdict-badge ' + (h.verdict === 'VERIFIZIERT' ? 'verdict-verified' : h.verdict === 'FALSIFIZIERT' ? 'verdict-falsified' : 'verdict-partial');
  document.getElementById(`${prefix}Stats`).innerHTML = statPairs.map(([k, v]) => `<div class="stat-chip">${k}:<strong>${v ?? '—'}</strong></div>`).join('');
}

function renderH1Chart(h1) {
  const isEu = STATE.h1Mode === 'eu' && h1.chart.eu_points.length >= 5;
  const pts = isEu ? h1.chart.eu_points : h1.chart.global_points;
  const line = isEu ? h1.chart.eu_trendline : h1.chart.global_trendline;
  const highlight = new Set(['DEU', 'CHE', 'AUT', 'EST', 'FIN', 'NOR', 'FRA', 'NLD', 'SGP', 'JPN', 'KOR', 'USA', 'ITA']);

  const traces = [{
    name: isEu ? 'Europäische Länder (Eurostat)' : 'Globale Länder (Microsoft)',
    type: 'scatter', mode: 'markers+text',
    x: pts.map((p) => p.x), y: pts.map((p) => p.y),
    text: pts.map((p) => (highlight.has(p.iso3) ? p.country : '')),
    textposition: 'top center', textfont: { size: 10 },
    marker: {
      size: pts.map((p) => (p.iso3 === 'DEU' ? 13 : 9)),
      color: pts.map((p) => (p.iso3 === 'DEU' ? PALETTE.crimson : p.is_oecd ? PALETTE.navy : PALETTE.teal)),
      opacity: 0.86, line: { color: '#fff', width: 1 },
    },
    customdata: pts.map((p) => [p.country, p.score !== null ? fmt(p.score, 1) : '—']),
    hovertemplate: '<b>%{customdata[0]}</b><br>GenAI-Nutzung: %{x:.1f}%<br>Δ PISA 2022→25: %{y:+.1f} Pkt.<br>PISA 2025: %{customdata[1]}<extra></extra>',
  }];

  if (line?.x_line) {
    traces.push({
      name: `OLS-Trend (r=${fmtDelta(line.r, 2, '')})`,
      type: 'scatter', mode: 'lines', x: line.x_line, y: line.y_line,
      line: { color: PALETTE.crimson, width: 2.4, dash: 'dash' },
    });
  }

  Plotly.newPlot('chartH1', traces, {
    ...BASE_LAYOUT,
    legend: { orientation: 'h', y: 1.15, x: 0, font: { size: 10.5 } },
    xaxis: { title: isEu ? 'Lernende mit GenAI-Nutzung (% · Eurostat 2025)' : 'Globale GenAI-Adoption (% · Microsoft H2 2025)', gridcolor: PALETTE.grid },
    yaxis: { title: 'Δ PISA in der GenAI-Ära (2022 → 2025)', gridcolor: PALETTE.grid, zeroline: true, zerolinewidth: 1.5, zerolinecolor: '#64748b' },
  }, PLOTLY_CFG);
}

function renderH2Chart(h2) {
  const isPubs = STATE.h2Mode === 'pubs';
  const pts = isPubs ? h2.chart.pubs_points : h2.chart.adoption_points;
  const line = isPubs ? h2.chart.pubs_trendline : h2.chart.adoption_trendline;
  const highlight = new Set(['DEU', 'SGP', 'JPN', 'KOR', 'EST', 'CHE', 'USA', 'FIN', 'ARE', 'BRA']);

  const traces = [{
    name: 'Länder (PISA 2025)',
    type: 'scatter', mode: 'markers+text',
    x: pts.map((p) => p.x), y: pts.map((p) => p.y),
    text: pts.map((p) => (highlight.has(p.iso3) ? p.country : '')),
    textposition: 'top center', textfont: { size: 10 },
    marker: {
      size: pts.map((p) => (p.iso3 === 'DEU' ? 13 : 8.5)),
      color: pts.map((p) => (p.iso3 === 'DEU' ? PALETTE.crimson : p.is_oecd ? PALETTE.navy : PALETTE.teal)),
      opacity: 0.85, line: { color: '#fff', width: 1 },
    },
    customdata: pts.map((p) => [p.country, isPubs ? `${fmt(p.pubs_pm, 1)} Pubs/Mio.` : `${fmt(p.x, 1)}% Adoption`]),
    hovertemplate: '<b>%{customdata[0]}</b><br>%{customdata[1]}<br>PISA 2025: %{y:.1f}<extra></extra>',
  }];

  if (line?.x_line) {
    traces.push({
      name: `OLS-Trend (r=${fmtDelta(line.r, 2, '')}, R²=${fmt((line.r2 || 0) * 100, 1)}%)`,
      type: 'scatter', mode: 'lines', x: line.x_line, y: line.y_line,
      line: { color: PALETTE.teal, width: 2.6 },
    });
  }

  Plotly.newPlot('chartH2', traces, {
    ...BASE_LAYOUT,
    legend: { orientation: 'h', y: 1.15, x: 0, font: { size: 10.5 } },
    xaxis: { title: isPubs ? 'KI-Forschungspublikationen / Mio. Einw. (log₁₀ · Stanford/CSET)' : 'Globale GenAI-Adoption (% · Microsoft H2 2025)', gridcolor: PALETTE.grid },
    yaxis: { title: 'PISA 2025 Score', gridcolor: PALETTE.grid },
  }, PLOTLY_CFG);
}

function renderH3Chart(h3) {
  const isShadow = STATE.h3Mode === 'shadow';
  let list = h3.chart.countries;
  const preferred = new Set(['DEU', 'CHE', 'AUT', 'EST', 'FIN', 'NOR', 'NLD', 'FRA', 'DNK', 'POL', 'ITA', 'ESP', 'MLT', 'SRB']);
  const sub = list.filter((c) => preferred.has(c.iso3));
  list = (sub.length >= 8 ? sub : list.slice(0, 14));

  if (isShadow) {
    list = [...list].sort((a, b) => a.shadow_gap - b.shadow_gap);
    Plotly.newPlot('chartH3', [{
      type: 'bar', orientation: 'h',
      y: list.map((c) => c.country),
      x: list.map((c) => c.shadow_gap),
      text: list.map((c) => `+${fmt(c.shadow_gap, 1)} PP`),
      textposition: 'outside',
      marker: { color: list.map((c) => (c.iso3 === 'DEU' ? PALETTE.crimson : PALETTE.navy)) },
    }], {
      ...BASE_LAYOUT,
      margin: { t: 10, r: 52, b: 36, l: 115 },
      xaxis: { title: 'Schatten-KI-Lücke: Lernende gesamt minus formale Bildung (PP)', gridcolor: PALETTE.grid, range: [0, Math.max(...list.map((c) => c.shadow_gap)) + 9] },
    }, PLOTLY_CFG);
  } else {
    list = list.filter((c) => c.edu_divide !== null).sort((a, b) => a.edu_divide - b.edu_divide);
    Plotly.newPlot('chartH3', [
      { name: 'Niedrige Bildung', type: 'bar', orientation: 'h', y: list.map((c) => c.country), x: list.map((c) => c.edu_low), marker: { color: PALETTE.crimson } },
      { name: 'Hohe Bildung', type: 'bar', orientation: 'h', y: list.map((c) => c.country), x: list.map((c) => c.edu_high), marker: { color: PALETTE.teal } },
    ], {
      ...BASE_LAYOUT,
      barmode: 'group',
      margin: { t: 24, r: 16, b: 36, l: 115 },
      legend: { orientation: 'h', y: 1.15, x: 0, font: { size: 10.5 } },
      xaxis: { title: 'GenAI-Nutzung (25–54 J., % · Eurostat 2025)', gridcolor: PALETTE.grid },
    }, PLOTLY_CFG);
  }
}

function renderH4Chart(h4) {
  const isEdu = STATE.h4Mode === 'edu';
  const highlight = new Set(['DEU', 'SGP', 'JPN', 'EST', 'FIN', 'USA', 'CHE', 'VNM']);

  if (isEdu) {
    const pts = h4.chart.edu_points;
    const traces = [{
      name: 'Länder',
      type: 'scatter', mode: 'markers+text',
      x: pts.map((p) => p.x), y: pts.map((p) => p.y),
      text: pts.map((p) => (highlight.has(p.iso3) ? p.country : '')),
      textposition: 'top center', textfont: { size: 10 },
      marker: { size: pts.map((p) => (p.iso3 === 'DEU' ? 13 : 8.5)), color: pts.map((p) => (p.iso3 === 'DEU' ? PALETTE.crimson : p.is_oecd ? PALETTE.navy : PALETTE.teal)), opacity: 0.85 },
    }];
    if (h4.chart.edu_trendline?.x_line) {
      traces.push({ name: `OLS (r=${fmtDelta(h4.metrics.edu_r, 2, '')})`, type: 'scatter', mode: 'lines', x: h4.chart.edu_trendline.x_line, y: h4.chart.edu_trendline.y_line, line: { color: PALETTE.crimson, width: 2, dash: 'dash' } });
    }
    Plotly.newPlot('chartH4', traces, {
      ...BASE_LAYOUT,
      legend: { orientation: 'h', y: 1.15, x: 0, font: { size: 10.5 } },
      xaxis: { title: 'Bildungsausgaben (% des BIP)', gridcolor: PALETTE.grid },
      yaxis: { title: 'PISA 2025 Score', gridcolor: PALETTE.grid },
    }, PLOTLY_CFG);
  } else {
    const pts = h4.chart.gdp_points;
    const traces = [
      {
        name: 'Länder', type: 'scatter', mode: 'markers+text',
        x: pts.map((p) => p.gdp), y: pts.map((p) => p.y),
        text: pts.map((p) => (highlight.has(p.iso3) ? p.country : '')),
        textposition: 'top center', textfont: { size: 10 },
        marker: { size: pts.map((p) => (p.iso3 === 'DEU' ? 13 : 8.5)), color: pts.map((p) => (p.iso3 === 'DEU' ? PALETTE.crimson : p.is_oecd ? PALETTE.navy : PALETTE.teal)), opacity: 0.85 },
      },
      { name: `Linear (R²=${fmt((h4.metrics.lin_gdp_r2 || 0) * 100, 1)}%)`, type: 'scatter', mode: 'lines', x: h4.chart.linear_curve.x, y: h4.chart.linear_curve.y, line: { color: PALETTE.slate, width: 2, dash: 'dot' } },
      { name: `Log-Sättigung (R²=${fmt((h4.metrics.log_gdp_r2 || 0) * 100, 1)}%)`, type: 'scatter', mode: 'lines', x: h4.chart.log_curve.x, y: h4.chart.log_curve.y, line: { color: PALETTE.teal, width: 2.8 } },
    ];
    Plotly.newPlot('chartH4', traces, {
      ...BASE_LAYOUT,
      legend: { orientation: 'h', y: 1.15, x: 0, font: { size: 10.5 } },
      xaxis: { title: 'BIP pro Kopf (PPP $)', gridcolor: PALETTE.grid },
      yaxis: { title: 'PISA 2025 Score', gridcolor: PALETTE.grid },
    }, PLOTLY_CFG);
  }
}

// ==========================================================================
// PAGE 4: DRILLDOWN & MULTI-COUNTRY BENCHMARK
// ==========================================================================
async function loadDrilldownPage() {
  const resp = await fetch(`/api/drilldown?${queryParams()}`);
  const data = await resp.json();
  STATE.lastDrilldown = data;

  renderBreadcrumb();
  renderTreemap(data);
  renderRegionBoxplot(data);
  renderDrillCountryTable(data.countries);
  await loadCompareStudio();
}

function renderBreadcrumb() {
  const bc = document.getElementById('drillBreadcrumb');
  let html = `<button class="crumb-btn" id="crumbWorld">🌍 Welt</button>`;
  if (STATE.region !== 'ALL') html += ` <span>›</span> <span class="crumb-current">${STATE.region}</span>`;
  if (STATE.income !== 'ALL') html += ` <span>›</span> <span class="crumb-current">${STATE.income}</span>`;
  bc.innerHTML = html;
  document.getElementById('crumbWorld').addEventListener('click', () => {
    STATE.region = 'ALL'; STATE.income = 'ALL';
    document.getElementById('slicerRegion').value = 'ALL';
    document.getElementById('slicerIncome').value = 'ALL';
    updateFilterBadge();
    loadDrilldownPage();
  });
}

function renderTreemap(data) {
  const countries = (data.countries || []).filter((c) => Number.isFinite(Number(c.score)));
  const div = document.getElementById('chartTreemap');
  if (!countries.length) {
    Plotly.newPlot(div, [], {
      ...BASE_LAYOUT,
      xaxis: { visible: false },
      yaxis: { visible: false },
      annotations: [{ text: 'Keine Länder im aktuellen Slicer-Filter vorhanden.', showarrow: false, font: { size: 13, color: '#64748b' } }],
    }, PLOTLY_CFG);
    return;
  }

  const isGap = data.gender === 'gap';
  const fmtScore = (v, dec = 0) => (isGap ? fmtDelta(v, 1, ' Pkt.') : `${fmt(v, dec)} Pkt.`);
  const worldMean = countries.reduce((acc, c) => acc + Number(c.score), 0) / countries.length;

  const labels = ['Welt'];
  const parents = [''];
  const values = [0];
  const scores = [worldMean];
  const texts = [fmtScore(worldMean, 1)];
  const hovers = [`<b>Welt (Filter-Auswahl)</b><br>Ø Score: <b>${fmtScore(worldMean, 1)}</b><br>Länder: ${countries.length}`];

  const regionsSeen = new Set();
  const regMap = {};
  (data.by_region || []).forEach((r) => { regMap[r.region_de] = r; });

  countries.forEach((c) => {
    if (!regionsSeen.has(c.region)) {
      regionsSeen.add(c.region);
      const rm = regMap[c.region];
      const regScore = rm && Number.isFinite(Number(rm.avg_score)) ? Number(rm.avg_score) : worldMean;
      const regCount = rm?.countries ?? countries.filter((x) => x.region === c.region).length;
      labels.push(c.region);
      parents.push('Welt');
      values.push(0);
      scores.push(regScore);
      texts.push(fmtScore(regScore, 1));
      hovers.push(
        `<b>${c.region}</b><br>Ø Score: <b>${fmtScore(regScore, 1)}</b><br>` +
        `Länder: ${regCount}` +
        (rm?.avg_ai_adoption != null ? `<br>Ø GenAI-Adoption: ${fmt(rm.avg_ai_adoption, 1)}%` : '') +
        `<br><i>Klick für Drilldown auf diese Region</i>`
      );
    }
    const sc = Number(c.score);
    labels.push(c.country);
    parents.push(c.region);
    values.push(1);
    scores.push(sc);
    texts.push(fmtScore(sc, 0));
    hovers.push(
      `<b>${c.country}</b> (${c.region})<br>` +
      `PISA-Score: <b>${fmtScore(sc, 1)}</b>` +
      (c.delta_2022 != null ? `<br>Δ 2022→2025: ${fmtDelta(c.delta_2022, 1, ' Pkt.')}` : '') +
      (c.ai_adoption != null ? `<br>GenAI-Adoption: ${fmt(c.ai_adoption, 1)}%` : '')
    );
  });

  Plotly.newPlot(div, [{
    type: 'treemap',
    labels,
    parents,
    values,
    text: texts,
    hovertext: hovers,
    texttemplate: '<b>%{label}</b><br>%{text}',
    hovertemplate: '%{hovertext}<extra></extra>',
    marker: {
      colors: scores,
      showscale: true,
      colorscale: [[0, '#c83e3b'], [0.45, '#f59e0b'], [0.72, '#14b8a6'], [1, '#0f2942']],
      line: { width: 1, color: '#fff' },
      colorbar: { title: isGap ? 'Gap' : 'Score', thickness: 12 },
    },
  }], { ...BASE_LAYOUT, margin: { t: 6, r: 6, b: 6, l: 6 } }, PLOTLY_CFG);

  div.on('plotly_click', (evt) => {
    const lbl = evt.points?.[0]?.label;
    if (lbl && STATE.meta?.regions.includes(lbl)) {
      STATE.region = lbl;
      document.getElementById('slicerRegion').value = lbl;
      updateFilterBadge();
      loadDrilldownPage();
    }
  });
}

function renderRegionBoxplot(data) {
  Plotly.newPlot('chartBoxplot', data.box_by_region.map((grp) => ({
    type: 'box', name: grp.region, y: grp.scores, text: grp.countries,
    boxpoints: 'all', jitter: 0.35, pointpos: 0,
    marker: { size: 6, color: PALETTE.regions[grp.region] || PALETTE.navy, opacity: 0.72 },
    line: { color: PALETTE.regions[grp.region] || PALETTE.navy },
  })), { ...BASE_LAYOUT, showlegend: false, margin: { t: 12, r: 14, b: 80, l: 48 }, yaxis: { title: 'PISA-Score', gridcolor: PALETTE.grid }, xaxis: { tickangle: -18 } }, PLOTLY_CFG);
}

async function loadCompareStudio() {
  renderCompareChips();
  const resp = await fetch(`/api/compare?countries=${encodeURIComponent(STATE.compareCountries.join(','))}&subject=${STATE.subject}`);
  const data = await resp.json();

  const lineColors = [PALETTE.crimson, '#6366f1', PALETTE.teal, PALETTE.navy, PALETTE.amber, '#db2777', '#059669', '#475569'];
  Plotly.newPlot('chartCompareTrend', data.trajectories.map((tr, i) => ({
    name: tr.name, x: tr.years, y: tr.scores, mode: 'lines+markers',
    line: { color: tr.iso3 === 'DEU' ? PALETTE.crimson : lineColors[i % lineColors.length], width: tr.iso3 === 'DEU' ? 3.2 : 2.2 },
    marker: { size: tr.iso3 === 'DEU' ? 8 : 6 },
  })), { ...BASE_LAYOUT, margin: { t: 24, r: 12, b: 36, l: 46 }, legend: { orientation: 'h', y: 1.18, x: 0, font: { size: 10.5 } }, xaxis: { gridcolor: PALETTE.grid }, yaxis: { title: 'PISA-Punkte', gridcolor: PALETTE.grid } }, PLOTLY_CFG);

  const prof = data.profiles;
  Plotly.newPlot('chartCompareProfile', [
    { name: 'Mathematik', type: 'bar', x: prof.map((p) => p.name), y: prof.map((p) => p.score_math), marker: { color: PALETTE.navy } },
    { name: 'Lesen', type: 'bar', x: prof.map((p) => p.name), y: prof.map((p) => p.score_read), marker: { color: PALETTE.crimson } },
    { name: 'Naturwiss.', type: 'bar', x: prof.map((p) => p.name), y: prof.map((p) => p.score_scie), marker: { color: PALETTE.teal } },
  ], { ...BASE_LAYOUT, barmode: 'group', margin: { t: 24, r: 12, b: 46, l: 46 }, legend: { orientation: 'h', y: 1.18, x: 0, font: { size: 10.5 } }, yaxis: { title: 'PISA-Punkte', gridcolor: PALETTE.grid, range: [320, 585] } }, PLOTLY_CFG);

  document.querySelector('#compareTable tbody').innerHTML = prof.map((p) => `
    <tr class="${p.iso3 === 'DEU' ? 'row-highlight' : ''}">
      <td><strong>${p.name}</strong></td>
      <td><strong>${fmt(p.score_comp, 1)}</strong></td>
      <td>${fmt(p.score_math, 1)}</td>
      <td>${fmt(p.score_read, 1)}</td>
      <td>${fmt(p.score_scie, 1)}</td>
      <td>${deltaSpan(p.delta2022_comp, 1)}</td>
      <td>${p.ai_adoption !== null ? fmt(p.ai_adoption, 1) + '%' : '—'}</td>
      <td>${p.stud_ai_edu !== null ? fmt(p.stud_ai_edu, 1) + '%' : '—'}</td>
      <td>${p.shadow_gap !== null ? '+' + fmt(p.shadow_gap, 1) + ' PP' : '—'}</td>
      <td>${fmt(p.ai_pubs_pm, 1)}</td>
      <td>${fmt(p.hdi, 3)}</td>
      <td><strong>${fmt(p.predicted_2028, 1)}</strong></td>
    </tr>`).join('');
}

function renderCompareChips() {
  const bar = document.getElementById('compareChips');
  const nameMap = {};
  (STATE.meta?.countries || []).forEach((c) => { nameMap[c.iso3] = c.country_name_de; });
  bar.innerHTML = STATE.compareCountries.map((iso) => `<span class="country-chip">${nameMap[iso] || iso}<button data-remove="${iso}" title="Entfernen">×</button></span>`).join('');
  bar.querySelectorAll('button[data-remove]').forEach((btn) => {
    btn.addEventListener('click', () => {
      if (STATE.compareCountries.length <= 1) return;
      STATE.compareCountries = STATE.compareCountries.filter((c) => c !== btn.dataset.remove);
      loadCompareStudio();
    });
  });
}

function renderDrillCountryTable(countries) {
  const q = (document.getElementById('countrySearchInput').value || '').trim().toLowerCase();
  const list = q ? countries.filter((c) => c.country.toLowerCase().includes(q) || c.region.toLowerCase().includes(q) || c.iso3.toLowerCase().includes(q)) : countries;

  document.querySelector('#drillCountryTable tbody').innerHTML = list.map((c, i) => `
    <tr class="${c.iso3 === 'DEU' ? 'row-highlight' : ''}">
      <td>${i + 1}</td>
      <td><strong>${c.country}</strong></td>
      <td>${c.region}</td>
      <td>${c.is_oecd ? '<span class="oecd-pill">OECD</span>' : 'Partner'}</td>
      <td><strong>${fmt(c.score, 1)}</strong></td>
      <td>${deltaSpan(c.delta_2022, 1)}</td>
      <td>${c.ai_adoption !== null ? fmt(c.ai_adoption, 1) + '%' : '—'}</td>
      <td>${c.stud_ai_edu !== null ? fmt(c.stud_ai_edu, 1) + '%' : '—'}</td>
      <td>${c.shadow_gap !== null ? '+' + fmt(c.shadow_gap, 1) + ' PP' : '—'}</td>
      <td>${fmt(c.ai_pubs_pm, 1)}</td>
      <td>${c.gdp !== null ? '$' + fmtInt(c.gdp) : '—'}</td>
      <td>${fmt(c.hdi, 3)}</td>
    </tr>`).join('');
}

// ==========================================================================
// PAGE 5: ML PREDICTION & WHAT-IF POLICY/KI SIMULATOR
// ==========================================================================
async function loadPredictionsPage() {
  const resp = await fetch(`/api/predictions?${queryParams({ focus_iso3: STATE.forecastCountry })}`);
  const data = await resp.json();
  STATE.lastPredictions = data;

  document.getElementById('predContextTag').textContent = `Scikit-Learn · ${subjectLabel(data.subject)} · Prognose 2028`;
  const sm = data.ml_summary.structural_model;
  const tf = data.ml_summary.temporal_forecast.metrics_by_subject[data.subject] || data.ml_summary.temporal_forecast.metrics_by_subject.COMP;
  const bestRow = sm.benchmarks.find((b) => b.is_best) || sm.benchmarks[0];
  const aiFeat = sm.feature_importance.find((f) => f.feature === 'log_ai_pubs_per_mio') || sm.feature_importance[0];

  document.getElementById('mlBestModel').textContent = sm.best_model;
  document.getElementById('mlBestR2').textContent = `CV R² = ${fmt(bestRow.cv_r2 * 100, 1)}% · RMSE = ${fmt(bestRow.cv_rmse, 1)} Pkt.`;
  document.getElementById('mlWfR2').textContent = `${fmt(tf.wf_2025_r2 * 100, 1)}%`;
  document.getElementById('mlWfErr').textContent = `Out-of-Time 2025: MAE = ${fmt(tf.wf_2025_mae, 1)} Pkt. · RMSE = ${fmt(tf.wf_2025_rmse, 1)}`;
  document.getElementById('mlTopAiFeature').textContent = `${fmt(aiFeat.share_pct, 1)}% Anteil`;
  document.getElementById('mlTopAiSub').textContent = aiFeat.label_de;
  document.getElementById('mlForecastCount').textContent = `${fmtInt(data.forecasts.length)} Länder`;

  renderFeatureImportance(sm);
  renderBenchmarkTable(sm.benchmarks);
  renderEfficiencyResiduals(sm);
  renderForecastCone(data.focus_forecast);
  renderForecastRankTable(data);

  if (!STATE.simBaseline || STATE.simCountry === STATE.forecastCountry) {
    STATE.simCountry = data.whatif_defaults.iso3;
    document.getElementById('simCountrySelect').value = STATE.simCountry;
    initSimulatorSliders(data.whatif_defaults);
    await runWhatIfSimulation();
  }
}

function renderFeatureImportance(sm) {
  const feats = [...sm.feature_importance].reverse();
  Plotly.newPlot('chartFeatureImportance', [{
    type: 'bar', orientation: 'h',
    y: feats.map((f) => f.label_de),
    x: feats.map((f) => f.share_pct),
    text: feats.map((f) => `${fmt(f.share_pct, 1)}%`),
    textposition: 'outside',
    marker: {
      color: feats.map((f) => (
        f.feature.includes('ai') ? PALETTE.teal : f.share_pct >= 20 ? PALETTE.navy : f.share_pct < 2 ? PALETTE.crimson : '#475569'
      )),
    },
  }], {
    ...BASE_LAYOUT,
    margin: { t: 8, r: 44, b: 36, l: 215 },
    xaxis: { title: 'Relativer Erklärungsanteil (%) · Türkis = KI-Faktoren', gridcolor: PALETTE.grid, range: [0, Math.max(...feats.map((f) => f.share_pct)) + 10] },
    yaxis: { automargin: true },
  }, PLOTLY_CFG);
}

function renderBenchmarkTable(rows) {
  document.querySelector('#mlBenchmarkTable tbody').innerHTML = rows.map((b) => `
    <tr class="${b.is_best ? 'row-highlight' : ''}">
      <td><strong>${b.model_name}</strong></td>
      <td>${fmt(b.cv_r2 * 100, 2)}%</td>
      <td>${fmt(b.cv_rmse, 2)}</td>
      <td>${fmt(b.cv_mae, 2)}</td>
      <td>${b.is_best ? '<span class="best-pill">★ Gewählt</span>' : 'Benchmark'}</td>
    </tr>`).join('');
}

function renderEfficiencyResiduals(sm) {
  const combined = [...sm.efficiency_laggards_2025.slice(0, 6), ...sm.efficiency_leaders_2025.slice(0, 6)]
    .sort((a, b) => a.efficiency_residual - b.efficiency_residual);
  Plotly.newPlot('chartEfficiency', [{
    type: 'bar', orientation: 'h',
    y: combined.map((c) => c.country_name_de),
    x: combined.map((c) => c.efficiency_residual),
    text: combined.map((c) => fmtDelta(c.efficiency_residual, 1, ' Pkt.')),
    textposition: 'outside',
    marker: { color: combined.map((c) => (c.efficiency_residual >= 0 ? PALETTE.teal : PALETTE.crimson)) },
    customdata: combined.map((c) => [fmt(c.score_comp, 1), fmt(c.structural_pred, 1)]),
    hovertemplate: '<b>%{y}</b><br>Ist 2025: %{customdata[0]}<br>ML-Erwartung: %{customdata[1]}<br>Residuum: %{x:+.1f} Pkt.<extra></extra>',
  }], {
    ...BASE_LAYOUT,
    margin: { t: 10, r: 54, b: 36, l: 135 },
    xaxis: { title: 'Abweichung Ist 2025 minus Makro-/KI-Erwartung (Pkt.)', gridcolor: PALETTE.grid, zeroline: true, zerolinewidth: 2, range: [Math.min(...combined.map((c) => c.efficiency_residual)) - 15, Math.max(...combined.map((c) => c.efficiency_residual)) + 15] },
  }, PLOTLY_CFG);
}

function renderForecastCone(ff) {
  if (!ff) return;
  const lastY = ff.hist_years[ff.hist_years.length - 1];
  const lastS = ff.hist_scores[ff.hist_scores.length - 1];
  const traces = [
    { name: '90%-Konfidenzintervall (2028)', type: 'scatter', x: [lastY, 2028, 2028, lastY], y: [lastS, ff.ci_high_2028, ff.ci_low_2028, lastS], fill: 'toself', fillcolor: 'rgba(13, 148, 136, 0.16)', line: { color: 'transparent' }, hoverinfo: 'skip' },
    { name: `Ist-Verlauf (${ff.country_name})`, type: 'scatter', mode: 'lines+markers', x: ff.hist_years, y: ff.hist_scores, line: { color: PALETTE.navy, width: 3 }, marker: { size: 7 } },
    { name: `ML-Prognose 2028 (${fmt(ff.predicted_2028, 1)})`, type: 'scatter', mode: 'lines+markers+text', x: [lastY, 2028], y: [lastS, ff.predicted_2028], text: ['', `${fmt(ff.predicted_2028, 1)} (${fmtDelta(ff.delta_vs_latest, 1, '')})`], textposition: 'top center', textfont: { size: 11, color: PALETTE.teal }, line: { color: PALETTE.teal, width: 3, dash: 'dash' }, marker: { size: 10, symbol: 'diamond' } },
  ];
  if (ff.predicted_2025_wf !== null) {
    traces.push({ name: `Walk-Forward Test 2025 (${fmt(ff.predicted_2025_wf, 1)})`, type: 'scatter', mode: 'markers', x: [2025], y: [ff.predicted_2025_wf], marker: { size: 10, color: PALETTE.amber, symbol: 'x', line: { width: 2 } } });
  }
  Plotly.newPlot('chartForecastCone', traces, {
    ...BASE_LAYOUT, margin: { t: 26, r: 28, b: 40, l: 50 },
    legend: { orientation: 'h', y: 1.15, x: 0, font: { size: 11 } },
    xaxis: { gridcolor: PALETTE.grid, dtick: 3, range: [Math.min(...ff.hist_years) - 0.8, 2029.5] },
    yaxis: { title: 'PISA-Punkte', gridcolor: PALETTE.grid },
  }, PLOTLY_CFG);
}

function renderForecastRankTable(data) {
  let rows = data.top_risers;
  if (STATE.forecastListMode === 'fallers') rows = data.top_fallers;
  else if (STATE.forecastListMode === 'top') rows = data.forecasts.slice(0, 12);

  document.querySelector('#forecastRankTable tbody').innerHTML = rows.map((r) => `
    <tr class="${r.iso3 === 'DEU' ? 'row-highlight' : ''}">
      <td><strong>${r.country}</strong></td>
      <td>${fmt(r.actual_latest, 1)}</td>
      <td><strong>${fmt(r.predicted_2028, 1)}</strong></td>
      <td>${deltaSpan(r.delta_vs_latest, 1)}</td>
      <td>${fmt(r.ci_low_2028, 0)}–${fmt(r.ci_high_2028, 0)}</td>
    </tr>`).join('');
}

function initSimulatorSliders(defaults) {
  STATE.simBaseline = { ...defaults };
  document.getElementById('simCountryLabel').textContent = defaults.country_name || defaults.iso3;
  document.getElementById('slAiAdopt').value = Math.min(75, Math.max(5, Math.round(defaults.ai_adoption_pct || 28)));
  document.getElementById('slAiPubs').value = Math.min(750, Math.max(5, Math.round(defaults.ai_pubs_per_mio || 150)));
  document.getElementById('slHdi').value = Math.min(0.98, Math.max(0.50, defaults.hdi || 0.90));
  document.getElementById('slGdp').value = Math.min(140000, Math.max(5000, Math.round(defaults.gdp_per_capita_ppp || 50000)));
  document.getElementById('slGini').value = Math.min(58, Math.max(22, defaults.gini_index || 33));
  document.getElementById('slEdu').value = Math.min(9.5, Math.max(1.5, defaults.edu_exp_pct_gdp || 4.8));
  updateSliderReadouts();
}

function updateSliderReadouts() {
  document.getElementById('valAiAdopt').textContent = `${fmtInt(document.getElementById('slAiAdopt').value)}%`;
  document.getElementById('valAiPubs').textContent = `${fmtInt(document.getElementById('slAiPubs').value)} / Mio.`;
  document.getElementById('valHdi').textContent = fmt(document.getElementById('slHdi').value, 3);
  document.getElementById('valGdp').textContent = `$${fmtInt(document.getElementById('slGdp').value)}`;
  document.getElementById('valGini').textContent = fmt(document.getElementById('slGini').value, 1);
  document.getElementById('valEdu').textContent = `${fmt(document.getElementById('slEdu').value, 1)}%`;
}

async function runWhatIfSimulation() {
  const payload = {
    iso3: STATE.simCountry,
    subject: STATE.subject,
    ai_adoption_pct: Number(document.getElementById('slAiAdopt').value),
    ai_pubs_per_mio: Number(document.getElementById('slAiPubs').value),
    hdi: Number(document.getElementById('slHdi').value),
    gdp_per_capita_ppp: Number(document.getElementById('slGdp').value),
    gini_index: Number(document.getElementById('slGini').value),
    edu_exp_pct_gdp: Number(document.getElementById('slEdu').value),
    internet_users_pct: STATE.simBaseline?.internet_users_pct ?? 90.0,
    is_oecd: STATE.simBaseline?.is_oecd ?? 1,
  };

  const resp = await fetch('/api/whatif', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload),
  });
  const res = await resp.json();

  document.getElementById('simScoreVal').textContent = fmt(res.simulated_score, 1);
  const deltaEl = document.getElementById('simDeltaBadge');
  deltaEl.textContent = fmtDelta(res.delta_points, 1, ' Pkt.');
  deltaEl.className = 'sim-delta ' + (res.delta_points > 0.2 ? 'pos' : res.delta_points < -0.2 ? 'neg' : '');

  document.getElementById('simBaseActual').textContent = res.actual_baseline_score !== null ? `${fmt(res.actual_baseline_score, 1)} Pkt.` : '—';
  document.getElementById('simRankChange').textContent = (res.baseline_rank && res.simulated_rank) ? `#${res.baseline_rank} → #${res.simulated_rank}` : '—';
  document.getElementById('simStructPred').textContent = `${fmt(res.structural_simulated_pred, 1)} Pkt.`;
  document.getElementById('simResidual').textContent = fmtDelta(res.efficiency_residual, 1, ' Pkt.');
}

// ==========================================================================
// PAGE 6: DATENMODELL, ETL AUDIT & DATA EXPLORER
// ==========================================================================
async function loadDataModelPage() {
  if (STATE.dataModelLoaded) return;
  const resp = await fetch('/api/data-model');
  const data = await resp.json();

  document.querySelector('#sourcesTable tbody').innerHTML = data.heterogeneous_sources.map((s) => `
    <tr>
      <td><strong>${s.id}</strong></td>
      <td><strong>${s.name}</strong><br><span style="color:#64748b;font-size:11px">${s.provider}</span></td>
      <td><span class="oecd-pill">${s.format}</span></td>
      <td>${s.granularity}</td>
    </tr>`).join('');

  document.getElementById('dqAuditList').innerHTML = (data.etl_audit?.data_quality_checks || []).map((c) => `
    <div class="dq-item">
      <div>
        <div class="dq-rule">${c.rule}</div>
        <div class="dq-detail">${c.detail}</div>
      </div>
      <span class="dq-pass">✓ ${c.status}</span>
    </div>`).join('');

  const sel = document.getElementById('explorerTableSelect');
  sel.innerHTML = data.schema_tables.map((t) => `<option value="${t.name}">${t.name} (${t.role} · ${fmtInt(t.rows)} Zeilen)</option>`).join('') +
    `<option value="mart_pisa_wide">mart_pisa_wide (Analytics Mart)</option>`;
  sel.value = 'fact_ai_education';

  await loadTablePreview('fact_ai_education');
  STATE.dataModelLoaded = true;
}

async function loadTablePreview(tableName) {
  const resp = await fetch(`/api/table/${encodeURIComponent(tableName)}?limit=35`);
  const data = await resp.json();
  document.getElementById('explorerTableMeta').textContent =
    `Tabelle ${data.table} · ${fmtInt(data.total_rows)} Zeilen gesamt · ${data.columns.length} Spalten (Vorschau: Top 35)`;
  const link = document.getElementById('btnExportCsv');
  link.href = `/api/export/${encodeURIComponent(tableName)}.csv`;
  link.textContent = `⬇ ${tableName}.csv herunterladen`;

  document.querySelector('#explorerPreviewTable thead').innerHTML = `<tr>${data.columns.map((c) => `<th>${c}</th>`).join('')}</tr>`;
  document.querySelector('#explorerPreviewTable tbody').innerHTML = data.rows
    .map((row) => `<tr>${data.columns.map((c) => `<td>${row[c] ?? '—'}</td>`).join('')}</tr>`)
    .join('');
}

document.addEventListener('DOMContentLoaded', initApp);
