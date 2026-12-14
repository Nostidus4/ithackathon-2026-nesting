import type { DefGeom, Drawable, Item } from "../types";

export interface Report {
  dr: Drawable; nKits: number; complete: number; incomplete: string[]; ub: number; areaKit: number; xmax: number; placements: number;
  oob: string[]; unknown: string[]; errors: string[];
}
function area(v: number[][]) { let a = 0; for (let i = 0; i < v.length; i++) { const [x1, y1] = v[i], [x2, y2] = v[(i + 1) % v.length]; a += x1 * y2 - x2 * y1; } return Math.abs(a) / 2; }
const isPt = (p: any) => Array.isArray(p) && p.length === 2 && p.every((x) => typeof x === "number" && Number.isFinite(x));

/** Basic browser-side sanity check of an (input, output) pair. NOT the official checker. */
export function analyse(inp: any, out: any): Report {
  const errors: string[] = [];
  if (!inp || !Array.isArray(inp.pieces)) errors.push("Input thiếu mảng 'pieces'.");
  if (!out || !Array.isArray(out.placements)) errors.push("Output thiếu mảng 'placements'.");
  const L = Number(inp?.L) || 6000, W = Number(inp?.W) || 1500;
  const types = new Map<string, { q: number; a: number }>();
  let areaKit = 0;
  for (const p of inp?.pieces ?? []) {
    const a = p.radius != null ? Math.PI * p.radius * p.radius : Array.isArray(p.vertices) ? area(p.vertices) : 0;
    types.set(String(p.id), { q: Number(p.quantity) || 0, a }); areaKit += (Number(p.quantity) || 0) * a;
  }
  const ub = areaKit > 0 ? Math.floor((L * W) / areaKit + 1e-9) : 0;
  const kits = new Map<number, Map<string, number>>();
  const oob: string[] = [], unknown: string[] = [];
  const defs: DefGeom[] = []; const items: Item[] = [];
  let xmax = 0;
  const kitIdx = new Map<number, number>();
  const specs = new Map<string, any>((inp?.pieces ?? []).map((p: any) => [String(p.id), p]));
  for (const [k, pl] of (out?.placements ?? []).entries()) {
    const pid = String(pl.piece_id), kit = Number(pl.set_id);
    if (!types.has(pid)) { if (unknown.length < 5) unknown.push(`placement #${k}: piece_id "${pid}" không có trong input`); continue; }
    if (!kitIdx.has(kit)) kitIdx.set(kit, kitIdx.size + 1);
    const m = kits.get(kit) ?? new Map(); m.set(pid, (m.get(pid) ?? 0) + 1); kits.set(kit, m);
    const spec = specs.get(pid);
    if (spec.radius != null && isPt(pl.center)) {
      const [cx, cy] = pl.center, r = spec.radius;
      if (cx - r < -1e-6 || cx + r > L + 1e-6 || cy - r < -1e-6 || cy + r > W + 1e-6) { if (oob.length < 5) oob.push(`${pid} (bộ ${kit}) vượt tấm vải`); }
      xmax = Math.max(xmax, cx + r);
      defs.push({ id: pid, r, area: Math.PI * r * r, pts: [], rad: r }); items.push({ kit: kitIdx.get(kit)!, type: defs.length - 1, x: cx, y: cy, th: 0, label: pid });
    } else if (Array.isArray(pl.vertices) && pl.vertices.every(isPt)) {
      const v: number[][] = pl.vertices; let bad = false;
      for (const [x, y] of v) { xmax = Math.max(xmax, x); if (x < -1e-6 || x > L + 1e-6 || y < -1e-6 || y > W + 1e-6) bad = true; }
      if (bad && oob.length < 5) oob.push(`${pid} (bộ ${kit}) có đỉnh ngoài [0,${L}]×[0,${W}]`);
      const mx = v.reduce((a, p) => a + p[0], 0) / v.length, my = v.reduce((a, p) => a + p[1], 0) / v.length;
      const pts = v.flatMap(([x, y]) => [x - mx, y - my]); let rad = 0; for (let i = 0; i < pts.length; i += 2) rad = Math.max(rad, Math.hypot(pts[i], pts[i + 1]));
      defs.push({ id: pid, area: area(v), pts, rad }); items.push({ kit: kitIdx.get(kit)!, type: defs.length - 1, x: mx, y: my, th: 0, label: pid });
    } else if (errors.length < 5) errors.push(`placement #${k}: thiếu 'vertices'/'center' hợp lệ`);
  }
  const incomplete: string[] = []; let complete = 0;
  for (const [kit, m] of kits) {
    const ok = [...types].every(([id, t]) => (m.get(id) ?? 0) === t.q) && [...m.keys()].every((id) => types.has(id));
    if (ok) complete++; else if (incomplete.length < 5) incomplete.push(`bộ ${kit}: số lượng mảnh không khớp input`);
  }
  return { dr: { L, W, defs, items, xmax }, nKits: kits.size, complete, incomplete, ub, areaKit, xmax, placements: items.length, oob, unknown, errors };
}
