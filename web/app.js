'use strict';
/* Dashboard + layout viewer. All numbers come from data/summary.json and data/layouts/*.json */
const $ = (s, r = document) => r.querySelector(s);
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const fmt = (x, d = 3) => (x == null || isNaN(x)) ? '–' : Number(x).toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
const fmtI = x => (x == null || isNaN(x)) ? '–' : Math.round(x).toLocaleString('en-US');
const FAM_ORDER = ['shelf', 'A', 'B', 'C', 'D'];
const SHAPES = { shelf: 'cross', A: 'circle', B: 'square', C: 'triangle', D: 'diamond' };
let S = null;               // summary
const famLabel = k => (S.families.find(f => f.key === k) || {}).label || k;
const runByName = n => S.runs.find(r => r.name === n);
const isDark = () => { const t = document.documentElement.dataset.theme; return t ? t === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches; };
const cssVar = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const mean = a => a.reduce((x, y) => x + y, 0) / (a.length || 1);

/* ---------- tooltip ---------- */
const tip = $('#tip');
function showTip(html, x, y) {
  tip.innerHTML = html; tip.hidden = false;
  const w = tip.offsetWidth, h = tip.offsetHeight;
  let l = x + 14, t = y + 14;
  if (l + w > innerWidth - 8) l = x - w - 14;
  if (t + h > innerHeight - 8) t = y - h - 14;
  tip.style.left = Math.max(4, l) + 'px'; tip.style.top = Math.max(4, t) + 'px';
}
const hideTip = () => { tip.hidden = true; };

/* ---------- markers ---------- */
function marker(shape, x, y, cls, r = 5, extra = '') {
  const a = `class="mk ${cls}" ${extra}`;
  switch (shape) {
    case 'square': return `<rect ${a} x="${x - r}" y="${y - r}" width="${2 * r}" height="${2 * r}" rx="1"/>`;
    case 'triangle': return `<path ${a} d="M${x} ${y - r - 1}L${x + r + 1} ${y + r}L${x - r - 1} ${y + r}Z"/>`;
    case 'diamond': return `<path ${a} d="M${x} ${y - r - 1}L${x + r + 1} ${y}L${x} ${y + r + 1}L${x - r - 1} ${y}Z"/>`;
    case 'cross': return `<path class="mk line ${cls}" d="M${x - r} ${y - r}L${x + r} ${y + r}M${x + r} ${y - r}L${x - r} ${y + r}" ${extra}/>`;
    default: return `<circle ${a} cx="${x}" cy="${y}" r="${r}"/>`;
  }
}
const niceMax = (v, step) => Math.ceil(v / step) * step;

/* ================= KPI ================= */
function renderKPI() {
  const maxInst = Math.max(...S.runs.map(r => r.n_inst));
  const cands = Object.entries(S.best).filter(([k]) => k !== 'shelf').map(([k, n]) => runByName(n))
    .filter(r => r && r.n_inst >= 0.9 * maxInst && r.invalid === 0);
  const tiles = $('#tiles');
  if (!cands.length) { tiles.innerHTML = '<p class="muted">Chưa có run đủ điều kiện.</p>'; return; }
  const top = cands.sort((a, b) => b.mean_nub - a.mean_nub)[0];
  const base = S.best.shelf && runByName(S.best.shelf);
  const sets = Object.keys(top.per_set);
  const bs = base ? sets.filter(s => base.per_set[s]) : [];
  const bm = f => bs.length ? mean(bs.map(f)) : null;
  const baseNub = bm(s => base.per_set[s][0] / S.instances[s].UB);
  const baseUtil = bm(s => base.per_set[s][1]);
  const baseRt = bm(s => base.per_set[s][3]);
  const vr = (top.n_inst - top.invalid) / top.n_inst;
  const cmp = (v, d, suf = '') => v == null ? '' : `Mốc sàn shelf: <b>${fmt(v, d)}${suf}</b>`;
  const T = (k, v, c) => `<div class="tile"><div class="k">${k}</div><div class="v">${v}</div><div class="cmp">${c}</div></div>`;
  $('#kpiNote').innerHTML = `Họ <b>${esc(famLabel(top.family))}</b>, run <code>${esc(top.name)}</code>, ${top.n_inst} instance (mini_30). Chỉ xét các run đủ ≥ 90% instance và 0 lỗi hợp lệ.`;
  tiles.innerHTML =
    T('Trung bình n / UB', fmt(top.mean_nub, 3), cmp(baseNub, 3)) +
    T('Trung bình utilization', fmt(top.mean_util * 100, 1) + '%', cmp(baseUtil == null ? null : baseUtil * 100, 1, '%')) +
    T('Tỷ lệ hợp lệ', fmt(vr * 100, 0) + '%', `${top.n_inst - top.invalid}/${top.n_inst} instance qua validator`) +
    T('Thời gian chạy trung bình', fmt(top.rt_mean, 1) + ' s', `lớn nhất ${fmt(top.rt_max, 1)} s` + (baseRt == null ? '' : ` · shelf ${fmt(baseRt, 2)} s`)) +
    T('Trung bình n', fmt(top.mean_n, 1), `UB trung bình ${fmt(mean(sets.map(s => S.instances[s].UB)), 1)}`);
}

