// Build the three design-direction mockups: inject real layout SVG + real numbers into {A,B,C}/src.html -> index.html
// usage: node mockups/build.mjs
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const DATA = path.join(HERE, "..", "public", "data");
const J = (p) => JSON.parse(fs.readFileSync(path.join(DATA, p), "utf8"));

const SET = "set_000278";
const doc = J(`layouts/${SET}.json`);
const product = J("product.json");
const summary = J("summary.json");
const W = doc.W, L = doc.L;

// ---------- geometry (same decoding as src/lib/data.ts: x,y = vertex-mean centroid, th = rotation, y up) ----------
function rdp(pts, tol) {
  if (pts.length <= 4) return pts;
  const n = pts.length / 2, keep = new Uint8Array(n); keep[0] = keep[n - 1] = 1;
  const st = [[0, n - 1]];
  while (st.length) {
    const [a, b] = st.pop(); const ax = pts[2 * a], ay = pts[2 * a + 1], bx = pts[2 * b], by = pts[2 * b + 1];
    const dx = bx - ax, dy = by - ay, len = Math.hypot(dx, dy) || 1e-9; let dm = 0, im = -1;
    for (let i = a + 1; i < b; i++) { const d = Math.abs(dy * pts[2 * i] - dx * pts[2 * i + 1] + bx * ay - by * ax) / len; if (d > dm) { dm = d; im = i; } }
    if (dm > tol && im > 0) { keep[im] = 1; st.push([a, im], [im, b]); }
  }
  const out = []; for (let i = 0; i < n; i++) if (keep[i]) out.push(pts[2 * i], pts[2 * i + 1]); return out;
}
const defs = doc.pieces.map((p) => {
  const v = p.v; const k = v.length / 2; let mx = 0, my = 0;
  for (let i = 0; i < v.length; i += 2) { mx += v[i]; my += v[i + 1]; }
  mx /= k; my /= k;
  const pts = []; for (let i = 0; i < v.length; i += 2) pts.push(v[i] - mx, v[i + 1] - my);
  let ymin = Infinity, ymax = -Infinity, xmin = Infinity, xmax = -Infinity;
  for (let i = 0; i < pts.length; i += 2) { xmin = Math.min(xmin, pts[i]); xmax = Math.max(xmax, pts[i]); ymin = Math.min(ymin, pts[i + 1]); ymax = Math.max(ymax, pts[i + 1]); }
  // closed-ring simplification: split at the vertex farthest from vertex 0
  let far = 0, fd = -1; for (let i = 0; i < pts.length; i += 2) { const d = Math.hypot(pts[i] - pts[0], pts[i + 1] - pts[1]); if (d > fd) { fd = d; far = i; } }
  const a = rdp(pts.slice(0, far + 2), 0.35), b = rdp([...pts.slice(far), pts[0], pts[1]], 0.35);
  return { id: p.id, q: p.q, area: p.area, raw: pts, pts: [...a, ...b.slice(2, -2)], ext: { xmin, xmax, ymin, ymax } };
});

const f1 = (x) => (Math.round(x * 10) / 10).toString();
function runGeom(key) {
  const run = doc.runs[key];
  const items = run.pl.map(([kit, type, th, x, y]) => ({ kit, type, th, x, y }));
  let xmax = 0, area = 0;
  const shapes = items.map((it) => {
    const d = defs[it.type], c = Math.cos(it.th), s = Math.sin(it.th);
    const P = [];
    for (let i = 0; i < d.raw.length; i += 2) xmax = Math.max(xmax, it.x + c * d.raw[i] - s * d.raw[i + 1]); // exact extent from unsimplified geometry
    for (let i = 0; i < d.pts.length; i += 2) {
      const X = it.x + c * d.pts[i] - s * d.pts[i + 1], Y = it.y + s * d.pts[i] + c * d.pts[i + 1];
      P.push(X, W - Y);
    }
    area += d.area;
    let dstr = `M${f1(P[0])} ${f1(P[1])}`; for (let i = 2; i < P.length; i += 2) dstr += `L${f1(P[i])} ${f1(P[i + 1])}`; dstr += "Z";
    // grain line: along the piece's own local y-axis (pattern reference axis), 60% of its extent, only for pieces > 120 mm
    const span = d.ext.ymax - d.ext.ymin; let grain = null;
    if (span > 140 && (d.ext.xmax - d.ext.xmin) > 18) {
      const h = span * 0.3, gx = it.x, gy = it.y;
      const ax = gx - s * -h, ay = gy + c * -h, bx = gx - s * h, by = gy + c * h; // local (0,±h)
      grain = [ax, W - ay, bx, W - by];
    }
    return { kit: it.kit, type: it.type, d: dstr, grain, cx: it.x, cy: W - it.y };
  });
  return { key, n: run.n, wall: run.wall, valid: run.valid, xmax, area, density: area / (W * xmax), tail: L - xmax, shapes };
}

