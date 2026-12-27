import type { Input, MarkerT, Metrics, Placement, Plan, SizeName, ResultFile } from "./types";
import { area, bbox } from "./geometry";
import { sizesOf } from "./geometry";

export const sum = (a: number[]) => a.reduce((s, v) => s + v, 0);

export interface SetInfo {
  marker_id: number;
  set_id: number;
  size: SizeName;
  missing: { piece_id: string; need: number; have: number }[];
  extra: { piece_id: string; need: number; have: number }[];
  complete: boolean;
}

/** Per-set completeness of a marker's placements against the input pieces (exam: "kiểm tra đủ bộ"). */
export function setStatus(pl: Placement[], input: Input): SetInfo[] {
  const need = new Map<string, Map<string, number>>();
  for (const p of input.pieces) {
    let m = need.get(p.size);
    if (!m) need.set(p.size, (m = new Map()));
    m.set(p.id, (m.get(p.id) || 0) + p.quantity);
  }
  const sets = new Map<string, { marker_id: number; set_id: number; size: SizeName; have: Map<string, number> }>();
  for (const p of pl) {
    const k = p.marker_id + "|" + p.set_id;
    let s = sets.get(k);
    if (!s) sets.set(k, (s = { marker_id: p.marker_id, set_id: p.set_id, size: p.size, have: new Map() }));
    s.have.set(p.piece_id, (s.have.get(p.piece_id) || 0) + 1);
  }
  const out: SetInfo[] = [];
  for (const s of sets.values()) {
    const nd = need.get(s.size) || new Map<string, number>();
    const missing: SetInfo["missing"] = [],
      extra: SetInfo["extra"] = [];
    for (const [id, q] of nd) {
      const h = s.have.get(id) || 0;
      if (h < q) missing.push({ piece_id: id, need: q, have: h });
    }
    for (const [id, h] of s.have) {
      const q = nd.get(id) || 0;
      if (h > q) extra.push({ piece_id: id, need: q, have: h });
    }
    out.push({
      marker_id: s.marker_id,
      set_id: s.set_id,
      size: s.size,
      missing,
      extra,
      complete: missing.length === 0 && extra.length === 0,
    });
  }
  return out.sort((a, b) => a.set_id - b.set_id);
}

export function countsFrom(pl: Placement[], input: Input): Record<SizeName, number> {
  const c: Record<SizeName, number> = {};
  for (const s of sizesOf(input)) c[s] = 0;
  for (const s of setStatus(pl, input)) if (s.complete) c[s.size] = (c[s.size] || 0) + 1;
  return c;
}

export function markerLength(pl: Placement[]): number {
  let m = 0;
  for (const p of pl) for (const v of p.vertices) if (Number.isFinite(v[0]) && v[0] > m) m = v[0];
  return m; // measured from x = 0; a piece past the left edge adds nothing
}

export function rebuildMarker(m: MarkerT, pl: Placement[], input: Input): MarkerT {
  const length = markerLength(pl);
  const a = sum(pl.map((p) => area(p.vertices)));
  return {
    ...m,
    placements: pl,
    counts: countsFrom(pl, input),
    length_mm: length,
    efficiency: length > 0 ? (a / (length * input.W)) * 100 : 0,
  };
}

/** Recompute all 8 metrics (except processing time) from markers. Used after manual edits. */
export function recomputeMetrics(markers: MarkerT[], input: Input, time_min: number): Metrics {
  const sizes = sizesOf(input);
  let fabricMm = 0,
    areaAll = 0;
  const fabricBy: Record<string, number> = {};
  for (const s of sizes) fabricBy[s] = 0;
  for (const m of markers) {
    const layers = sum(m.spreads);
    const fab = m.length_mm * layers;
    const aBy: Record<string, number> = {};
    let aTot = 0;
    for (const p of m.placements) {
      const a = area(p.vertices);
      aBy[p.size] = (aBy[p.size] || 0) + a;
      aTot += a;
    }
    fabricMm += fab;
    areaAll += aTot * layers;
    if (aTot > 0) for (const s of Object.keys(aBy)) fabricBy[s] = (fabricBy[s] || 0) + (fab * aBy[s]) / aTot;
  }
  const totalProducts = sum(sizes.map((s) => input.order[s] || 0));
  const cons: Record<string, number> = {};
  for (const s of sizes) if ((input.order[s] || 0) > 0) cons[s] = fabricBy[s] / 1000 / input.order[s];
  return {
    n_markers: markers.length,
    n_spreads: sum(markers.map((m) => m.spreads.length)),
    total_fabric_m: fabricMm / 1000,
    efficiency: fabricMm > 0 ? (areaAll / (fabricMm * input.W)) * 100 : 0,
    consumption_avg_m: totalProducts > 0 ? fabricMm / 1000 / totalProducts : 0,
    consumption_by_size: cons,
    waste_m: fabricMm > 0 ? (fabricMm * input.W - areaAll) / input.W / 1000 : 0,
    time_min,
  };
}

export function produced(markers: MarkerT[], sizes: SizeName[]): Record<SizeName, number> {
  const r: Record<SizeName, number> = {};
  for (const s of sizes) r[s] = 0;
  for (const m of markers) {
    const l = sum(m.spreads);
    for (const s of sizes) r[s] += (m.counts[s] || 0) * l;
  }
  return r;
}

export function toResultFile(markers: MarkerT[]): ResultFile {
  return {
    markers: markers.map((m) => ({ marker_id: m.marker_id, spreads: m.spreads })),
    placements: markers.flatMap((m) =>
      m.placements.map((p) => ({
        marker_id: p.marker_id,
        set_id: p.set_id,
        size: p.size,
        piece_id: p.piece_id,
        vertices: p.vertices,
      })),
    ),
  };
}

/** Rebuild a Plan after edits to a marker. Validation is kept stale until /api/validate returns. */
export function withMarker(plan: Plan, idx: number, pl: Placement[], input: Input): Plan {
  const markers = plan.markers.map((m, i) => (i === idx ? rebuildMarker(m, pl, input) : m));
  return { ...plan, markers, metrics: recomputeMetrics(markers, input, plan.metrics.time_min) };
}
export { bbox };