/* ================= Comparison ================= */
function renderLegend() {
  $('#famLegend').innerHTML = FAM_ORDER.filter(k => S.runs.some(r => r.family === k)).map(k =>
    `<span class="f-${k}"><svg width="14" height="14" viewBox="-7 -7 14 14" aria-hidden="true">${marker(SHAPES[k], 0, 0, 'f-' + k, 4)}</svg>${esc(famLabel(k))}</span>`).join('');
}
function renderBars() {
  const only = $('#onlyBest').checked;
  let h = '';
  for (const k of FAM_ORDER) {
    let rs = S.runs.filter(r => r.family === k);
    if (only) rs = rs.filter(r => r.is_best);
    if (!rs.length) continue;
    rs = rs.slice().sort((a, b) => b.mean_nub - a.mean_nub);
    h += `<div class="grp">${esc(famLabel(k))}</div>`;
    for (const r of rs) {
      const tags = (r.n_inst < 30 ? `<span class="tag">${r.n_inst} inst</span>` : '') + (r.invalid ? `<span class="tag" style="color:var(--bad)">${r.invalid} lỗi</span>` : '');
      h += `<div class="brow f-${k} ${r.is_best ? 'best' : ''}" data-run="${esc(r.name)}"><div class="nm" title="${esc(r.name)}">${esc(r.name)}${tags}</div>
        <div class="track"><div class="bar" style="width:${(r.mean_nub * 100).toFixed(2)}%"></div></div><div class="val">${fmt(r.mean_nub, 3)}</div></div>`;
    }
  }
  const el = $('#bars'); el.innerHTML = h + '<p class="muted small">Trục: 0 đến 1 (n/UB = 1 nghĩa là đạt cận trên theo diện tích). Run đậm là run tốt nhất của họ.</p>';
  el.querySelectorAll('.brow').forEach(row => {
    const r = runByName(row.dataset.run);
    row.addEventListener('pointermove', e => showTip(`<b>${esc(r.name)}</b><br>n/UB ${fmt(r.mean_nub, 3)} · util ${fmt(r.mean_util * 100, 1)}%<br>mean n ${fmt(r.mean_n, 1)} · ${r.n_inst} instance<br>lỗi hợp lệ: ${r.invalid} · TB ${fmt(r.rt_mean, 1)} s`, e.clientX, e.clientY));
    row.addEventListener('pointerleave', hideTip);
  });
}
const COLS = [
  ['name', 'Run', r => r.name, 's'], ['family', 'Họ', r => FAM_ORDER.indexOf(r.family), 'f'], ['n_inst', '#inst', r => r.n_inst, 'i'],
  ['mean_n', 'TB n', r => r.mean_n, 1], ['mean_nub', 'TB n/UB', r => r.mean_nub, 3], ['mean_util', 'TB util', r => r.mean_util * 100, 1],
  ['invalid', 'Không hợp lệ', r => r.invalid, 'i'], ['rt_mean', 'TB s', r => r.rt_mean, 1], ['rt_max', 'Max s', r => r.rt_max, 1], ['oracle', 'Oracle', r => r.oracle_checked ? 1 : 0, 'o']];
