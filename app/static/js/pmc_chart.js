/**
 * Performance Management Chart – Plotly.js
 *
 * Visualizza CTL (Fitness), ATL (Fatica), TSB (Forma) e TSS giornaliero
 * con dual-axis: asse Y sinistro per CTL/ATL/TSB, asse Y destro per TSS bars.
 *
 * Convenzione colori:
 *   CTL (Fitness)  → Blu  #3b82f6
 *   ATL (Fatica)   → Rosso #ef4444
 *   TSB (Forma)    → Verde/Arancio in base al segno
 *   TSS bars       → Viola semitrasparente #a78bfa
 */

const PMC_COLORS = {
  ctl: '#3b82f6',
  atl: '#ef4444',
  tsb_pos: '#10b981',
  tsb_neg: '#f59e0b',
  tss: 'rgba(167,139,250,0.5)',
  grid: 'rgba(255,255,255,0.05)',
  text: '#9ca3af',
  zero: 'rgba(255,255,255,0.15)',
  // Zone TSB
  zone_peak:    'rgba(16,185,129,0.06)',   // +5 → +25  forma ottimale
  zone_fresh:   'rgba(59,130,246,0.04)',   // > +25       troppo riposato
  zone_fatigue: 'rgba(239,68,68,0.06)',    // < -10       fatica accumulata
};

/**
 * Costruisce i marker colorati per la linea TSB:
 * verde sopra lo zero, arancione sotto.
 */
function buildTsbColors(tsb) {
  return tsb.map(v => v >= 0 ? PMC_COLORS.tsb_pos : PMC_COLORS.tsb_neg);
}

/**
 * Carica i dati PMC via API e ridisegna il grafico.
 * @param {number} days - Numero di giorni da visualizzare (30–730)
 */
async function loadPMC(days = 90) {
  const chartDiv = document.getElementById('pmc-chart');
  if (!chartDiv) return;

  // Indicatore di caricamento
  chartDiv.innerHTML =
    '<div class="d-flex align-items-center justify-content-center h-100 text-secondary">' +
    '<span class="spinner-border spinner-border-sm me-2"></span>Caricamento PMC...</div>';

  let data;
  try {
    const res = await fetch(`/api/pmc-data?days=${days}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    data = await res.json();
  } catch (err) {
    chartDiv.innerHTML =
      `<div class="text-center text-danger py-5">
        <i class="bi bi-exclamation-triangle me-2"></i>
        Errore caricamento dati: ${err.message}
      </div>`;
    return;
  }

  chartDiv.innerHTML = '';  // pulisci prima del render

  const { dates, ctl, atl, tsb, tss } = data;

  if (!dates || dates.length === 0) {
    chartDiv.innerHTML =
      '<div class="text-center text-secondary py-5">' +
      '<i class="bi bi-bar-chart me-2"></i>' +
      'Nessun dato disponibile. Aggiungi attività con TSS calcolato.</div>';
    return;
  }

  // ── Trace TSS (barre, asse Y destro) ─────────────────────────────────────
  const traceTSS = {
    name: 'TSS',
    x: dates,
    y: tss,
    type: 'bar',
    yaxis: 'y2',
    marker: { color: PMC_COLORS.tss },
    hovertemplate: '<b>TSS</b>: %{y:.0f}<br>%{x}<extra></extra>',
  };

  // ── Trace CTL ─────────────────────────────────────────────────────────────
  const traceCTL = {
    name: 'CTL – Fitness',
    x: dates,
    y: ctl,
    mode: 'lines',
    line: { color: PMC_COLORS.ctl, width: 2.5, shape: 'spline', smoothing: 0.3 },
    fill: 'tozeroy',
    fillcolor: 'rgba(59,130,246,0.07)',
    hovertemplate: '<b>CTL</b>: %{y:.1f}<br>%{x}<extra></extra>',
  };

  // ── Trace ATL ─────────────────────────────────────────────────────────────
  const traceATL = {
    name: 'ATL – Fatica',
    x: dates,
    y: atl,
    mode: 'lines',
    line: { color: PMC_COLORS.atl, width: 2, shape: 'spline', smoothing: 0.3, dash: 'dot' },
    hovertemplate: '<b>ATL</b>: %{y:.1f}<br>%{x}<extra></extra>',
  };

  // ── Trace TSB ─────────────────────────────────────────────────────────────
  const traceTSB = {
    name: 'TSB – Forma',
    x: dates,
    y: tsb,
    mode: 'lines+markers',
    line: { width: 1.5, shape: 'spline' },
    // Colore dinamico per ogni punto via marker
    marker: {
      color: buildTsbColors(tsb),
      size: 3,
      line: { width: 0 },
    },
    // Usiamo un colore di linea unico (il fill colorato per segno è nel marker)
    line: { color: 'rgba(255,255,255,0.25)', width: 1 },
    fill: 'tozeroy',
    fillcolor: 'rgba(16,185,129,0.05)',
    hovertemplate: '<b>TSB</b>: %{y:.1f}<br>%{x}<extra></extra>',
  };

  // ── Layout ────────────────────────────────────────────────────────────────
  const layout = {
    paper_bgcolor: 'transparent',
    plot_bgcolor:  'transparent',
    font:  { family: 'system-ui, sans-serif', color: PMC_COLORS.text, size: 12 },
    margin: { t: 20, b: 50, l: 55, r: 55 },

    // Linea zero TSB
    shapes: [
      {
        type: 'line', xref: 'paper', yref: 'y',
        x0: 0, x1: 1, y0: 0, y1: 0,
        line: { color: PMC_COLORS.zero, width: 1, dash: 'dash' },
      },
    ],

    // Legenda
    legend: {
      orientation: 'h',
      x: 0, y: 1.02, xanchor: 'left', yanchor: 'bottom',
      bgcolor: 'transparent',
      font: { size: 11 },
    },

    // Asse X
    xaxis: {
      gridcolor:     PMC_COLORS.grid,
      linecolor:     PMC_COLORS.grid,
      tickfont:      { size: 10 },
      tickformat:    '%d %b',
      tickangle:     -30,
      showspikes:    true,
      spikecolor:    'rgba(255,255,255,0.15)',
      spikemode:     'across',
      spikethickness: 1,
    },

    // Asse Y sinistro: CTL / ATL / TSB
    yaxis: {
      title:     { text: 'CTL / ATL / TSB', standoff: 8 },
      gridcolor:  PMC_COLORS.grid,
      linecolor:  PMC_COLORS.grid,
      zeroline:   true,
      zerolinecolor: PMC_COLORS.zero,
      tickfont:   { size: 10 },
    },

    // Asse Y destro: TSS
    yaxis2: {
      title:     { text: 'TSS', standoff: 8 },
      overlaying: 'y',
      side:       'right',
      gridcolor:  'transparent',
      linecolor:  PMC_COLORS.grid,
      tickfont:   { size: 10 },
    },

    hovermode: 'x unified',
    hoverlabel: {
      bgcolor:     '#1e293b',
      bordercolor: 'rgba(255,255,255,0.12)',
      font:        { size: 12 },
    },
  };

  const config = {
    responsive:    true,
    displaylogo:   false,
    modeBarButtonsToRemove: ['select2d', 'lasso2d', 'toImage'],
    toImageButtonOptions: {
      format: 'png',
      filename: `PMC_${days}giorni`,
      height: 600,
      width: 1200,
    },
  };

  Plotly.newPlot('pmc-chart', [traceTSS, traceCTL, traceATL, traceTSB], layout, config);
}
