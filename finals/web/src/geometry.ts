import { sortSizes } from "./sizes";
import type { Pt, Placement, Input, InPiece, SizeName } from "./types";

export interface BBox {
  x0: number;
  y0: number;
  x1: number;
  y1: number;
}

export function bbox(v: Pt[]): BBox {
  let x0 = Infinity,
    y0 = Infinity,
    x1 = -Infinity,
    y1 = -Infinity;
  for (const [x, y] of v) {
    if (x < x0) x0 = x;
    if (x > x1) x1 = x;
    if (y < y0) y0 = y;
    if (y > y1) y1 = y;
  }
  return { x0, y0, x1, y1 };
}
export function area(v: Pt[]): number {
  let s = 0;
  for (let i = 0, n = v.length; i < n; i++) {
    const a = v[i],
      b = v[(i + 1) % n];
    s += a[0] * b[1] - b[0] * a[1];
  }
  return Math.abs(s) / 2;
}
export function centroid(v: Pt[]): Pt {
  let a = 0,
    cx = 0,
    cy = 0;
  for (let i = 0, n = v.length; i < n; i++) {
    const p = v[i],
      q = v[(i + 1) % n];
    const c = p[0] * q[1] - q[0] * p[1];
    a += c;
    cx += (p[0] + q[0]) * c;
    cy += (p[1] + q[1]) * c;
  }
  if (Math.abs(a) < 1e-9) {
    const b = bbox(v);
    return [(b.x0 + b.x1) / 2, (b.y0 + b.y1) / 2];
  }
  return [cx / (3 * a), cy / (3 * a)];
}
export function translate(v: Pt[], dx: number, dy: number): Pt[] {
  return v.map(([x, y]) => [x + dx, y + dy] as Pt);
}
/** rotate 180 degrees about point c: Q = 2c - P (vertex order kept) */
export function rot180(v: Pt[], c: Pt): Pt[] {
  return v.map(([x, y]) => [2 * c[0] - x, 2 * c[1] - y] as Pt);
}
export function bboxCenter(b: BBox): Pt {
  return [(b.x0 + b.x1) / 2, (b.y0 + b.y1) / 2];
}

const EPS = 0.01;