let sortCol = 'mean_nub', sortDir = -1;
function renderTable() {
  const col = COLS.find(c => c[0] === sortCol);
  const rs = S.runs.slice().sort((a, b) => {
    const x = col[2](a), y = col[2](b);
    return (typeof x === 'string' ? x.localeCompare(y) : x - y) * sortDir;
  });
  const th = COLS.map(c => `<th aria-sort="${c[0] === sortCol ? (sortDir > 0 ? 'ascending' : 'descending') : 'none'}"><button data-c="${c[0]}" type="button">${c[1]}${c[0] === sortCol ? (sortDir > 0 ? ' ▲' : ' ▼') : ''}</button></th>`).join('');
  const tr = rs.map(r => `<tr class="${r.is_best ? 'best' : ''}"><td>${esc(r.name)}${r.is_best ? ' <span class="tag">tốt nhất họ</span>' : ''}</td>
    <td class="f-${r.family}"><span class="dot"></span>${esc(r.family === 'shelf' ? 'Shelf' : r.family)}</td><td>${r.n_inst}</td><td>${fmt(r.mean_n, 1)}</td><td>${fmt(r.mean_nub, 3)}</td>
    <td>${fmt(r.mean_util * 100, 1)}%</td><td>${r.invalid}</td><td>${fmt(r.rt_mean, 1)}</td><td>${fmt(r.rt_max, 1)}</td><td>${r.oracle_checked ? 'có' : 'chưa'}</td></tr>`).join('');
  $('#runTable').innerHTML = `<thead><tr>${th}</tr></thead><tbody>${tr}</tbody>`;
  $('#runTable').querySelectorAll('th button').forEach(b => b.onclick = () => {
    const c = b.dataset.c; if (c === sortCol) sortDir = -sortDir; else { sortCol = c; sortDir = c === 'name' || c === 'family' ? 1 : -1; }
    renderTable();
  });
}
function renderPerInst() {
  const sets = S.sets.slice().sort((a, b) => S.instances[a].UB - S.instances[b].UB || a.localeCompare(b));
  const fams = FAM_ORDER.filter(k => S.best[k]);
  const W = 900, H = 340, m = { l: 40, r: 10, t: 12, b: 62 };
  const ymax = niceMax(Math.max(...sets.map(s => S.instances[s].UB)), 5);
  const x = i => m.l + (i + .5) * (W - m.l - m.r) / sets.length, y = v => H - m.b - v * (H - m.t - m.b) / ymax;
  let g = '';
  for (let v = 0; v <= ymax; v += 5) g += `<line class="gl" x1="${m.l}" x2="${W - m.r}" y1="${y(v)}" y2="${y(v)}"/><text x="${m.l - 6}" y="${y(v) + 4}" text-anchor="end">${v}</text>`;
  g += `<text transform="translate(12 ${(H - m.b + m.t) / 2}) rotate(-90)" text-anchor="middle">số bộ n</text>`;
  const dx = fams.length > 1 ? 11 : 0;
  sets.forEach((s, i) => {
    const cx = x(i);
    g += `<line x1="${cx - 9}" x2="${cx + 9}" y1="${y(S.instances[s].UB)}" y2="${y(S.instances[s].UB)}" stroke="var(--ink)" stroke-width="2"/>`;
    g += `<text transform="translate(${cx + 3} ${H - m.b + 8}) rotate(60)" font-size="10">${s.slice(-3)}</text>`;
    fams.forEach((k, j) => {
      const r = runByName(S.best[k]); const v = r && r.per_set[s]; if (!v) return;
      g += marker(SHAPES[k], cx + (j - (fams.length - 1) / 2) * dx * 0.55, y(v[0]), 'f-' + k, 3.5);
    });
    g += `<rect data-s="${s}" x="${cx - (W - m.l - m.r) / sets.length / 2}" y="${m.t}" width="${(W - m.l - m.r) / sets.length}" height="${H - m.t - m.b}" fill="transparent"/>`;
  });
  g += `<line class="ax" x1="${m.l}" x2="${W - m.r}" y1="${y(0)}" y2="${y(0)}"/>`;
  g += `<text x="${W / 2}" y="${H - 4}" text-anchor="middle">instance (số cuối của set_XXXXXX, sắp theo UB tăng dần) · vạch ngang đậm = UB</text>`;
  const el = $('#perInst'); el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="n so với UB cho từng instance">${g}</svg>`;
  el.querySelectorAll('rect[data-s]').forEach(rc => {
    const s = rc.dataset.s;
    rc.addEventListener('pointermove', e => {
      let h = `<b>${s}</b> · UB ${S.instances[s].UB} · ${S.instances[s].per_kit} chi tiết/bộ`;
      fams.forEach(k => { const r = runByName(S.best[k]); const v = r.per_set[s]; if (v) h += `<div class="r f-${k}"><svg width="12" height="12" viewBox="-6 -6 12 12">${marker(SHAPES[k], 0, 0, 'f-' + k, 3)}</svg>${esc(famLabel(k).split(' ')[0] === 'Mốc' ? 'shelf' : k)}: n = <b>${v[0]}</b> (${fmt(v[0] / S.instances[s].UB, 2)})</div>`; });
      showTip(h, e.clientX, e.clientY);
    });
    rc.addEventListener('pointerleave', hideTip);
    rc.addEventListener('click', () => { $('#selSet').value = s; $('#selSet').dispatchEvent(new Event('change')); $('#viewer').scrollIntoView({ behavior: 'smooth' }); });
  });
}
function renderScatter() {
  const W = 700, H = 340, m = { l: 48, r: 14, t: 12, b: 42 };
  const xmin = 0.1, xmax = 200, lx = Math.log10;
  const xs = v => m.l + (lx(Math.max(v, xmin)) - lx(xmin)) / (lx(xmax) - lx(xmin)) * (W - m.l - m.r);
  const ys0 = Math.floor(Math.min(...S.runs.map(r => r.mean_nub)) * 10) / 10 - 0.05, ys1 = 1;
  const ys = v => H - m.b - (v - ys0) / (ys1 - ys0) * (H - m.t - m.b);
  let g = '';
  for (let v = Math.ceil(ys0 * 10) / 10; v <= 1.0001; v += 0.1) g += `<line class="gl" x1="${m.l}" x2="${W - m.r}" y1="${ys(v)}" y2="${ys(v)}"/><text x="${m.l - 6}" y="${ys(v) + 4}" text-anchor="end">${v.toFixed(1)}</text>`;
  [0.1, 1, 10, 100].forEach(v => g += `<line class="gl" y1="${m.t}" y2="${H - m.b}" x1="${xs(v)}" x2="${xs(v)}"/><text x="${xs(v)}" y="${H - m.b + 16}" text-anchor="middle">${v < 1 ? '≤0.1' : v} s</text>`);
  g += `<text x="${(W + m.l) / 2}" y="${H - 6}" text-anchor="middle">thời gian chạy trung bình / instance (log)</text><text transform="translate(12 ${(H - m.b) / 2}) rotate(-90)" text-anchor="middle">TB n / UB</text>`;
  S.runs.forEach((r, i) => { g += marker(SHAPES[r.family], xs(r.rt_mean), ys(r.mean_nub), 'f-' + r.family, r.is_best ? 7 : 4.5, `data-i="${i}" opacity="${r.is_best ? 1 : .6}"`); });
  const el = $('#scatter'); el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Thời gian chạy so với n/UB">${g}</svg>`;
  el.querySelectorAll('.mk').forEach(mk => {
    const r = S.runs[+mk.dataset.i]; if (!r) return;
    mk.addEventListener('pointermove', e => showTip(`<b>${esc(r.name)}</b><br>n/UB ${fmt(r.mean_nub, 3)} · TB ${fmt(r.rt_mean, 1)} s<br>${r.n_inst} instance`, e.clientX, e.clientY));
    mk.addEventListener('pointerleave', hideTip);
  });
}

