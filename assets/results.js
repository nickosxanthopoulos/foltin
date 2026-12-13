/* =====================================================================
 *  results.js  --  section 05: real SUMO Monte Carlo results (assets/mc_results.js)
 *  6-8 scenarios x 30 runs from monte_carlo.py (M1 / M2 appear when the batch contains them).
 *  Nothing here is simulated in the browser.
 * ===================================================================== */
(function () {
  'use strict';
  const R = window.MC_RESULTS;
  const $ = (s, r) => (r || document).querySelector(s), $$ = (s, r) => [].slice.call((r || document).querySelectorAll(s));
  if (!R || !$('#mc-chart')) return;

  const ORDER = ['S0A', 'S0A_CRASH', 'S0A_WORKS', 'S0B', 'S0B_CRASH', 'S0B_WORKS', 'S0B_WORKS_M1', 'S0B_WORKS_M2'].filter((sc) => R.summary[sc]);
  const SC = {
    S0A:       { t: 'S0A', sub: 'Κανονική κίνηση', col: '#22d3ee', base: 'S0A' },
    S0A_CRASH: { t: 'S0A + ατύχημα', sub: 'Κανονική κίνηση', col: '#fda4af', base: 'S0A' },
    S0A_WORKS: { t: 'S0A + έργα', sub: 'Κανονική κίνηση', col: '#fb923c', base: 'S0A' },
    S0B:       { t: 'S0B', sub: 'Αιχμή (+30%)', col: '#a78bfa', base: 'S0B' },
    S0B_CRASH: { t: 'S0B + ατύχημα', sub: 'Αιχμή (+30%)', col: '#ef4444', base: 'S0B' },
    S0B_WORKS: { t: 'S0B + έργα', sub: 'Αιχμή (+30%)', col: '#f59e0b', base: 'S0B' },
    S0B_WORKS_M1: { t: 'S0B + έργα + M1', sub: 'Μέτρο M1: φανάρι', col: '#34d399', base: 'S0B', short: 'έργα + M1' },
    S0B_WORKS_M2: { t: 'S0B + έργα + M2', sub: 'Μέτρο M2: παράκαμψη', col: '#60a5fa', base: 'S0B', short: 'έργα + M2' },
  };
  const SHOWN = ['all_mean_total_delay_s', 'all_total_delay_h', 'amb_response_time_s', 'car_mean_total_delay_s', 'bus_mean_total_delay_s', 'truck_mean_total_delay_s', 'all_CO2_kg', 'teleports'];
  let metric = 'all_mean_total_delay_s';
  const M = (k) => R.metrics[k];
  const fmt = (x, k) => x == null ? '—' : Number(x).toLocaleString('el-GR', { maximumFractionDigits: M(k).dec, minimumFractionDigits: M(k).dec });
  const sum = (sc, k) => (R.summary[sc] || {})[k];
  const pct = (a, b) => (b ? (a / b - 1) * 100 : 0);
  const runsOf = (sc) => R.runs.filter((r) => r.sc === sc);

  function fitCanvas(c) {
    const d = Math.min(2, window.devicePixelRatio || 1), w = c.clientWidth, h = c.clientHeight;
    if (c.width !== Math.round(w * d) || c.height !== Math.round(h * d)) { c.width = Math.round(w * d); c.height = Math.round(h * d); }
    const g = c.getContext('2d'); g.setTransform(d, 0, 0, d, 0, 0); return { g, w, h };
  }
  function niceMax(v) { const p = Math.pow(10, Math.floor(Math.log10(v || 1))); for (const m of [1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10]) if (m * p >= v) return m * p; return 10 * p; }

  // ---------------------------------------------------------------- cards (one per scenario)
  function cards() {
    const k = 'all_mean_total_delay_s', ka = 'amb_response_time_s';
    $('#mc-cards').innerHTML = ORDER.map((sc, i) => {
      const s = SC[sc], m = sum(sc, k), b = sum(s.base, k), a = sum(sc, ka);
      const d = sc === s.base ? null : pct(m.mean, b.mean);
      return '<div class="card p-5 reveal d' + (i % 3) + '"><div class="flex items-center justify-between"><span class="mono text-[13px] font-bold" style="color:' + s.col + '">' + sc + '</span><span class="text-[11px] text-slate-500">' + s.sub + '</span></div>' +
        '<div class="mt-3 flex items-end gap-2"><span class="stat-big text-white !text-[2.4rem]">' + Math.round(m.mean) + '</span><span class="text-slate-400 mb-1.5 text-sm">s / όχημα</span>' +
        (d == null ? '<span class="ml-auto mb-1.5 text-[11px] mono text-slate-500">βάση</span>' : '<span class="ml-auto mb-1.5 text-[12px] mono font-semibold ' + (d > 0 ? 'text-rose-300' : 'text-emerald-300') + '">' + (d > 0 ? '+' : '') + Math.round(d) + '% vs ' + s.base + '</span>') + '</div>' +
        '<div class="mt-1 text-[11.5px] mono text-slate-500">95%: ' + Math.round(m.ci95_low) + '–' + Math.round(m.ci95_high) + ' s · ' + m.runs + ' runs</div>' +
        '<div class="mt-3 pt-3 border-t hair grid grid-cols-2 gap-2 text-[12px]"><div><div class="text-slate-500">Ασθενοφόρο</div><div class="text-slate-200 mono">' + (a ? Math.round(a.mean) + ' s' : '—') + '</div></div><div><div class="text-slate-500">Ώρες καθυστέρησης</div><div class="text-slate-200 mono">' + fmt(sum(sc, 'all_total_delay_h').mean, 'all_total_delay_h') + ' h</div></div></div></div>';
    }).join('');
  }

  // ---------------------------------------------------------------- metric chips
  function chips() {
    $('#mc-metrics').innerHTML = '<span class="eyebrow !text-slate-500 mr-1">Μέγεθος</span>' + SHOWN.map((k) => '<button class="chip' + (k === metric ? ' on' : '') + '" data-k="' + k + '">' + M(k).label + '</button>').join('');
    $$('#mc-metrics .chip').forEach((b) => b.addEventListener('click', () => { metric = b.dataset.k; chips(); draw(); table(); }));
  }

  // ---------------------------------------------------------------- strip chart (every run + mean + 95% CI)
  let pts = [];
  function draw() {
    const c = $('#mc-chart'); const { g, w, h } = fitCanvas(c); g.clearRect(0, 0, w, h); pts = [];
    const vals = R.runs.map((r) => r[metric]).filter((x) => x != null);
    const top = niceMax(Math.max(...vals, 1) * 1.05), L = 52, B = h - 44, T = 16, Wp = w - L - 12;
    g.font = '11px "JetBrains Mono", monospace'; g.textBaseline = 'middle';
    for (let i = 0; i <= 4; i++) {
      const y = B - (B - T) * i / 4; g.strokeStyle = 'rgba(148,163,184,.1)'; g.beginPath(); g.moveTo(L, y); g.lineTo(w - 8, y); g.stroke();
      g.fillStyle = '#64748b'; g.textAlign = 'right'; g.fillText(fmt(top * i / 4, metric), L - 8, y);
    }
    g.save(); g.translate(13, (B + T) / 2); g.rotate(-Math.PI / 2); g.textAlign = 'center'; g.fillStyle = '#64748b'; g.fillText(M(metric).unit || 'πλήθος', 0, 0); g.restore();
    const cw = Wp / ORDER.length, yOf = (v) => B - (B - T) * v / top;
    ORDER.forEach((sc, i) => {
      const s = SC[sc], x0 = L + cw * i + cw / 2, st = sum(sc, metric);
      if (i === 3) { g.strokeStyle = 'rgba(148,163,184,.25)'; g.setLineDash([4, 5]); g.beginPath(); g.moveTo(L + cw * 3, T); g.lineTo(L + cw * 3, B); g.stroke(); g.setLineDash([]); }
      if (st) {
        const y1 = yOf(st.ci95_high), y0 = yOf(st.ci95_low), bw = Math.min(54, cw * .55);
        g.fillStyle = s.col + '22'; g.strokeStyle = s.col + '88'; g.lineWidth = 1; g.fillRect(x0 - bw / 2, y1, bw, Math.max(2, y0 - y1)); g.strokeRect(x0 - bw / 2, y1, bw, Math.max(2, y0 - y1));
      }
      // runs (deterministic jitter)
      runsOf(sc).forEach((r) => {
        const v = r[metric]; if (v == null) return;
        const jx = (((r.run * 9301 + 49297) % 233280) / 233280 - .5) * Math.min(46, cw * .5), x = x0 + jx, y = yOf(v);
        g.fillStyle = s.col + 'cc'; g.beginPath(); g.arc(x, y, 3.1, 0, 6.2832); g.fill(); pts.push({ x, y, r, sc });
      });
      if (st) { const y = yOf(st.mean), bw = Math.min(64, cw * .7); g.strokeStyle = '#f8fafc'; g.lineWidth = 2.5; g.beginPath(); g.moveTo(x0 - bw / 2, y); g.lineTo(x0 + bw / 2, y); g.stroke(); g.lineWidth = 1; }
      g.textAlign = 'center'; g.fillStyle = s.col; g.font = '600 11.5px "JetBrains Mono", monospace'; g.fillText(s.short || sc.replace(/_/g, ' + ').replace('CRASH', 'ατύχ.').replace('WORKS', 'έργα'), x0, B + 15);
      g.fillStyle = '#64748b'; g.font = '11px "JetBrains Mono", monospace'; g.fillText(st ? fmt(st.mean, metric) : '—', x0, B + 31);
    });
  }
  // tooltip
  const tip = $('#mc-tip');
  $('#mc-chart').addEventListener('mousemove', (e) => {
    const rc = e.currentTarget.getBoundingClientRect(), mx = e.clientX - rc.left, my = e.clientY - rc.top;
    let best = null, bd = 64; pts.forEach((p) => { const d = (p.x - mx) ** 2 + (p.y - my) ** 2; if (d < bd) { bd = d; best = p; } });
    if (!best) { tip.classList.add('hidden'); return; }
    const r = best.r;
    tip.innerHTML = '<div class="mono text-cy text-[11px]">' + best.sc + ' · run ' + r.run + '</div><div class="text-white font-semibold">' + fmt(r[metric], metric) + ' ' + (M(metric).unit || '') + '</div>' +
      (r.crash_edge ? '<div class="text-slate-400">ατύχημα: <span class="mono">' + r.crash_edge + '</span><br>step ' + Math.round(r.crash_start_s) + ' · ' + Math.round(r.crash_duration_s / 60) + ' λεπτά</div>' : '') +
      '<div class="text-slate-500">ασθενοφόρο ' + (r.amb_response_time_s != null ? Math.round(r.amb_response_time_s) + ' s' : '—') + '</div>';
    tip.classList.remove('hidden'); tip.style.left = (e.clientX + 14) + 'px'; tip.style.top = (e.clientY - 10) + 'px';
  });
  $('#mc-chart').addEventListener('mouseleave', () => tip.classList.add('hidden'));

  // ---------------------------------------------------------------- table for the selected metric
  function table() {
    const u = M(metric).unit ? ' ' + M(metric).unit : '';
    $('#mc-table').innerHTML = '<div class="eyebrow !text-slate-500">' + M(metric).label + '</div>' + ORDER.map((sc) => {
      const s = SC[sc], st = sum(sc, metric), b = sum(s.base, metric); if (!st) return '';
      const d = sc === s.base || !b ? null : pct(st.mean, b.mean);
      return '<div class="flex items-center justify-between gap-3 rounded-xl border hair bg-slate-950/40 px-3.5 py-2.5"><span class="flex items-center gap-2"><i class="dot" style="background:' + s.col + '"></i><span class="mono text-[12.5px] text-slate-200">' + sc + '</span></span>' +
        '<span class="text-right"><span class="mono text-white">' + fmt(st.mean, metric) + u + '</span> <span class="mono text-[11px] text-slate-500">±' + fmt(st.ci95_high - st.mean, metric) + '</span>' +
        (d == null ? '' : '<span class="block mono text-[11px] ' + (d > 0 ? 'text-rose-300' : 'text-emerald-300') + '">' + (d > 0 ? '+' : '') + Math.round(d) + '% vs ' + s.base + '</span>') + '</span></div>';
    }).join('');
    const a = sum('S0A', 'all_mean_total_delay_s').mean, b = sum('S0B', 'all_mean_total_delay_s').mean, bw = sum('S0B_WORKS', 'all_mean_total_delay_s').mean, bc = sum('S0B_CRASH', 'all_mean_total_delay_s');
    $('#mc-note').innerHTML = '<b class="text-slate-200">Τι βλέπουμε:</b> με +30% κίνηση η μέση καθυστέρηση ανεβαίνει από <b class="text-white">' + Math.round(a) + ' s</b> σε <b class="text-white">' + Math.round(b) + ' s</b>. Στην αιχμή τα έργα την ανεβάζουν στα <b class="text-amber-300">' + Math.round(bw) + ' s</b> (' + Math.round(pct(bw, b)) + '% πάνω). Το ατύχημα έχει το μεγαλύτερο εύρος (' + Math.round(bc.min) + '–' + Math.round(bc.max) + ' s): εξαρτάται από το <i>πού</i> και <i>πόσο</i> έγινε — γι’ αυτό χρειάζεται Monte Carlo.' +
      ['S0B_WORKS_M1', 'S0B_WORKS_M2'].filter((m) => sum(m, 'all_mean_total_delay_s')).map((m) => ' Με το μέτρο <b class="text-emerald-300">' + m.slice(-2) + '</b> (' + (m.endsWith('M1') ? 'περισσότερο πράσινο στον κεντρικό δρόμο' : 'παράκαμψη για μέρος των οδηγών') + ') τα έργα δίνουν <b class="text-white">' + Math.round(sum(m, 'all_mean_total_delay_s').mean) + ' s</b>.').join('');
  }

  // ---------------------------------------------------------------- crash scatter: duration vs delay
  function crash() {
    const c = $('#mc-crash'); const { g, w, h } = fitCanvas(c); g.clearRect(0, 0, w, h);
    const k = 'all_mean_total_delay_s', rs = R.runs.filter((r) => r.crash_duration_s && /CRASH/.test(r.sc));
    if (!rs.length) return;
    const L = 52, B = h - 34, T = 14, Rr = w - 12, xmin = 900, xmax = 2400, ymax = niceMax(Math.max(...rs.map((r) => r[k])) * 1.05);
    const X = (v) => L + (v - xmin) / (xmax - xmin) * (Rr - L), Y = (v) => B - v / ymax * (B - T);
    g.font = '11px "JetBrains Mono", monospace'; g.textBaseline = 'middle';
    for (let i = 0; i <= 4; i++) { const y = B - (B - T) * i / 4; g.strokeStyle = 'rgba(148,163,184,.1)'; g.beginPath(); g.moveTo(L, y); g.lineTo(Rr, y); g.stroke(); g.fillStyle = '#64748b'; g.textAlign = 'right'; g.fillText(Math.round(ymax * i / 4), L - 8, y); }
    for (let m = 15; m <= 40; m += 5) { const x = X(m * 60); g.fillStyle = '#64748b'; g.textAlign = 'center'; g.fillText(m + "'", x, B + 14); }
    g.fillText('διάρκεια ατυχήματος (λεπτά)', (L + Rr) / 2, B + 28);
    ['S0A', 'S0B'].forEach((base) => { const st = sum(base, k); if (!st) return; const y = Y(st.mean); g.strokeStyle = SC[base].col + '88'; g.setLineDash([5, 5]); g.beginPath(); g.moveTo(L, y); g.lineTo(Rr, y); g.stroke(); g.setLineDash([]); g.fillStyle = SC[base].col; g.textAlign = 'left'; g.fillText(base + ' χωρίς ατύχημα', L + 6 + (base === 'S0B' ? 150 : 0), y - 9); });
    rs.forEach((r) => { g.fillStyle = SC[r.sc].col + 'd0'; g.beginPath(); g.arc(X(r.crash_duration_s), Y(r[k]), 4, 0, 6.2832); g.fill(); });
    g.textAlign = 'right'; g.fillStyle = SC.S0A_CRASH.col; g.fillText('● S0A + ατύχημα', Rr, T + 4); g.fillStyle = SC.S0B_CRASH.col; g.fillText('● S0B + ατύχημα', Rr, T + 20);
    g.save(); g.translate(13, (B + T) / 2); g.rotate(-Math.PI / 2); g.textAlign = 'center'; g.fillStyle = '#64748b'; g.fillText('s / όχημα', 0, 0); g.restore();
  }

  $('#mc-gen').textContent = 'Παράχθηκαν ' + R.generated + ' · ' + R.runs.length + ' runs · warm-up ' + R.settings.warmup_end + ' s · teleport ' + R.settings.teleport + ' s';
  cards(); chips(); table();
  const redraw = () => { draw(); crash(); };
  window.addEventListener('resize', redraw);
  new IntersectionObserver((en) => { if (en[0].isIntersecting) redraw(); }, { threshold: 0.05 }).observe($('#lab'));
  setTimeout(redraw, 60);
})();