function layoutSVG(key, { grain = false, cls = "mk", labels = false, sheetPad = 0, idx = "" } = {}) {
  const g = runGeom(key);
  let s = `<svg class="${cls}" viewBox="${-sheetPad} ${-sheetPad} ${L + 2 * sheetPad} ${W + 2 * sheetPad}" preserveAspectRatio="xMidYMid meet" xmlns="http://www.w3.org/2000/svg" aria-label="${SET} ${key}: ${g.n} kit">`;
  s += `<rect class="sheet" x="0" y="0" width="${L}" height="${W}"/>`;
  s += `<rect class="used" x="0" y="0" width="${f1(g.xmax)}" height="${W}"/>`;
  s += `<g class="pcs">`;
  for (const p of g.shapes) s += `<path class="p k${p.kit % 9} t${p.type}" data-kit="${p.kit}" data-type="${p.type}" d="${p.d}"/>`;
  s += `</g>`;
  if (grain) {
    s += `<g class="grain">`;
    for (const p of g.shapes) if (p.grain) { const [ax, ay, bx, by] = p.grain.map(f1); s += `<line x1="${ax}" y1="${ay}" x2="${bx}" y2="${by}"/>`; }
    s += `</g>`;
  }
  if (labels) {
    s += `<g class="lbl">`;
    for (const p of g.shapes) if (defs[p.type].area > 20000) s += `<text x="${f1(p.cx)}" y="${f1(p.cy)}">${p.kit}</text>`;
    s += `</g>`;
  }
  s += `<line class="xmax" x1="${f1(g.xmax)}" y1="0" x2="${f1(g.xmax)}" y2="${W}"/>`;
  s += `</svg>`;
  return { svg: s, g };
}

// ---------- numbers ----------
const fresh = product.fresh150_kas, ev = product.eval200, fc = product.forecast.fresh150.result, bz = product.business;
const hero = runGeom("kas_new_s0");
const runs = ["shelf", "base_C", "base_A", "sparrow_a120", "kas_new_s0"].map((k) => { const g = runGeom(k); return { key: k, n: g.n, wall: g.wall, density: g.density, xmax: g.xmax }; });
const hist = (() => { const lo = 0.70, hi = 0.95, nb = 25, b = new Array(nb).fill(0); for (const v of fresh.nubs) b[Math.min(nb - 1, Math.max(0, Math.floor((v - lo) / (hi - lo) * nb)))]++; return { lo, hi, b }; })();
const D = {
  set: SET, UB: doc.UB, L, W, A_set: doc.A_set, n_types: doc.pieces.length, per_kit: doc.pieces.reduce((a, p) => a + p.q, 0),
  hero: { n: hero.n, wall: hero.wall, nub: hero.n / doc.UB, density: hero.density, tail: hero.tail, xmax: hero.xmax, pieces: hero.shapes.length },
  runs,
  fresh: { nub: fresh.nub, ci: fresh.nub_ci95, n: fresh.n_instances, invalid: fresh.invalid, wall_max: fresh.wall_max, sum_n: fresh.sum_n, hist },
  eval200: { nub: ev.nub, ci: ev.nub_ci95, invalid: ev.invalid, n: ev.n_instances, wall_max: ev.wall_max },
  runs_checked: ev.n_instances + fresh.n_instances, invalid_total: ev.invalid + fresh.invalid,
  fabric_vs_sparrow: 0.077, fabric_grain: 0.029,
  fair: summary.fair_compare.by_T.map((r) => ({ T: r.T, kas: r.kas_nub, sp: r.sparrow_nub, w: r.wins, t: r.ties, l: r.losses })),
  forecast: { two: fc.two_stage.exact, feat: fc.feat_only.exact, cons: fc.const.exact, mape: fc.two_stage.MAPE.v, within1: fc.two_stage.within1.v, t_stop: product.forecast.t_stop },
  roi: { ...bz.defaults },
};
D.roi.saving = D.roi.V * D.roi.s * D.roi.P * D.roi.realisation;
D.roi.payback = D.roi.upfront / ((D.roi.saving - D.roi.cash_cost_month) / 30);

console.log(JSON.stringify({ hero: D.hero, runs: D.runs, payback: D.roi.payback, fresh: D.fresh.nub, fc: D.forecast }, null, 1));

// ---------- templating ----------
for (const dir of ["A", "B", "C"]) {
  const src = path.join(HERE, dir, "src.html"); if (!fs.existsSync(src)) continue;
  let html = fs.readFileSync(src, "utf8");
  html = html.replace(/\{\{LAYOUT ([\w]+)((?: [\w=-]+)*)\}\}/g, (_, key, opts) => {
    const o = {}; for (const t of opts.trim().split(/\s+/).filter(Boolean)) { const [a, b] = t.split("="); o[a] = b === undefined ? true : isNaN(+b) ? b : +b; }
    return layoutSVG(key, o).svg;
  });
  html = html.replace("{{DATA}}", JSON.stringify(D));
  fs.writeFileSync(path.join(HERE, dir, "index.html"), html);
  console.log(dir, (html.length / 1024).toFixed(0) + " KB");
}