/* ================= Viewer ================= */
const layCache = {};
async function loadSet(s) {
  if (!layCache[s]) layCache[s] = fetch(`data/layouts/${s}.json`).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); });
  return layCache[s];
}
/* build world polygons for a built-in placement list */
function buildPolys(doc, lay) {
  const types = doc.pieces.map(p => {
    const n = p.v.length / 2; let mx = 0, my = 0;
    for (let i = 0; i < n; i++) { mx += p.v[2 * i]; my += p.v[2 * i + 1]; }
    return { id: p.id, v: p.v, n, mx: mx / n, my: my / n };
  });
  return lay.pl.map(([kit, ti, th, qx, qy]) => {
    const t = types[ti], c = Math.cos(th), s = Math.sin(th), pts = new Float64Array(t.n * 2);
    for (let i = 0; i < t.n; i++) { const dx = t.v[2 * i] - t.mx, dy = t.v[2 * i + 1] - t.my; pts[2 * i] = qx + c * dx - s * dy; pts[2 * i + 1] = qy + s * dx + c * dy; }
    return mkPoly(kit, t.id, pts);
  });
}
function mkPoly(kit, pid, pts) {
  let x0 = 1e18, y0 = 1e18, x1 = -1e18, y1 = -1e18;
  for (let i = 0; i < pts.length; i += 2) { x0 = Math.min(x0, pts[i]); x1 = Math.max(x1, pts[i]); y0 = Math.min(y0, pts[i + 1]); y1 = Math.max(y1, pts[i + 1]); }
  return { kit, pid, pts, bb: [x0, y0, x1, y1] };
}
function pip(pts, x, y) {
  let ins = false;
  for (let i = 0, j = pts.length - 2; i < pts.length; j = i, i += 2) {
    const xi = pts[i], yi = pts[i + 1], xj = pts[j], yj = pts[j + 1];
    if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) ins = !ins;
  }
  return ins;
}
const kitColor = k => `hsl(${(k * 137.508) % 360} ${isDark() ? 52 : 58}% ${isDark() ? 52 : 58}%)`;