function distPtSeg(px: number, py: number, a: Pt, b: Pt): number {
  const dx = b[0] - a[0],
    dy = b[1] - a[1];
  const l2 = dx * dx + dy * dy;
  let t = l2 === 0 ? 0 : ((px - a[0]) * dx + (py - a[1]) * dy) / l2;
  t = Math.max(0, Math.min(1, t));
  return Math.hypot(px - (a[0] + t * dx), py - (a[1] + t * dy));
}
/** 1 strictly inside (by > EPS), 0 on boundary (within EPS), -1 outside */
function pip(px: number, py: number, poly: Pt[]): number {
  const n = poly.length;
  for (let i = 0; i < n; i++) if (distPtSeg(px, py, poly[i], poly[(i + 1) % n]) <= EPS) return 0;
  let inside = false;
  for (let i = 0, j = n - 1; i < n; j = i++) {
    const a = poly[i],
      b = poly[j];
    if (a[1] > py !== b[1] > py && px < ((b[0] - a[0]) * (py - a[1])) / (b[1] - a[1]) + a[0]) inside = !inside;
  }
  return inside ? 1 : -1;
}
function sgn(ax: number, ay: number, bx: number, by: number, cx: number, cy: number, len: number): number {
  const v = ((bx - ax) * (cy - ay) - (by - ay) * (cx - ax)) / (len || 1);
  return v > EPS ? 1 : v < -EPS ? -1 : 0;
}
function properCross(a: Pt, b: Pt, c: Pt, d: Pt): boolean {
  const l1 = Math.hypot(b[0] - a[0], b[1] - a[1]),
    l2 = Math.hypot(d[0] - c[0], d[1] - c[1]);
  const o1 = sgn(a[0], a[1], b[0], b[1], c[0], c[1], l1),
    o2 = sgn(a[0], a[1], b[0], b[1], d[0], d[1], l1);
  const o3 = sgn(c[0], c[1], d[0], d[1], a[0], a[1], l2),
    o4 = sgn(c[0], c[1], d[0], d[1], b[0], b[1], l2);
  return o1 * o2 < 0 && o3 * o4 < 0;
}
function interiorPoint(p: Pt[]): Pt | null {
  const c = centroid(p);
  if (pip(c[0], c[1], p) === 1) return c;
  const b = bbox(p);
  const ym = (b.y0 + b.y1) / 2;
  // scanline fallback
  const xs: number[] = [];
  for (let i = 0, n = p.length; i < n; i++) {
    const a = p[i],
      q = p[(i + 1) % n];
    if (a[1] > ym !== q[1] > ym) xs.push(a[0] + ((ym - a[1]) / (q[1] - a[1])) * (q[0] - a[0]));
  }
  xs.sort((x, y) => x - y);
  for (let i = 0; i + 1 < xs.length; i += 2) {
    const m: Pt = [(xs[i] + xs[i + 1]) / 2, ym];
    if (pip(m[0], m[1], p) === 1) return m;
  }
  return null;
}
/** true when the interiors of two polygons overlap by more than the tolerance */
export function polysOverlap(a: Pt[], ba: BBox, b: Pt[], bb: BBox): boolean {
  if (ba.x1 <= bb.x0 + EPS || bb.x1 <= ba.x0 + EPS || ba.y1 <= bb.y0 + EPS || bb.y1 <= ba.y0 + EPS) return false;
  const na = a.length,
    nb = b.length;
  for (let i = 0; i < na; i++) {
    const p = a[i],
      q = a[(i + 1) % na];
    const sx0 = Math.min(p[0], q[0]),
      sx1 = Math.max(p[0], q[0]),
      sy0 = Math.min(p[1], q[1]),
      sy1 = Math.max(p[1], q[1]);
    if (sx1 < bb.x0 || sx0 > bb.x1 || sy1 < bb.y0 || sy0 > bb.y1) continue;
    for (let j = 0; j < nb; j++) if (properCross(p, q, b[j], b[(j + 1) % nb])) return true;
  }
  for (let i = 0; i < na; i++) if (pip(a[i][0], a[i][1], b) === 1) return true;
  for (let j = 0; j < nb; j++) if (pip(b[j][0], b[j][1], a) === 1) return true;
  // edge midpoints (catches coincident-vertex overlaps)
  for (let i = 0; i < na; i++) {
    const p = a[i],
      q = a[(i + 1) % na];
    if (pip((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, b) === 1) return true;
  }
  for (let j = 0; j < nb; j++) {
    const p = b[j],
      q = b[(j + 1) % nb];
    if (pip((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, a) === 1) return true;
  }
  const ia = interiorPoint(a);
  if (ia && pip(ia[0], ia[1], b) === 1) return true;
  const ib = interiorPoint(b);
  if (ib && pip(ib[0], ib[1], a) === 1) return true;
  return false;
}
export function pointInPoly(px: number, py: number, poly: Pt[]): boolean {
  let inside = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const a = poly[i],
      b = poly[j];
    if (a[1] > py !== b[1] > py && px < ((b[0] - a[0]) * (py - a[1])) / (b[1] - a[1]) + a[0]) inside = !inside;
  }
  return inside;
}

export interface Conflicts {
  overlap: Set<number>;
  outside: Set<number>;
  pairs: [number, number][];
}

/** Pairs of overlapping placements among `idx` (all when undefined) vs all. boxes must align with placements. */
export function overlapPairs(pl: Placement[], boxes: BBox[], only?: Set<number>): [number, number][] {
  const n = pl.length;
  const order = Array.from({ length: n }, (_, i) => i).sort((a, b) => boxes[a].x0 - boxes[b].x0);
  const out: [number, number][] = [];
  for (let ii = 0; ii < n; ii++) {
    const i = order[ii];
    for (let jj = ii + 1; jj < n; jj++) {
      const j = order[jj];
      if (boxes[j].x0 >= boxes[i].x1 - EPS) break;
      if (only && !only.has(i) && !only.has(j)) continue;
      if (polysOverlap(pl[i].vertices, boxes[i], pl[j].vertices, boxes[j])) out.push(i < j ? [i, j] : [j, i]);
    }
  }
  return out;
}
export function outsideSet(boxes: BBox[], W: number): Set<number> {
  const s = new Set<number>();
  boxes.forEach((b, i) => {
    if (b.y0 < -EPS || b.y1 > W + EPS || b.x0 < -EPS) s.add(i);
  });
  return s;
}
export function conflictsFromPairs(pairs: [number, number][], outside: Set<number>): Conflicts {
  const overlap = new Set<number>();
  for (const [a, b] of pairs) {
    overlap.add(a);
    overlap.add(b);
  }
  return { overlap, outside, pairs };
}

/** Reference lookup of input pieces for shape comparison */
export function pieceIndex(input: Input): Map<string, InPiece> {
  const m = new Map<string, InPiece>();
  for (const p of input.pieces) m.set(p.size + "|" + p.id, p);
  return m;
}
/** Sizes of the input in display order (never Object.keys order: integer-like keys such as "41" are reordered by JavaScript). */
export function sizesOf(input: Input): SizeName[] {
  return sortSizes(new Set([...Object.keys(input.order), ...input.pieces.map((p) => p.size)]));
}
