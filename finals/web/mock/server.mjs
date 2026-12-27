// Mock of the finals API contract (see ../../API.md). For UI development only: naive but VALID
// bounding-box shelf placement, rotation 0 (or 180 about the bbox centre when requested), one marker per size, etc.
// Never used in production. Run: node mock/server.mjs  (port 8700, override with PORT).
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const DATA = path.resolve(here, "../../data");
const PORT = Number(process.env.PORT || 8700);
const SPEED = Number(process.env.MOCK_SECONDS || 7); // simulated plan duration (s), capped by time_budget_s
const EPS = 0.01;
const SIZES = ["S", "M", "L", "XL"];

// ---------- geometry ----------
const bbox = (v) => {
  let x0 = 1e18,
    y0 = 1e18,
    x1 = -1e18,
    y1 = -1e18;
  for (const [x, y] of v) {
    x0 = Math.min(x0, x);
    x1 = Math.max(x1, x);
    y0 = Math.min(y0, y);
    y1 = Math.max(y1, y);
  }
  return { x0, y0, x1, y1 };
};
const area = (v) => {
  let s = 0;
  for (let i = 0; i < v.length; i++) {
    const a = v[i],
      b = v[(i + 1) % v.length];
    s += a[0] * b[1] - b[0] * a[1];
  }
  return Math.abs(s) / 2;
};
function dseg(px, py, a, b) {
  const dx = b[0] - a[0],
    dy = b[1] - a[1],
    l2 = dx * dx + dy * dy;
  let t = l2 ? ((px - a[0]) * dx + (py - a[1]) * dy) / l2 : 0;
  t = Math.max(0, Math.min(1, t));
  return Math.hypot(px - a[0] - t * dx, py - a[1] - t * dy);
}
function pip(px, py, p) {
  const n = p.length;
  for (let i = 0; i < n; i++) if (dseg(px, py, p[i], p[(i + 1) % n]) <= EPS) return 0;
  let ins = false;
  for (let i = 0, j = n - 1; i < n; j = i++) {
    const a = p[i],
      b = p[j];
    if (a[1] > py !== b[1] > py && px < ((b[0] - a[0]) * (py - a[1])) / (b[1] - a[1]) + a[0]) ins = !ins;
  }
  return ins ? 1 : -1;
}
const sg = (a, b, c, l) => {
  const v = ((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) / (l || 1);
  return v > EPS ? 1 : v < -EPS ? -1 : 0;
};
const cross = (a, b, c, d) => {
  const l1 = Math.hypot(b[0] - a[0], b[1] - a[1]),
    l2 = Math.hypot(d[0] - c[0], d[1] - c[1]);
  return sg(a, b, c, l1) * sg(a, b, d, l1) < 0 && sg(c, d, a, l2) * sg(c, d, b, l2) < 0;
};
function centroidIn(p) {
  let a = 0,
    cx = 0,
    cy = 0;
  for (let i = 0; i < p.length; i++) {
    const u = p[i],
      v = p[(i + 1) % p.length],
      c = u[0] * v[1] - v[0] * u[1];
    a += c;
    cx += (u[0] + v[0]) * c;
    cy += (u[1] + v[1]) * c;
  }
  if (Math.abs(a) < 1e-9) return null;
  const c = [cx / (3 * a), cy / (3 * a)];
  return pip(c[0], c[1], p) === 1 ? c : null;
}
function overlap(a, ba, b, bb) {
  if (ba.x1 <= bb.x0 + EPS || bb.x1 <= ba.x0 + EPS || ba.y1 <= bb.y0 + EPS || bb.y1 <= ba.y0 + EPS) return false;
  for (let i = 0; i < a.length; i++)
    for (let j = 0; j < b.length; j++) if (cross(a[i], a[(i + 1) % a.length], b[j], b[(j + 1) % b.length])) return true;
  for (const p of a) if (pip(p[0], p[1], b) === 1) return true;
  for (const p of b) if (pip(p[0], p[1], a) === 1) return true;
  for (let i = 0; i < a.length; i++) {
    const p = a[i],
      q = a[(i + 1) % a.length];
    if (pip((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, b) === 1) return true;
  }
  for (let i = 0; i < b.length; i++) {
    const p = b[i],
      q = b[(i + 1) % b.length];
    if (pip((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, a) === 1) return true;
  }
  const ca = centroidIn(a);
  if (ca && pip(ca[0], ca[1], b) === 1) return true;
  const cb = centroidIn(b);
  if (cb && pip(cb[0], cb[1], a) === 1) return true;
  return false;
}
const gcd = (a, b) => (b ? gcd(b, a % b) : a);
const sum = (a) => a.reduce((s, v) => s + v, 0);

// ---------- data ----------
const files = fs
  .readdirSync(DATA)
  .filter((f) => f.endsWith(".json"))
  .sort();
const load = (name) => JSON.parse(fs.readFileSync(path.join(DATA, name + ".json"), "utf8"));
let _infos;
const sampleInfos = () =>
  (_infos ??= files.map((f) => {
    const n = f.replace(/\.json$/, "");
    const d = load(n);
    const sz = d.pieces[0]?.size;
    const ar = (v) =>
      Math.abs(
        v.reduce((t, p, i) => {
          const q = v[(i + 1) % v.length];
          return t + p[0] * q[1] - q[0] * p[1];
        }, 0),
      ) / 2;
    const thumbs = d.pieces
      .filter((p) => p.size === sz)
      .sort((x, y) => ar(y.vertices) - ar(x.vertices))
      .slice(0, 3)
      .map((p) => ({ id: p.id, vertices: p.vertices }));
    return { name: n, W: d.W, order: d.order, thumbs };
  }));

// ---------- layout ----------
function pieceMap(input) {
  const m = new Map();
  for (const p of input.pieces) m.set(p.size + "|" + p.id, p);
  return m;
}
function setPieces(input, size) {
  const out = [];
  for (const p of input.pieces) if (p.size === size) for (let i = 0; i < p.quantity; i++) out.push(p);
  return out;
}
function rotFor(mode, rotMap, size, id, setIdx, locked) {
  if (locked !== undefined) return locked;
  if (mode === "one_way") return 0;
  if (mode === "per_set") return setIdx % 2 === 1 ? 180 : 0;
  const r = rotMap.get(size + "|" + id);
  return r === undefined ? 0 : r;
}
/** items: {size,piece_id,set_id,verts(normalised, bbox at 0,0),w,h,rotation}. Shelf (column) placement from x0. */
function shelf(items, W, x0 = 0) {
  const sorted = [...items].sort((a, b) => b.w - a.w || b.h - a.h);
  let x = x0,
    y = 0,
    colW = 0;
  for (const it of sorted) {
    if (it.h > W + 1e-6)
      throw Object.assign(
        new Error(`Chi tiết ${it.piece_id} (${it.size}) cao ${it.h.toFixed(0)} mm, lớn hơn khổ vải ${W} mm.`),
        { infeasible: true },
      );
    if (y + it.h > W + 1e-6) {
      x += colW;
      y = 0;
      colW = 0;
    }
    it.tx = x;
    it.ty = y;
    y += it.h;
    colW = Math.max(colW, it.w);
  }
}
function normalise(vertices, rotation) {
  const b = bbox(vertices);
  const w = b.x1 - b.x0,
    h = b.y1 - b.y0;
  let v = vertices.map(([x, y]) => [x - b.x0, y - b.y0]);
  if (rotation === 180) v = v.map(([x, y]) => [w - x, h - y]);
  return { v, w, h };
}
function buildMarker(input, markerId, counts, mode, rotMap) {
  const pm = pieceMap(input);
  void pm;
  const items = [];
  let setId = 0;
  let setIdx = 0;
  for (const s of SIZES)
    for (let k = 0; k < (counts[s] || 0); k++) {
      setId++;
      const sp = setPieces(input, s);
      for (const p of sp) {
        const rotation = rotFor(mode, rotMap, s, p.id, setIdx);
        const n = normalise(p.vertices, rotation);
        items.push({ size: s, piece_id: p.id, set_id: setId, verts: n.v, w: n.w, h: n.h, rotation });
      }
      setIdx++;
    }
  shelf(items, input.W);
  const placements = items
    .map((it) => ({
      marker_id: markerId,
      set_id: it.set_id,
      size: it.size,
      piece_id: it.piece_id,
      vertices: it.verts.map(([x, y]) => [round(x + it.tx), round(y + it.ty)]),
      rotation: it.rotation,
    }))
    .sort((a, b) => a.set_id - b.set_id);
  return placements;
}
const round = (v) => Math.round(v * 1000) / 1000;
function markerOf(input, markerId, counts, spreads, placements) {
  let len = 0,
    a = 0;
  for (const p of placements) {
    for (const v of p.vertices) len = Math.max(len, v[0]);
    a += area(p.vertices);
  }
  return {
    marker_id: markerId,
    counts: Object.fromEntries(SIZES.map((s) => [s, counts[s] || 0])),
    spreads,
    layers: sum(spreads),
    length_mm: round(len),
    efficiency: len ? (a / (len * input.W)) * 100 : 0,
    placements,
  };
}
const chunk = (n, max) => {
  if (!max || max >= n) return [n];
  const out = [];
  let r = n;
  while (r > 0) {
    out.push(Math.min(max, r));
    r -= max;
  }
  return out;
};

function metricsOf(input, markers, timeMin) {
  let fab = 0,
    areaAll = 0;
  const by = {};
  for (const s of SIZES) by[s] = 0;
  for (const m of markers) {
    const l = sum(m.spreads),
      f = m.length_mm * l;
    fab += f;
    const ab = {};
    let at = 0;
    for (const p of m.placements) {
      const a = area(p.vertices);
      ab[p.size] = (ab[p.size] || 0) + a;
      at += a;
    }
    areaAll += at * l;
    for (const s of Object.keys(ab)) by[s] += (f * ab[s]) / at;
  }
  const tot = sum(Object.values(input.order));
  const cons = {};
  for (const s of SIZES) if (input.order[s] > 0) cons[s] = by[s] / 1000 / input.order[s];
  return {
    n_markers: markers.length,
    n_spreads: sum(markers.map((m) => m.spreads.length)),
    total_fabric_m: fab / 1000,
    efficiency: fab ? (areaAll / (fab * input.W)) * 100 : 0,
    consumption_avg_m: fab / 1000 / tot,
    consumption_by_size: cons,
    waste_m: (fab * input.W - areaAll) / input.W / 1000,
    time_min: timeMin,
  };
}

// ---------- validation ----------
function validate({ input, result, mode, limits, piece_rot }) {
  const errors = [];
  let maxOv = 0,
    maxOut = 0;
  const err = (code, message, extra = {}) => errors.push({ code, message, ...extra });
  const W = input.W;
  const pm = pieceMap(input);
  const rotMap = new Map((piece_rot || []).map((r) => [r.size + "|" + r.id, r.angle]));
  const byMarker = new Map();
  for (const p of result.placements || []) {
    if (!byMarker.has(p.marker_id)) byMarker.set(p.marker_id, []);
    byMarker.get(p.marker_id).push(p);
  }
  const mids = new Set((result.markers || []).map((m) => m.marker_id));
  for (const id of byMarker.keys())
    if (!mids.has(id))
      err("marker_missing", `Có chi tiết thuộc sơ đồ ${id} nhưng sơ đồ này không có trong danh sách markers.`, {
        marker_id: id,
      });
  const produced = {};
  for (const s of SIZES) produced[s] = 0;
  for (const m of result.markers || []) {
    const pl = byMarker.get(m.marker_id) || [];
    const layers = sum(m.spreads || []);
    if (!Array.isArray(m.spreads) || m.spreads.some((x) => !Number.isInteger(x) || x < 1))
      err("spreads", `Sơ đồ ${m.marker_id}: số lớp của bàn trải phải là số nguyên dương.`, { marker_id: m.marker_id });
    if (limits?.max_layers && (m.spreads || []).some((x) => x > limits.max_layers))
      err("limit_layers", `Sơ đồ ${m.marker_id}: có bàn trải vượt quá ${limits.max_layers} lớp.`, {
        marker_id: m.marker_id,
      });
    const sets = new Map();
    const boxes = [];
    pl.forEach((p, i) => {
      const ref = pm.get(p.size + "|" + p.piece_id);
      if (!ref) {
        err(
          "unknown_piece",
          `Sơ đồ ${m.marker_id}: chi tiết ${p.piece_id} cỡ ${p.size} không có trong dữ liệu đầu vào.`,
          { marker_id: m.marker_id, set_id: p.set_id, piece_index: i },
        );
        boxes.push(bbox(p.vertices));
        return;
      }
      const v = p.vertices;
      boxes.push(bbox(v));
      if (v.length !== ref.vertices.length) {
        err(
          "shape",
          `Sơ đồ ${m.marker_id}, bộ ${p.set_id}: chi tiết ${p.piece_id} có ${v.length} đỉnh, đúng ra phải có ${ref.vertices.length}.`,
          { marker_id: m.marker_id, set_id: p.set_id, piece_index: i },
        );
        return;
      }
      const fit = (sgn) => {
        const tx = v[0][0] - sgn * ref.vertices[0][0],
          ty = v[0][1] - sgn * ref.vertices[0][1];
        return v.every(
          (q, k) =>
            Math.abs(q[0] - (tx + sgn * ref.vertices[k][0])) <= EPS &&
            Math.abs(q[1] - (ty + sgn * ref.vertices[k][1])) <= EPS,
        );
      };
      const a0 = fit(1),
        a180 = fit(-1);
      if (!a0 && !a180)
        err(
          "shape",
          `Sơ đồ ${m.marker_id}, bộ ${p.set_id}: chi tiết ${p.piece_id} không đúng hình dạng/kích thước hoặc không ở góc 0°/180° (lật hoặc biến dạng).`,
          { marker_id: m.marker_id, set_id: p.set_id, piece_index: i },
        );
      p._ang = a0 ? 0 : a180 ? 180 : null;
      if (mode === "one_way" && p._ang === 180)
        err(
          "orientation",
          `Sơ đồ ${m.marker_id}, bộ ${p.set_id}: chi tiết ${p.piece_id} bị xoay 180° trong chế độ tất cả 1 chiều.`,
          { marker_id: m.marker_id, set_id: p.set_id, piece_index: i },
        );
      if (mode === "free") {
        const f = rotMap.get(p.size + "|" + p.piece_id);
        if (f !== undefined && p._ang !== null && p._ang !== f)
          err(
            "orientation",
            `Sơ đồ ${m.marker_id}, bộ ${p.set_id}: chi tiết ${p.piece_id} phải ở góc ${f}° theo thiết lập.`,
            { marker_id: m.marker_id, set_id: p.set_id, piece_index: i },
          );
      }
      const b = boxes[i];
      const out = Math.max(0, -b.y0, b.y1 - W, -b.x0);
      if (out > EPS) {
        maxOut = Math.max(maxOut, out);
        err(
          "outside",
          `Sơ đồ ${m.marker_id}, bộ ${p.set_id}: chi tiết ${p.piece_id} nằm ngoài tấm vải ${out.toFixed(2)} mm.`,
          { marker_id: m.marker_id, set_id: p.set_id, piece_index: i },
        );
      }
      const k = p.set_id;
      if (!sets.has(k)) sets.set(k, { size: p.size, have: new Map(), angs: new Set() });
      const st = sets.get(k);
      if (st.size !== p.size)
        err("set_mixed", `Sơ đồ ${m.marker_id}: bộ ${k} chứa nhiều cỡ khác nhau.`, {
          marker_id: m.marker_id,
          set_id: k,
        });
      st.have.set(p.piece_id, (st.have.get(p.piece_id) || 0) + 1);
      if (p._ang !== null) st.angs.add(p._ang);
    });
    // overlaps (sweep)
    const ord = pl.map((_, i) => i).sort((a, b) => boxes[a].x0 - boxes[b].x0);
    let reported = 0;
    for (let a = 0; a < ord.length; a++)
      for (let b = a + 1; b < ord.length; b++) {
        const i = ord[a],
          j = ord[b];
        if (boxes[j].x0 >= boxes[i].x1 - EPS) break;
        if (overlap(pl[i].vertices, boxes[i], pl[j].vertices, boxes[j])) {
          const d = Math.min(boxes[i].x1, boxes[j].x1) - Math.max(boxes[i].x0, boxes[j].x0),
            e = Math.min(boxes[i].y1, boxes[j].y1) - Math.max(boxes[i].y0, boxes[j].y0);
          maxOv = Math.max(maxOv, Math.min(d, e));
          if (reported++ < 5)
            err(
              "overlap",
              `Sơ đồ ${m.marker_id}: chi tiết ${pl[i].piece_id} (bộ ${pl[i].set_id}) chồng lên ${pl[j].piece_id} (bộ ${pl[j].set_id}).`,
              { marker_id: m.marker_id, set_id: pl[i].set_id, piece_index: i },
            );
        }
      }
    if (reported > 5)
      err("overlap", `Sơ đồ ${m.marker_id}: còn ${reported - 5} cặp chi tiết chồng nhau khác.`, {
        marker_id: m.marker_id,
      });
    let len = 0;
    for (const p of pl) for (const v of p.vertices) len = Math.max(len, v[0]);
    if (limits?.max_length && len > limits.max_length + EPS)
      err(
        "limit_length",
        `Sơ đồ ${m.marker_id}: dài ${len.toFixed(1)} mm, vượt chiều dài bàn cắt ${limits.max_length} mm.`,
        { marker_id: m.marker_id },
      );
    if (limits?.max_sets && sets.size > limits.max_sets)
      err("limit_sets", `Sơ đồ ${m.marker_id}: có ${sets.size} bộ, vượt giới hạn ${limits.max_sets} bộ.`, {
        marker_id: m.marker_id,
      });
    for (const [k, st] of sets) {
      const need = new Map();
      for (const p of input.pieces) if (p.size === st.size) need.set(p.id, (need.get(p.id) || 0) + p.quantity);
      const miss = [];
      for (const [id, q] of need)
        if ((st.have.get(id) || 0) < q) miss.push(`${id} (còn thiếu ${q - (st.have.get(id) || 0)})`);
      const extra = [];
      for (const [id, h] of st.have) if (h > (need.get(id) || 0)) extra.push(id);
      if (miss.length)
        err("incomplete_set", `Sơ đồ ${m.marker_id}, bộ ${k} (cỡ ${st.size}) còn thiếu chi tiết: ${miss.join(", ")}.`, {
          marker_id: m.marker_id,
          set_id: k,
        });
      else if (extra.length)
        err("extra_piece", `Sơ đồ ${m.marker_id}, bộ ${k}: thừa chi tiết ${extra.join(", ")}.`, {
          marker_id: m.marker_id,
          set_id: k,
        });
      else produced[st.size] = (produced[st.size] || 0) + layers;
      if (mode === "per_set" && st.angs.size > 1)
        err(
          "orientation",
          `Sơ đồ ${m.marker_id}, bộ ${k}: các chi tiết trong bộ không cùng một chiều (chế độ mỗi bộ 1 chiều).`,
          { marker_id: m.marker_id, set_id: k },
        );
    }
  }
  for (const s of Object.keys(input.order))
    if ((produced[s] || 0) !== input.order[s])
      err(
        "order",
        `Cỡ ${s}: cắt được ${produced[s] || 0} sản phẩm, đơn hàng ${input.order[s]} (${(produced[s] || 0) > input.order[s] ? "thừa" : "thiếu"} ${Math.abs((produced[s] || 0) - input.order[s])}).`,
      );
  return { ok: errors.length === 0, errors, max_overlap_mm: round(maxOv), max_outside_mm: round(maxOut) };
}
const stripResult = (markers) => ({
  markers: markers.map((m) => ({ marker_id: m.marker_id, spreads: m.spreads })),
  placements: markers.flatMap((m) =>
    m.placements.map(({ marker_id, set_id, size, piece_id, vertices }) => ({
      marker_id,
      set_id,
      size,
      piece_id,
      vertices,
    })),
  ),
});

// ---------- jobs ----------
const jobs = new Map();
let jobSeq = 0;
function resolveLimits(limits, markers) {
  const maxLen = Math.max(...markers.map((m) => m.length_mm));
  const L = limits || {};
  return {
    suggested: {
      max_layers: L.max_layers ?? 100,
      max_sets: L.max_sets ?? 8,
      max_length: L.max_length ?? Math.ceil(maxLen / 100) * 100,
    },
    suggested_source: {
      max_layers: L.max_layers != null ? "user" : "auto",
      max_sets: L.max_sets != null ? "user" : "auto",
      max_length: L.max_length != null ? "user" : "auto",
    },
  };
}
function mkPlan(req, id, name, description, markers, timeMin) {
  const lim = resolveLimits(req.limits, markers);
  const input = req.input;
  for (const m of markers)
    if (req.limits.max_length && m.length_mm > req.limits.max_length)
      throw Object.assign(
        new Error(
          `Không thể đáp ứng chiều dài bàn cắt ${req.limits.max_length} mm: sơ đồ ${m.marker_id} cần ${m.length_mm.toFixed(0)} mm.`,
        ),
        { infeasible: true },
      );
  const rotList = req.mode === "free" ? req.piece_rot : undefined;
  const validation = validate({
    input,
    result: stripResult(markers),
    mode: req.mode,
    limits: req.limits,
    piece_rot: rotList,
  });
  return {
    id,
    name,
    description,
    recommended: false,
    markers,
    metrics: metricsOf(input, markers, timeMin),
    ...lim,
    validation,
  };
}
function planFamily(req, k) {
  const { input } = req;
  const rotMap = new Map((req.piece_rot || []).map((r) => [r.size + "|" + r.id, r.angle]));
  const maxSets = req.limits.max_sets ?? 8;
  const maxLayers = req.limits.max_layers ?? 100;
  const markers = [];
  let mid = 0;
  const sizes = SIZES.filter((s) => input.order[s] > 0);
  const add = (counts, layersTotal) => {
    mid++;
    const pl = buildMarker(input, mid, counts, req.mode, rotMap);
    markers.push(markerOf(input, mid, counts, chunk(layersTotal, maxLayers), pl));
  };
  if (k === "mix") {
    const lay = Math.min(...sizes.map((s) => input.order[s]));
    const cnt = {};
    for (const s of sizes) cnt[s] = 1;
    if (sizes.length > maxSets) return null;
    add(cnt, lay);
    for (const s of sizes) if (input.order[s] > lay) add({ [s]: 1 }, input.order[s] - lay);
    return markers;
  }
  for (const s of sizes) {
    const q = input.order[s],
      ks = Math.min(k, q, maxSets),
      base = Math.floor(q / ks),
      r = q - ks * base;
    add({ [s]: ks }, base);
    if (r > 0) add({ [s]: 1 }, r);
  }
  return markers;
}
function computePlans(req) {
  const { input } = req;
  const t0 = Date.now();
  const out = [];
  const sizes = SIZES.filter((s) => input.order[s] > 0);
  const g = sizes.map((s) => input.order[s]).reduce(gcd, 0);
  void g;
  const defs = [
    ["k1", 1, "Mỗi sơ đồ một cỡ, 1 bộ", "Mỗi cỡ một sơ đồ riêng, mỗi sơ đồ 1 bộ, số lớp bằng số đặt hàng."],
    ["k2", 2, "Mỗi sơ đồ một cỡ, 2 bộ", "Mỗi cỡ một sơ đồ riêng, 2 bộ trên sơ đồ, giảm số lớp một nửa."],
    ["k3", 3, "Mỗi sơ đồ một cỡ, 3 bộ", "Mỗi cỡ một sơ đồ riêng, 3 bộ trên sơ đồ."],
    ["mix", "mix", "Phối đủ 4 cỡ", "Một sơ đồ chung 1 bộ mỗi cỡ, phần dư của từng cỡ cắt riêng."],
  ];
  const big = Math.min(req.limits.max_sets ?? 8, 20);
  if (big > 3)
    defs.push(["k" + big, big, `Mỗi sơ đồ một cỡ, ${big} bộ`, `Mỗi cỡ một sơ đồ riêng, ${big} bộ trên sơ đồ.`]);
  for (const [id, k, name, desc] of defs) {
    const ms = planFamily(req, k);
    if (!ms) continue;
    out.push(mkPlan(req, id, name, desc, ms, (Date.now() - t0) / 60000));
  }
  out.sort((a, b) => b.metrics.efficiency - a.metrics.efficiency);
  out.forEach((p, i) => (p.recommended = i === 0));
  return out;
}
function computeMarker(req) {
  const { input } = req;
  const sizes = SIZES.filter((s) => input.order[s] > 0);
  let counts = req.counts;
  const maxSets = req.limits.max_sets ?? 6;
  if (!counts) {
    const tot = sum(sizes.map((s) => input.order[s]));
    counts = {};
    for (const s of sizes) counts[s] = Math.max(1, Math.round((input.order[s] / tot) * maxSets));
    while (sum(Object.values(counts)) > maxSets) {
      const s = Object.keys(counts).sort((a, b) => counts[b] - counts[a])[0];
      counts[s]--;
    }
  }
  const rotMap = new Map((req.piece_rot || []).map((r) => [r.size + "|" + r.id, r.angle]));
  if (sum(Object.values(counts)) < 1)
    throw Object.assign(new Error("Cần ít nhất 1 bộ trên sơ đồ."), { infeasible: true });
  const pl = buildMarker(input, 1, counts, req.mode, rotMap);
  const m = markerOf(input, 1, counts, [1], pl);
  const plan = mkPlan(
    { ...req, input: { ...input, order: Object.fromEntries(SIZES.map((s) => [s, counts[s] || 0])) } },
    "marker",
    "Sơ đồ theo tỷ lệ cỡ",
    "Sơ đồ 1 lớp theo số bộ đã chọn.",
    [m],
    0,
  );
  plan.recommended = true;
  return [plan];
}
function computeRenest(req) {
  const { input } = req;
  const locked = new Set(req.locked || []);
  const pl = req.placements;
  const items = [];
  let x0 = 0;
  const keep = [];
  pl.forEach((p, i) => {
    if (locked.has(i)) {
      keep.push(p);
      for (const v of p.vertices) x0 = Math.max(x0, v[0]);
      return;
    }
    const b = bbox(p.vertices);
    const ref = pieceMap(input).get(p.size + "|" + p.piece_id);
    const rot = p.rotation ?? 0;
    const n = normalise(ref.vertices, rot);
    void b;
    items.push({
      size: p.size,
      piece_id: p.piece_id,
      set_id: p.set_id,
      marker_id: p.marker_id,
      verts: n.v,
      w: n.w,
      h: n.h,
      rotation: rot,
    });
  });
  shelf(items, input.W, x0);
  const mid = pl[0]?.marker_id ?? 1;
  const all = [
    ...keep,
    ...items.map((it) => ({
      marker_id: it.marker_id,
      set_id: it.set_id,
      size: it.size,
      piece_id: it.piece_id,
      vertices: it.verts.map(([x, y]) => [round(x + it.tx), round(y + it.ty)]),
      rotation: it.rotation,
    })),
  ];
  const counts = {};
  const sets = new Map();
  for (const p of all) sets.set(p.set_id, p.size);
  for (const s of sets.values()) counts[s] = (counts[s] || 0) + 1;
  const m = markerOf(input, mid, counts, [1], all);
  const plan = mkPlan(
    { ...req, input: { ...input, order: Object.fromEntries(SIZES.map((s) => [s, counts[s] || 0])) } },
    "renest",
    "Giác lại phần còn lại",
    "Phần chi tiết chưa khóa được giác lại.",
    [m],
    0,
  );
  plan.recommended = true;
  return [plan];
}

function startJob(req) {
  const id = "job" + ++jobSeq;
  const t0 = Date.now();
  const job = {
    id,
    req,
    t0,
    stopped: false,
    plans: null,
    error: null,
    infeasible: false,
    dur: req.kind === "plan" ? Math.max(2, Math.min(req.time_budget_s, SPEED)) : req.kind === "table_curve" ? 12 : 1.2,
  };
  jobs.set(id, job);
  registerJob(job);
  setTimeout(() => {
    try {
      job.plans =
        req.kind === "table_curve"
          ? []
          : req.kind === "plan"
            ? computePlans(req)
            : req.kind === "marker"
              ? computeMarker(req)
              : computeRenest(req);
    } catch (e) {
      if (e.infeasible) job.infeasible = true;
      job.error = e.message;
    }
  }, 50);
  return id;
}
const PHASES = [
  [0.15, "Phối cỡ"],
  [0.4, "Tính kế hoạch"],
  [0.85, "Giác sơ đồ"],
  [1.01, "Chọn phương án"],
];
const LOGS = [
  [0, "Đã nhận dữ liệu, bắt đầu tính."],
  [0.12, "Phối cỡ: thử các tỷ lệ cỡ trên một sơ đồ."],
  [0.3, "Tính số sơ đồ, số lớp và số bàn trải."],
  [0.5, "Giác sơ đồ cho từng phương án."],
  [0.8, "Kiểm tra độc lập từng phương án."],
  [0.98, "Chọn phương án có hiệu suất cao nhất."],
];
function state(job) {
  const el = (Date.now() - job.t0) / 1000;
  const ready = job.plans || job.error;
  const finished = job.stopped || (el >= job.dur && ready);
  let status = "running";
  if (job.error && ready) status = job.infeasible ? "infeasible" : "error";
  else if (finished) status = "done";
  const prog = status === "done" ? 1 : Math.min(0.98, el / job.dur);
  const phase = status === "done" ? "Hoàn tất" : status === "running" ? PHASES.find((p) => prog < p[0])[1] : "Dừng";
  const finalEff = job.plans?.[0]?.metrics.efficiency ?? 30;
  const T = Math.min(el, job.dur);
  const trace = [];
  for (let t = 0.5; t <= T + 1e-9; t += 0.5)
    trace.push({ t, efficiency: Math.round(finalEff * (1 - 0.35 * Math.exp(-t / (job.dur * 0.3))) * 100) / 100 });
  let plans = [];
  if (job.plans) {
    const n = status === "done" ? job.plans.length : prog > 0.9 ? 3 : prog > 0.7 ? 2 : prog > 0.5 ? 1 : 0;
    plans = job.plans.slice(0, n);
  }
  const log = LOGS.filter((l) => l[0] * job.dur <= el || status !== "running").map((l) => ({
    t: l[0] * job.dur,
    msg: l[1],
  }));
  if (status === "done" && job.stopped) log.push({ t: el, msg: "Người dùng dừng sớm, giữ kết quả tốt nhất hiện có." });
  if (status === "error" || status === "infeasible") log.push({ t: el, msg: job.error });
  // like the real server: the marker improved most recently, refreshed about once per second
  let preview = null;
  if (status === "running" && job.plans && prog > 0.3) {
    const all = job.plans.flatMap((pl) => pl.markers);
    const mk = all[Math.floor(el) % all.length];
    if (mk)
      preview = { counts: mk.counts, length_mm: mk.length_mm, efficiency: mk.efficiency, placements: mk.placements };
  }
  let curve = null;
  if (job.req.kind === "table_curve") {
    const cur = Number(job.req.limits?.max_length) || 11800;
    const lens = [6000, 8000, 10000, cur, 14000, 16000].filter((v, i, a) => a.indexOf(v) === i).sort((x, y) => x - y);
    const eff = (L) => Math.round((46 + 11 * (1 - Math.exp(-(L - 5000) / 4500))) * 100) / 100;
    const nDone = status === "done" ? lens.length : Math.floor((prog || 0) * lens.length);
    const points = lens
      .slice(0, nDone)
      .map((L) => ({
        length_mm: L,
        status: "ok",
        efficiency: eff(L),
        fabric_m: Math.round(((810 * 1.3 * 57) / eff(L)) * 100) / 100,
        longest_marker_mm: Math.min(L, 11740),
        n_markers: 8,
        n_spreads: 8,
        valid: true,
        source: "measured",
      }));
    const best = lens[lens.length - 1];
    const gain = eff(best) - eff(cur);
    curve = {
      current_mm: cur,
      current_source: "user",
      min_single_set_mm: 5200,
      thresholds: [
        { sets: 1, length_mm: 5200, measured: true },
        { sets: 2, length_mm: 9800, measured: true },
      ],
      noise_points: 1,
      points,
      pending_mm: lens.slice(nDone),
      running_mm: lens[nDone] ?? null,
      reference_job: null,
      done: status === "done",
      recommendation: {
        text:
          gain >= 1
            ? `Bàn dài ${best.toLocaleString("vi-VN")} mm tăng khoảng ${gain.toFixed(1).replace(".", ",")} điểm hiệu suất so với bàn hiện tại.`
            : "Bàn dài hơn không đáng kể so với bàn hiện tại.",
        worth_changing: gain >= 1,
        recommended_mm: gain >= 1 ? best : null,
        best_mm: best,
        delta_points: gain,
        delta_fabric_m: gain * 3,
        noise_points: 1,
        disclaimer: "Mỗi giá trị là mức tối thiểu đảm bảo từ một lần chạy ngắn.",
      },
    };
  }
  return {
    job_id: job.id,
    kind: job.req.kind,
    curve,
    status,
    error: job.error || undefined,
    phase,
    progress: prog,
    ahead: 0,
    preview,
    mixes: null,
    elapsed_s: Math.round(el * 100) / 100,
    log,
    trace,
    plans: status === "done" || status === "running" ? plans : [],
  };
}

// ---------- in-memory history (orders, jobs, plans, share links) shaped like finals/API.md; enough to exercise the history drawer and share links ----------
const orders = new Map();
let orderSeq = 0;
const jobMeta = new Map();
const shareTokens = new Map();
const versions = new Map();
function registerJob(job) {
  const { input, name } = job.req;
  if (!input) return;
  let o = [...orders.values()].find(
    (x) => x.name === name && x.W === input.W && JSON.stringify(x.order) === JSON.stringify(input.order),
  );
  if (!o) {
    o = {
      order_id: ++orderSeq,
      name,
      W: input.W,
      order: input.order,
      input,
      created_at: Date.now() / 1000,
      last_used: 0,
      jobIds: [],
    };
    orders.set(o.order_id, o);
  }
  o.last_used = Date.now() / 1000;
  o.jobIds.unshift(job.id);
  jobMeta.set(job.id, {
    order_id: o.order_id,
    name: `${KIND_VN[job.req.kind] || job.req.kind} ${o.jobIds.length}`,
    created_at: Date.now() / 1000,
    finished_at: null,
  });
}
const KIND_VN = { plan: "Kế hoạch", marker: "Giác theo cỡ", renest: "Giác lại" };
const planOf = (job, code) => (job.plans || []).find((x) => x.id === code) || versions.get(job.id + "|" + code);
function planRow(job, pl) {
  const mt = pl.metrics || {};
  return {
    job_id: job.id,
    code: pl.id,
    name: pl.name || pl.id,
    source: pl.source || "algorithm",
    recommended: !!pl.recommended,
    valid: pl.validation ? pl.validation.ok !== false : true,
    parent_code: pl.parent_code || null,
    note: pl.note || null,
    shared: [...shareTokens.values()].some((v) => v.job === job.id && v.code === pl.id),
    created_at: jobMeta.get(job.id)?.created_at ?? 0,
    n_markers: pl.markers?.length ?? 0,
    n_spreads: mt.n_spreads ?? 0,
    total_fabric_m: mt.total_fabric_m ?? 0,
    efficiency: mt.efficiency ?? 0,
    consumption_avg_m: mt.consumption_avg_m ?? 0,
    waste_m: mt.waste_m ?? 0,
    time_min: mt.time_min ?? 0,
  };
}
function jobRow(job) {
  const meta = jobMeta.get(job.id),
    st = state(job),
    o = orders.get(meta.order_id),
    best = st.plans?.[0]?.metrics;
  const L = job.req.limits || {};
  return {
    job_id: job.id,
    name: meta.name,
    kind: job.req.kind,
    status: st.status,
    outcome: st.status === "done" ? (job.stopped ? "stopped" : "completed") : null,
    settings: {
      mode: job.req.mode,
      limits: { max_layers: L.max_layers ?? null, max_sets: L.max_sets ?? null, max_length: L.max_length ?? null },
      time_budget_s: job.req.time_budget_s,
    },
    efficiency: best?.efficiency ?? null,
    total_fabric_m: best?.total_fabric_m ?? null,
    n_markers: st.plans?.[0]?.markers?.length ?? null,
    elapsed_s: st.elapsed_s,
    created_at: meta.created_at,
    finished_at: st.status === "done" ? meta.created_at + st.elapsed_s : null,
    order_id: o.order_id,
    order_name: o.name,
    parent_job_id: null,
  };
}
function orderRow(o) {
  const js = o.jobIds
    .map((id) => jobs.get(id))
    .filter(Boolean)
    .map(jobRow);
  const effs = js.map((j) => j.efficiency).filter((v) => v != null);
  return {
    order_id: o.order_id,
    name: o.name,
    W: o.W,
    order: o.order,
    created_at: o.created_at,
    last_used: o.last_used,
    n_jobs: js.length,
    best_efficiency: effs.length ? Math.max(...effs) : null,
    jobs: js,
  };
}
const strip = ({ jobs: _j, ...r }) => r;
// returns true when the request was handled
async function dbRoutes(req, res, p, url) {
  let m;
  const M = req.method;
  const noCookie = (c) => send(res, c, { detail: "Không tìm thấy." });
  if (M === "GET" && p === "/api/orders") {
    const rows = [...orders.values()]
      .sort((a, b) => b.last_used - a.last_used)
      .map(orderRow)
      .map(strip);
    res.setHeader("X-Total-Count", rows.length);
    send(res, 200, rows);
    return true;
  }
  if ((m = p.match(/^\/api\/orders\/(\d+)(\/input|\/compare)?$/))) {
    const o = orders.get(+m[1]);
    if (!o) {
      noCookie(404);
      return true;
    }
    if (M === "GET" && !m[2]) {
      send(res, 200, orderRow(o));
      return true;
    }
    if (M === "GET" && m[2] === "/input") {
      send(res, 200, o.input);
      return true;
    }
    if (M === "GET" && m[2] === "/compare") {
      const plans = [];
      for (const id of o.jobIds) {
        const j = jobs.get(id);
        if (!j?.plans) continue;
        for (const pl of j.plans)
          plans.push({
            ...planRow(j, pl),
            job_name: jobMeta.get(id).name,
            job_kind: j.req.kind,
            job_created_at: jobMeta.get(id).created_at,
            settings: jobRow(j).settings,
          });
      }
      plans.sort((a, b) => a.total_fabric_m - b.total_fabric_m);
      send(res, 200, { order: strip(orderRow(o)), plans });
      return true;
    }
    if (M === "PATCH") {
      const b = await readBody(req);
      if (b.name) o.name = String(b.name).slice(0, 80);
      send(res, 200, strip(orderRow(o)));
      return true;
    }
    if (M === "DELETE") {
      if (
        o.jobIds.some((id) => {
          const j = jobs.get(id);
          return j && state(j).status === "running";
        })
      ) {
        send(res, 409, { detail: "Đơn này đang có lượt tính chạy." });
        return true;
      }
      for (const id of o.jobIds) jobs.delete(id);
      orders.delete(o.order_id);
      res.writeHead(204);
      res.end();
      return true;
    }
  }
  if ((m = p.match(/^\/api\/jobs\/([^/]+)$/)) && (M === "PATCH" || M === "DELETE")) {
    const j = jobs.get(m[1]),
      meta = jobMeta.get(m[1]);
    if (!j || !meta) {
      noCookie(404);
      return true;
    }
    if (M === "PATCH") {
      const b = await readBody(req);
      if (b.name) meta.name = String(b.name).slice(0, 80);
      send(res, 200, jobRow(j));
      return true;
    }
    if (state(j).status === "running") {
      send(res, 409, { detail: "Lượt tính đang chạy." });
      return true;
    }
    const o = orders.get(meta.order_id);
    if (o) o.jobIds = o.jobIds.filter((x) => x !== m[1]);
    jobs.delete(m[1]);
    res.writeHead(204);
    res.end();
    return true;
  }
  if ((m = p.match(/^\/api\/jobs\/([^/]+)\/plans(?:\/([^/]+))?(\/share)?$/))) {
    const j = jobs.get(m[1]);
    if (!j?.plans) {
      noCookie(404);
      return true;
    }
    if (!m[2] && M === "GET") {
      send(
        res,
        200,
        j.plans.map((pl) => planRow(j, pl)),
      );
      return true;
    }
    const pl = planOf(j, m[2]);
    if (!pl) {
      noCookie(404);
      return true;
    }
    if (m[3] && M === "POST") {
      const token = "t" + Math.random().toString(36).slice(2, 12);
      for (const [k, v] of shareTokens) if (v.job === j.id && v.code === pl.id) shareTokens.delete(k);
      shareTokens.set(token, { job: j.id, code: pl.id });
      send(res, 201, { token, path: "/api/shared/" + token, plan: planRow(j, pl) });
      return true;
    }
    if (m[3] && M === "DELETE") {
      for (const [k, v] of shareTokens) if (v.job === j.id && v.code === pl.id) shareTokens.delete(k);
      res.writeHead(204);
      res.end();
      return true;
    }
    if (M === "GET") {
      send(res, 200, { ...pl, ...planRow(j, pl), id: pl.id });
      return true;
    }
  }
  if (M === "GET" && (m = p.match(/^\/api\/shared\/([\w-]+)$/))) {
    const sh = shareTokens.get(m[1]);
    const j = sh && jobs.get(sh.job);
    const pl = j && planOf(j, sh.code);
    if (!pl) {
      noCookie(404);
      return true;
    }
    const o = orders.get(jobMeta.get(j.id).order_id);
    send(res, 200, {
      plan: pl,
      order: { name: o.name, W: o.W, order: o.order },
      job: {
        kind: j.req.kind,
        mode: j.req.mode,
        limits: jobRow(j).settings.limits,
        created_at: jobMeta.get(j.id).created_at,
      },
    });
    return true;
  }
  if (p === "/api/me") {
    if (M === "GET") {
      const js = [...orders.values()].reduce((a, o) => a + o.jobIds.length, 0);
      send(res, 200, {
        has_workspace: orders.size > 0,
        stored: { orders: orders.size, jobs: js, plans: js * 5, bytes: js * 120000 },
        saving: true,
        limits: { retention_days: 30, max_jobs: 200, max_bytes: 200000000, max_active_jobs: 2 },
      });
      return true;
    }
    if (M === "DELETE") {
      const d = { orders: orders.size };
      orders.clear();
      jobMeta.clear();
      shareTokens.clear();
      send(res, 200, { deleted: d });
      return true;
    }
  }
  return false;
}

// ---------- http ----------
const send = (res, code, body) => {
  const s = JSON.stringify(body);
  res.writeHead(code, { "Content-Type": "application/json; charset=utf-8", "Content-Length": Buffer.byteLength(s) });
  res.end(s);
};
const readBody = (req) =>
  new Promise((ok, no) => {
    const c = [];
    req.on("data", (d) => c.push(d));
    req.on("end", () => {
      try {
        ok(c.length ? JSON.parse(Buffer.concat(c).toString("utf8")) : {});
      } catch (e) {
        no(e);
      }
    });
  });

const server = http.createServer(async (req, res) => {
  const url = new URL(req.url, "http://x");
  const p = url.pathname;
  try {
    if (req.method === "GET" && p === "/api/assistant/status")
      return send(
        res,
        200,
        process.env.MOCK_AI
          ? { ai_available: true, provider: "gemini", model: "gemini", max_text: 400, max_question: 300 }
          : { ai_available: false },
      );
    if (req.method === "POST" && p === "/api/assistant/settings") {
      // tiny rule reader: enough to exercise the proposal UI
      const b = await readBody(req);
      const t = String(b.text || "").toLowerCase();
      const cur = b.current || {};
      const changes = [];
      let m;
      const ch = (key, label, oldv, newv, value) =>
        changes.push({ key, label, old_text: String(oldv ?? "Tự đề xuất"), new_text: String(newv), value });
      if ((m = t.match(/(\d+(?:[.,]\d+)?)\s*m[eé]t/)))
        ch(
          "max_length",
          "Chiều dài bàn cắt",
          cur.max_length,
          m[1] + " m",
          Math.round(parseFloat(m[1].replace(",", ".")) * 1000),
        );
      if ((m = t.match(/(\d+)\s*lớp/))) ch("max_layers", "Số lớp tối đa", cur.max_layers, m[1], +m[1]);
      if ((m = t.match(/không quá\s*(\d+)\s*bộ|(\d+)\s*bộ/)))
        ch("max_sets", "Số bộ tối đa", cur.max_sets, m[1] || m[2], +(m[1] || m[2]));
      if ((m = t.match(/(\d+)\s*phút/))) ch("time_budget", "Thời gian tối đa", cur.time_budget, m[1] + " phút", +m[1]);
      if (/mỗi bộ 1 chiều/.test(t)) ch("mode", "Chiều hướng giác", cur.mode, "Mỗi bộ 1 chiều", "per_set");
      else if (/tất cả 1 chiều/.test(t)) ch("mode", "Chiều hướng giác", cur.mode, "Tất cả 1 chiều", "one_way");
      else if (/xoay tự do|tự do/.test(t)) ch("mode", "Chiều hướng giác", cur.mode, "Tự do", "free");
      return send(res, 200, {
        source: b.use_ai === false ? "basic" : "ai",
        ai_note: null,
        question: null,
        changes,
        notes: [],
        found: changes.length > 0,
      });
    }
    if (req.method === "POST" && p === "/api/assistant/ask") {
      const b = await readBody(req);
      return send(res, 200, {
        source: "basic",
        text: "(mock) Phương án này ít vải nhất trong các phương án đã tính. Câu hỏi: " + String(b.question || ""),
        ai_note: null,
      });
    }
    if (req.method === "GET" && p === "/api/samples") return send(res, 200, sampleInfos());
    if (await dbRoutes(req, res, p, url)) return;
    let m;
    if (req.method === "GET" && (m = p.match(/^\/api\/samples\/(.+)$/))) {
      const n = decodeURIComponent(m[1]);
      if (!files.includes(n + ".json")) return send(res, 404, { detail: "Không có bộ dữ liệu mẫu này." });
      return send(res, 200, load(n));
    }
    if (req.method === "POST" && p === "/api/validate") return send(res, 200, validate(await readBody(req)));
    if (req.method === "POST" && p === "/api/jobs") {
      const b = await readBody(req);
      if (!b.input?.pieces || !b.input?.order) return send(res, 422, { detail: "Thiếu input." });
      return send(res, 200, { job_id: startJob(b) });
    }
    if (req.method === "GET" && (m = p.match(/^\/api\/jobs\/([^/]+)$/))) {
      const j = jobs.get(m[1]);
      return j ? send(res, 200, state(j)) : send(res, 404, { detail: "Không tìm thấy tác vụ." });
    }
    if (req.method === "POST" && (m = p.match(/^\/api\/jobs\/([^/]+)\/stop$/))) {
      const j = jobs.get(m[1]);
      if (!j) return send(res, 404, { detail: "Không tìm thấy tác vụ." });
      if (j.plans) j.stopped = true;
      else setTimeout(() => (j.stopped = true), 200);
      return send(res, 200, state(j));
    }
    send(res, 404, { detail: "Không có đường dẫn này." });
  } catch (e) {
    send(res, 500, { detail: String(e?.message || e) });
  }
});
server.listen(PORT, () => console.log(`mock API on http://localhost:${PORT}`));