class Pane {
  constructor(parent, view, getProg, title) {
    this.view = view; this.getProg = getProg; this.polys = []; this.meta = null; this.hover = -1; this.pts = new Map();
    this.el = document.createElement('div'); this.el.className = 'pane';
    this.el.innerHTML = `<div class="hd"><b></b><span class="muted small"></span></div><canvas class="cv" aria-label="Layout trên khổ vải"></canvas><div class="stats"></div>`;
    parent.appendChild(this.el);
    this.cv = $('canvas', this.el); this.ctx = this.cv.getContext('2d');
    this.bind(); this.resize();
  }
  bind() {
    const cv = this.cv;
    cv.addEventListener('wheel', e => { e.preventDefault(); const r = cv.getBoundingClientRect(), px = e.clientX - r.left, py = e.clientY - r.top; this.zoomAt(px, py, Math.exp(-e.deltaY * 0.0015)); }, { passive: false });
    cv.addEventListener('pointerdown', e => { cv.setPointerCapture(e.pointerId); this.pts.set(e.pointerId, [e.clientX, e.clientY]); this.last = null; cv.classList.add('drag'); hideTip(); });
    cv.addEventListener('pointermove', e => {
      const r = cv.getBoundingClientRect();
      if (this.pts.has(e.pointerId)) {
        const prev = this.pts.get(e.pointerId);
        if (this.pts.size === 1) { this.view.tx += e.clientX - prev[0]; this.view.ty += e.clientY - prev[1]; this.view.user = true; this.pts.set(e.pointerId, [e.clientX, e.clientY]); this.onView(); }
        else if (this.pts.size === 2) {
          const o = [...this.pts.entries()].find(([id]) => id !== e.pointerId)[1];
          const d0 = Math.hypot(prev[0] - o[0], prev[1] - o[1]), d1 = Math.hypot(e.clientX - o[0], e.clientY - o[1]);
          this.pts.set(e.pointerId, [e.clientX, e.clientY]);
          if (d0 > 0) this.zoomAt((e.clientX + o[0]) / 2 - r.left, (e.clientY + o[1]) / 2 - r.top, d1 / d0);
        }
        return;
      }
      this.doHover(e.clientX - r.left, e.clientY - r.top, e);
    });
    const up = e => { this.pts.delete(e.pointerId); if (!this.pts.size) cv.classList.remove('drag'); };
    cv.addEventListener('pointerup', up); cv.addEventListener('pointercancel', up);
    cv.addEventListener('pointerleave', () => { if (this.hover >= 0) { this.hover = -1; this.draw(); } hideTip(); });
  }
  zoomAt(px, py, f) {
    const v = this.view, k = Math.min(Math.max(v.k * f, v.k0 * 0.5), v.k0 * 80), f2 = k / v.k;
    v.tx = px - (px - v.tx) * f2; v.ty = py - (py - v.ty) * f2; v.k = k; v.user = true; this.onView();
  }
  doHover(px, py, e) {
    const v = this.view, x = (px - v.tx) / v.k, y = (v.ty - py) / v.k, lim = Math.min(this.getProg(), this.polys.length);
    let hit = -1;
    for (let i = lim - 1; i >= 0; i--) { const p = this.polys[i], b = p.bb; if (x >= b[0] && x <= b[2] && y >= b[1] && y <= b[3] && pip(p.pts, x, y)) { hit = i; break; } }
    if (hit !== this.hover) { this.hover = hit; this.draw(); }
    if (hit >= 0) { const p = this.polys[hit]; showTip(`<b>${esc(p.pid)}</b><br>kit (set_id) ${p.kit}<br>đặt thứ #${hit + 1} theo file output`, e.clientX, e.clientY); } else hideTip();
  }
  resize() {
    const r = this.cv.getBoundingClientRect(), d = devicePixelRatio || 1;
    this.w = r.width; this.h = r.height; this.cv.width = Math.round(r.width * d); this.cv.height = Math.round(r.height * d); this.d = d;
  }
  onView() { this.onViewCb && this.onViewCb(); }
  fit() {
    const v = this.view, L = this.meta ? this.meta.L : 6000, W = this.meta ? this.meta.W : 1500, pad = 14;
    v.k = v.k0 = Math.min((this.w - 2 * pad) / L, (this.h - 2 * pad) / W);
    v.tx = (this.w - L * v.k) / 2; v.ty = (this.h + W * v.k) / 2; v.user = false;
  }
  setData(polys, meta) { this.polys = polys; this.meta = meta; this.hover = -1; this.renderStats(); }
  renderStats() {
    const m = this.meta; if (!m) return;
    $('b', this.el).textContent = m.title; $('.hd span', this.el).textContent = m.sub || '';
    const badge = m.valid === true ? '<span class="badge ok">hợp lệ</span>' : m.valid === false ? '<span class="badge no">không hợp lệ</span>' : '<span class="badge na">chưa kiểm tra</span>';
    const st = (k, v) => `<div>${k}<b>${v}</b></div>`;
    $('.stats', this.el).innerHTML = st('n (số bộ)', m.n == null ? '–' : m.n) + st('UB', m.UB == null ? '–' : m.UB) + st('n / UB', m.n == null || !m.UB ? '–' : fmt(m.n / m.UB, 3)) +
      st('utilization', m.util == null ? '–' : fmt(m.util * 100, 2) + '%') + st('WA (mm²)', m.WA == null ? '–' : fmtI(m.WA)) + st('Kiểm tra', badge) + st('Runtime', m.rt == null ? '–' : fmt(m.rt, 1) + ' s');
  }
  draw() {
    const c = this.ctx, d = this.d, v = this.view, L = this.meta ? this.meta.L : 6000, W = this.meta ? this.meta.W : 1500;
    c.setTransform(d, 0, 0, d, 0, 0); c.clearRect(0, 0, this.w, this.h);
    c.fillStyle = cssVar('--fabric'); c.fillRect(v.tx, v.ty - W * v.k, L * v.k, W * v.k);
    c.strokeStyle = cssVar('--ink3'); c.lineWidth = 1; c.setLineDash([4, 3]); c.strokeRect(v.tx, v.ty - W * v.k, L * v.k, W * v.k); c.setLineDash([]);
    c.fillStyle = cssVar('--ink3'); c.font = '11px system-ui'; c.textBaseline = 'top';
    c.fillText(`${L} mm`, v.tx + 2, v.ty + 3); c.save(); c.textAlign = 'right'; c.fillText(`${W} mm`, v.tx - 3, v.ty - W * v.k); c.restore();
    const lim = Math.min(Math.floor(this.getProg()), this.polys.length), edge = isDark() ? 'rgba(0,0,0,.55)' : 'rgba(0,0,0,.45)';
    c.lineWidth = 0.8; c.lineJoin = 'round';
    for (let i = 0; i < lim; i++) {
      const p = this.polys[i], pts = p.pts; c.beginPath();
      c.moveTo(v.tx + pts[0] * v.k, v.ty - pts[1] * v.k);
      for (let j = 2; j < pts.length; j += 2) c.lineTo(v.tx + pts[j] * v.k, v.ty - pts[j + 1] * v.k);
      c.closePath(); c.fillStyle = kitColor(p.kit); c.globalAlpha = .92; c.fill(); c.globalAlpha = 1;
      c.strokeStyle = (i === this.hover) ? cssVar('--ink') : edge; c.lineWidth = i === this.hover ? 2 : 0.8; c.stroke();
    }
  }
}

