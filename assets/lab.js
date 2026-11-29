/* =====================================================================
 *  lab.js  --  Green-wave race (1D illustration). The Monte Carlo section is assets/results.js (real SUMO data).
 * ===================================================================== */
(function () {
  'use strict';
  const D = window.ILIO, TS = window.TrafficSim;
  const $ = (s, r) => (r || document).querySelector(s), $$ = (s, r) => [].slice.call((r || document).querySelectorAll(s));
  const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
  const dprOf = () => Math.min(2, window.devicePixelRatio || 1);
  function fitCanvas(c) {
    const d = dprOf(), w = c.clientWidth, h = c.clientHeight;
    if (c.width !== Math.round(w * d) || c.height !== Math.round(h * d)) { c.width = Math.round(w * d); c.height = Math.round(h * d); }
    const g = c.getContext('2d'); g.setTransform(d, 0, 0, d, 0, 0); return { g, w, h };
  }
  function onVisible(el, cb) { new IntersectionObserver((en) => cb(en[0].isIntersecting), { threshold: 0.05 }).observe(el); }

  // ====================================================================== 1. RACE (1D)
  const ROAD = 1000, LIGHTS = [210, 430, 650, 870], CYC = 44, GREEN = 20, YEL = 3;
  class Road {
    constructor(spawn, offs, gw) {
      this.gw = gw; this.spawn = spawn; this.si = 0; this.offs = offs; this.t = spawn[0] - 1; this.cars = []; this.forced = LIGHTS.map(() => false);
      this.amb = null; this.done = false; this.time = 0; this.tStart = 0;
    }
    state(i) {
      if (this.forced[i]) return 'G';
      const tt = ((this.t + this.offs[i]) % CYC + CYC) % CYC;
      return tt < GREEN ? 'G' : tt < GREEN + YEL ? 'y' : 'r';
    }
    startAmb() { this.amb = { x: 0, v: 12, id: 'AMB' }; this.tStart = this.t; }
    step(dt) {
      this.t += dt;
      // spawn
      while (this.si < this.spawn.length && this.spawn[this.si] <= this.t) {
        const last = this.cars[this.cars.length - 1];
        if (!last || last.x > 12) { this.cars.push({ x: 0, v: 10 }); this.si++; } else break;
      }
      // forced green: the TraCI rule of `code`
      if (this.gw && this.amb && !this.done) {
        for (let i = 0; i < LIGHTS.length; i++) {
          const d = LIGHTS[i] - this.amb.x;
          if (d > -2) { if (d < 400 && this.state(i) !== 'G') this.forced[i] = true; break; }
        }
      }
      if (this.amb) for (let i = 0; i < LIGHTS.length; i++) if (this.forced[i] && this.amb.x > LIGHTS[i] + 12) this.forced[i] = false;   // setProgram(..., "0")
      // cars (IDM) – sorted by x descending
      const cars = this.cars;
      for (let k = 0; k < cars.length; k++) {
        const c = cars[k], lead = cars[k - 1];
        let gap = 1e9, vl = 14;
        if (lead) { gap = lead.x - c.x - 4.6; vl = lead.v; }
        for (let i = 0; i < LIGHTS.length; i++) {
          const d = LIGHTS[i] - c.x - 1;
          if (d > -1 && d < 120) { const s = this.state(i); if (s !== 'G' && (s === 'r' || c.v * c.v / 5 < d)) { if (d < gap) { gap = d; vl = 0; } } break; }
        }
        const v0 = 13.9, a = 1.9, b = 2.6, T = 1.3, s0 = 2.2;
        const s = Math.max(.1, gap + s0 - 2.2), dv = c.v - vl;
        const sStar = s0 + Math.max(0, c.v * T + c.v * dv / (2 * Math.sqrt(a * b)));
        const acc = a * (1 - Math.pow(c.v / v0, 4) - Math.pow(sStar / Math.max(s0, gap + s0), 2));
        c.v = clamp(c.v + acc * dt, 0, v0); c.x += c.v * dt;
      }
      this.cars = cars.filter((c) => c.x < ROAD + 20);
      // ambulance: not blocked by cars (they pull aside), only by red lights
      if (this.amb && !this.done) {
        const m = this.amb; let gap = 1e9;
        for (let i = 0; i < LIGHTS.length; i++) {
          const d = LIGHTS[i] - m.x - 1;
          if (d > -1) { const s = this.state(i); if (s !== 'G' && (s === 'r' || m.v * m.v / 7 < d)) gap = d; break; }
        }
        const v0 = 22, a = 3.4, b = 5.5, T = .6;
        const vsafe = gap < 1e8 ? -b * T + Math.sqrt(b * b * T * T + 2 * b * Math.max(0, gap)) : v0;
        m.v = clamp(Math.min(m.v + a * dt, v0, vsafe), 0, v0);
        m.x += m.v * dt;
        if (m.x >= ROAD) { this.done = true; this.time = this.t - this.tStart; }
      }
    }
  }
  const raceCv = $('#race');
  let race = null, raceSeed = 11, raceHold = 0, raceVisible = false, raceLast = performance.now();
  function newRace() {
    const rng = TS.mulberry32(raceSeed * 7919 + 13);
    const spawn = []; let t = -45; while (t < 200) { t += -Math.log(1 - rng()) / 0.36; spawn.push(t); }
    const offs = LIGHTS.map(() => rng() * CYC);
    const A = new Road(spawn, offs, false), B = new Road(spawn, offs, true);
    for (const r of [A, B]) { while (r.t < 0) r.step(0.25); r.startAmb(); }
    race = { A, B }; raceHold = 0;
  }
  function drawRoad(g, w, y0, h, R, label, col) {
    const x0 = 34, x1 = w - 24, sx = (m) => x0 + (m / ROAD) * (x1 - x0);
    g.fillStyle = 'rgba(10,16,32,.9)'; g.beginPath(); g.roundRect ? g.roundRect(x0 - 12, y0, x1 - x0 + 24, h, 12) : g.rect(x0 - 12, y0, x1 - x0 + 24, h); g.fill();
    g.strokeStyle = 'rgba(148,163,184,.12)'; g.stroke();
    const cy = y0 + h * .62, cyCar = y0 + h * .38;
    g.setLineDash([8, 10]); g.strokeStyle = 'rgba(148,163,184,.18)'; g.beginPath(); g.moveTo(x0, y0 + h * .5); g.lineTo(x1, y0 + h * .5); g.stroke(); g.setLineDash([]);
    g.font = '600 10.5px "JetBrains Mono", monospace'; g.fillStyle = col; g.textBaseline = 'middle'; g.fillText(label, x0, y0 + 11);
    // green-wave band
    if (R.gw && R.amb && !R.done) { const a = sx(R.amb.x), b = sx(Math.min(ROAD, R.amb.x + 400)); const gr = g.createLinearGradient(a, 0, b, 0); gr.addColorStop(0, 'rgba(52,211,153,.2)'); gr.addColorStop(1, 'rgba(52,211,153,0)'); g.fillStyle = gr; g.fillRect(a, y0 + 4, b - a, h - 8); }
    // lights
    LIGHTS.forEach((m, i) => {
      const s = R.state(i), c = s === 'G' ? '#34d399' : s === 'y' ? '#fbbf24' : '#fb7185', x = sx(m);
      g.strokeStyle = c; g.lineWidth = 3; g.shadowColor = c; g.shadowBlur = 10; g.beginPath(); g.moveTo(x, y0 + 16); g.lineTo(x, y0 + h - 8); g.stroke(); g.shadowBlur = 0; g.lineWidth = 1;
      if (R.forced[i]) { g.fillStyle = '#6ee7b7'; g.fillText('★', x - 4, y0 + 11); }
    });
    // cars
    g.fillStyle = '#facc15'; R.cars.forEach((c) => { const x = sx(c.x); g.globalAlpha = .9; g.beginPath(); g.roundRect ? g.roundRect(x - 6, cyCar - 3.5, 7, 7, 2) : g.rect(x - 6, cyCar - 3.5, 7, 7); g.fill(); }); g.globalAlpha = 1;
    // ambulance
    if (R.amb) {
      const x = sx(Math.min(R.amb.x, ROAD)), fl = Math.floor(performance.now() / 200) % 2;
      g.save(); g.shadowColor = fl ? '#ef4444' : '#3b82f6'; g.shadowBlur = 18; g.fillStyle = '#f8fafc'; g.beginPath(); g.roundRect ? g.roundRect(x - 8, cy - 4.5, 11, 9, 3) : g.rect(x - 8, cy - 4.5, 11, 9); g.fill(); g.fillStyle = fl ? '#ef4444' : '#3b82f6'; g.fillRect(x - 3, cy - 4.5, 3, 9); g.restore();
    }
    if (R.done) { g.fillStyle = '#fff'; g.font = '700 13px "Space Grotesk", sans-serif'; g.textAlign = 'right'; g.fillText('🏁 ' + R.time.toFixed(1) + ' s', x1 - 4, y0 + 11); g.textAlign = 'left'; }
  }
  function raceFrame(now) {
    const dtR = Math.min(.1, (now - raceLast) / 1000); raceLast = now;
    if (raceVisible && race) {
      const sp = 4; let n = Math.round(dtR * sp / .25); for (let i = 0; i < Math.max(1, n); i++) { race.A.step(.25); race.B.step(.25); }
      const { g, w, h } = fitCanvas(raceCv); g.clearRect(0, 0, w, h);
      drawRoad(g, w, 6, h / 2 - 10, race.A, 'A · χωρίς Green Wave', '#fb7185');
      drawRoad(g, w, h / 2 + 4, h / 2 - 10, race.B, 'B · με Green Wave (400 m)', '#34d399');
      // axis
      g.fillStyle = 'rgba(148,163,184,.5)'; g.font = '10px "JetBrains Mono"'; g.textBaseline = 'alphabetic';
      $('#race-a').innerHTML = (race.A.done ? race.A.time : race.A.t - race.A.tStart).toFixed(1) + '<span class="u">s</span>';
      $('#race-b').innerHTML = (race.B.done ? race.B.time : race.B.t - race.B.tStart).toFixed(1) + '<span class="u">s</span>';
      if (race.A.done && race.B.done) { raceHold += dtR; if (raceHold > 3.2) { raceSeed++; newRace(); } }
    }
    requestAnimationFrame(raceFrame);
  }
  if (raceCv) {
    newRace(); onVisible(raceCv, (v) => { raceVisible = v; raceLast = performance.now(); });
    $('#race-restart').addEventListener('click', () => { raceSeed++; newRace(); });
    requestAnimationFrame(raceFrame);
  }


})();