const V = { prog: 1, max: 1, playing: false, view: { k: 1, k0: 1, tx: 0, ty: 0, user: false }, panes: [], doc: null, token: 0 };
const panesEl = $('#panes');
function ensurePanes(n) {
  while (V.panes.length < n) { const p = new Pane(panesEl, V.view, () => V.prog); p.onViewCb = drawAll; V.panes.push(p); }
  while (V.panes.length > n) V.panes.pop().el.remove();
  panesEl.classList.toggle('two', n === 2);
}
function drawAll() { V.panes.forEach(p => p.draw()); }
function refit() { V.panes.forEach(p => p.resize()); if (V.panes[0]) V.panes[0].fit(); drawAll(); }
function setProg(v) { V.prog = v; $('#prog').value = v; const tot = V.max; $('#progLabel').textContent = `đã đặt ${Math.floor(v)} / ${tot} chi tiết`; drawAll(); }

async function updateViewer(keepProg) {
  const tk = ++V.token, s = $('#selSet').value, doc = await loadSet(s);
  if (tk !== V.token) return;
  V.doc = doc; const cmp = $('#cmpMode').checked, fams = [$('#selFamA').value].concat(cmp ? [$('#selFamB').value] : []);
  ensurePanes(fams.length);
  let mx = 0;
  fams.forEach((k, i) => {
    const lay = doc.layouts[k], p = V.panes[i];
    if (!lay) { p.setData([], { L: doc.L, W: doc.W, title: famLabel(k), sub: 'không có layout cho instance này', UB: doc.UB }); return; }
    const polys = buildPolys(doc, lay);
    mx = Math.max(mx, polys.length);
    const run = runByName(lay.run);
    p.setData(polys, { L: doc.L, W: doc.W, title: famLabel(k), sub: lay.run, n: lay.n, UB: doc.UB, util: lay.n * doc.A_set / (doc.L * doc.W), WA: doc.L * doc.W - lay.n * doc.A_set, valid: lay.valid, rt: lay.rt });
  });
  V.max = Math.max(mx, 1); $('#prog').max = V.max;
  renderKit(doc);
  stopPlay(); V.view.user = false; refit();
  setProg(keepProg ? Math.min(V.prog, V.max) : V.max);
}
function renderKit(doc) {
  $('#kitMeta').textContent = `· ${doc.pieces.length} loại, ${doc.pieces.reduce((a, p) => a + p.q, 0)} chi tiết/bộ, A_set = ${fmtI(doc.A_set)} mm², UB = ${doc.UB}`;
  $('#kit').innerHTML = doc.pieces.map(p => {
    const n = p.v.length / 2; let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9, d = '';
    for (let i = 0; i < n; i++) { const x = p.v[2 * i], y = -p.v[2 * i + 1]; x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); d += (i ? 'L' : 'M') + x.toFixed(1) + ' ' + y.toFixed(1); }
    const pd = Math.max(x1 - x0, y1 - y0) * 0.05;
    return `<div class="p"><svg viewBox="${x0 - pd} ${y0 - pd} ${x1 - x0 + 2 * pd} ${y1 - y0 + 2 * pd}" preserveAspectRatio="xMidYMid meet"><path d="${d}Z"/></svg><b>${esc(p.id)}</b> × ${p.q}<br>${Math.round(x1 - x0)}×${Math.round(y1 - y0)} mm</div>`;
  }).join('');
}
/* playback */
let raf = 0, lastT = 0;
const pps = () => 4 * Math.pow(10, +$('#speed').value / 100 * 2.4);   // pieces / second
function tick(t) {
  const dt = Math.min((t - lastT) / 1000, 0.1); lastT = t;
  setProg(Math.min(V.max, V.prog + pps() * dt));
  if (V.prog >= V.max) { stopPlay(); return; }
  raf = requestAnimationFrame(tick);
}
function startPlay() { if (V.prog >= V.max) setProg(0); V.playing = true; $('#playBtn').textContent = '❚❚ Dừng'; lastT = performance.now(); raf = requestAnimationFrame(tick); }
function stopPlay() { V.playing = false; cancelAnimationFrame(raf); $('#playBtn').textContent = '▶ Phát'; }

function populateViewerControls() {
  $('#selSet').innerHTML = S.sets.map(s => `<option value="${s}">${s} · UB ${S.instances[s].UB}</option>`).join('');
  const fams = FAM_ORDER.filter(k => S.best[k]);
  const opts = fams.map(k => `<option value="${k}">${esc(famLabel(k))}</option>`).join('');
  $('#selFamA').innerHTML = opts; $('#selFamB').innerHTML = opts;
  const bestFam = S.runs.filter(r => r.is_best && r.family !== 'shelf' && r.n_inst >= 20).sort((a, b) => b.mean_nub - a.mean_nub)[0];
  $('#selFamA').value = bestFam ? bestFam.family : fams[fams.length - 1];
  $('#selFamB').value = fams.includes('shelf') ? 'shelf' : fams[0];
  $('#selSet').onchange = () => updateViewer(false);
  $('#selFamA').onchange = $('#selFamB').onchange = () => updateViewer(true);
  $('#cmpMode').onchange = () => { $('#lblFamB').hidden = !$('#cmpMode').checked; updateViewer(true); };
  $('#playBtn').onclick = () => V.playing ? stopPlay() : startPlay();
  $('#resetView').onclick = () => { V.view.user = false; refit(); };
  $('#prog').oninput = e => { stopPlay(); setProg(+e.target.value); };
}

/* ================= Upload ================= */
const upState = { input: null, output: null, pane: null, view: { k: 1, k0: 1, tx: 0, ty: 0, user: false } };
const polyArea = v => { let a = 0; for (let i = 0; i < v.length; i++) { const p = v[i], q = v[(i + 1) % v.length]; a += p[0] * q[1] - q[0] * p[1]; } return Math.abs(a) / 2; };
function circlePts(c, r) { const a = new Float64Array(96); for (let i = 0; i < 48; i++) { a[2 * i] = c[0] + r * Math.cos(i * Math.PI / 24); a[2 * i + 1] = c[1] + r * Math.sin(i * Math.PI / 24); } return a; }
function renderUpload() {
  const { input, output } = upState; const msg = $('#upMsg');
  if (!output) { msg.textContent = input ? 'Đã có file input; cần thêm file output (placements).' : ''; return; }
  const L = input ? +input.L : 6000, W = input ? +input.W : 1500;
  const rad = {}; if (input) input.pieces.forEach(p => { if ('radius' in p) rad[p.id] = +p.radius; });
  const polys = [];
  for (const it of output.placements || []) {
    if (it.vertices) polys.push(mkPoly(it.set_id, it.piece_id, Float64Array.from(it.vertices.flat())));
    else if (it.center && rad[it.piece_id] != null) polys.push(mkPoly(it.set_id, it.piece_id, circlePts(it.center, rad[it.piece_id])));
  }
  let n = null, UB = null, util = null, WA = null;
  if (input) {
    let A = 0; const q = {};
    input.pieces.forEach(p => { q[p.id] = +p.quantity; A += p.quantity * ('radius' in p ? Math.PI * p.radius * p.radius : polyArea(p.vertices)); });
    const kits = {};
    for (const it of output.placements || []) { const k = kits[it.set_id] = kits[it.set_id] || {}; k[it.piece_id] = (k[it.piece_id] || 0) + 1; }
    n = Object.values(kits).filter(k => Object.keys(q).every(id => k[id] === q[id]) && Object.keys(k).every(id => id in q)).length;
    UB = Math.floor(L * W / A + 1e-9); util = n * A / (L * W); WA = L * W - n * A;
    msg.textContent = `Đã đọc input (${input.pieces.length} loại, A_set = ${fmtI(A)} mm²) và output (${polys.length} chi tiết). Không có kiểm tra hợp lệ cho file tải lên.`;
  } else msg.textContent = 'Chỉ có file output: hiển thị hình học, thêm file input để tính n, utilization, WA.';
  if (!upState.pane) { upState.pane = new Pane($('#upPane'), upState.view, () => 1e9); upState.pane.onViewCb = () => upState.pane.draw(); }
  const p = upState.pane; p.resize(); p.setData(polys, { L, W, title: 'File tải lên', sub: 'chưa kiểm tra hợp lệ', n, UB, util, WA, valid: null, rt: null }); p.fit(); p.draw();
}
async function readFiles(files) {
  for (const f of files) {
    try {
      const j = JSON.parse(await f.text());
      if (j && j.placements) upState.output = j; else if (j && j.pieces) upState.input = j;
      else $('#upMsg').textContent = `${f.name}: không nhận ra định dạng (cần "pieces" hoặc "placements").`;
    } catch (e) { $('#upMsg').textContent = `${f.name}: lỗi đọc JSON (${e.message}).`; return; }
  }
  renderUpload();
}
function initUpload() {
  const d = $('#drop');
  ['dragenter', 'dragover'].forEach(ev => d.addEventListener(ev, e => { e.preventDefault(); d.classList.add('over'); }));
  ['dragleave', 'drop'].forEach(ev => d.addEventListener(ev, e => { e.preventDefault(); d.classList.remove('over'); }));
  d.addEventListener('drop', e => readFiles([...e.dataTransfer.files]));
  $('#fileIn').addEventListener('change', e => readFiles([...e.target.files]));
  d.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); $('#fileIn').click(); } });
}

/* ================= boot ================= */
function renderAll() { renderKPI(); renderLegend(); renderBars(); renderTable(); renderPerInst(); renderScatter(); }
async function boot() {
  try {
    const r = await fetch('data/summary.json'); if (!r.ok) throw new Error(r.status); S = await r.json();
  } catch (e) {
    $('#kpiNote').innerHTML = `<b style="color:var(--bad)">Không tải được data/summary.json (${esc(e.message)}).</b> Chạy build_data.py rồi phục vụ thư mục web/ bằng <code>python3 -m http.server -d web 8000</code> (không mở bằng file://).`;
    initUpload(); return;
  }
  $('#genInfo').textContent = `Dữ liệu tạo lúc ${S.generated} từ ${S.runs.length} run trong results/bench.`;
  renderAll(); $('#onlyBest').onchange = renderBars; populateViewerControls(); initUpload();
  await updateViewer(false);
}
$('#themeBtn').onclick = () => {
  const cur = isDark() ? 'dark' : 'light', nx = cur === 'dark' ? 'light' : 'dark';
  document.documentElement.dataset.theme = nx; try { localStorage.setItem('theme', nx); } catch (e) { }
  drawAll(); upState.pane && upState.pane.draw();
};
try { const t = localStorage.getItem('theme'); if (t) document.documentElement.dataset.theme = t; } catch (e) { }
let rz = 0;
addEventListener('resize', () => { clearTimeout(rz); rz = setTimeout(() => { if (!V.view.user) refit(); else { V.panes.forEach(p => p.resize()); drawAll(); } if (upState.pane) { upState.pane.resize(); upState.view.user || upState.pane.fit(); upState.pane.draw(); } }, 120); });
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => { drawAll(); upState.pane && upState.pane.draw(); });
boot();
