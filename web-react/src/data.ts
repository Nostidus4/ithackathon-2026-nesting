import { useEffect, useState } from "react";
import type { Drawable, LayoutDoc, Method, Summary } from "./types";

const base = import.meta.env.BASE_URL;

export function useSummary() {
  const [s, setS] = useState<Summary | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    fetch(`${base}data/summary.json`)
      .then((r) => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); })
      .then(setS)
      .catch((e) => setErr(String(e)));
  }, []);
  return { summary: s, error: err };
}

const layoutCache = new Map<string, Promise<LayoutDoc>>();
export function loadLayout(name: string): Promise<LayoutDoc> {
  let p = layoutCache.get(name);
  if (!p) {
    p = fetch(`${base}data/layouts/${name}.json`).then((r) => {
      if (!r.ok) throw new Error(`layout ${name}: HTTP ${r.status}`);
      return r.json();
    });
    p.catch(() => layoutCache.delete(name));
    layoutCache.set(name, p);
  }
  return p;
}

// ---------- stats ----------
export const mean = (a: number[]) => (a.length ? a.reduce((x, y) => x + y, 0) / a.length : NaN);
export interface Stat { count: number; meanNUB: number; invalid: number; maxWall: number; meanN: number; sumN: number }
export function stats(m: Method, insts: string[]): Stat {
  const rs = insts.map((s) => m.results[s]).filter(Boolean);
  const walls = rs.map((r) => r.wall ?? 0);
  return {
    count: rs.length,
    meanNUB: mean(rs.map((r) => r.n / r.ub)),
    invalid: rs.filter((r) => !r.valid).length,
    maxWall: walls.length ? Math.max(...walls) : 0,
    meanN: mean(rs.map((r) => r.n)),
    sumN: rs.reduce((a, r) => a + r.n, 0),
  };
}
export const fmt = (x: number, d = 3) => (Number.isFinite(x) ? x.toFixed(d) : "–");
export const pct = (x: number, d = 1) => (Number.isFinite(x) ? (100 * x).toFixed(d) + "%" : "–");

// ---------- method presentation ----------
const COLORS: Record<string, string> = {
  shelf: "var(--c-shelf)", base_A: "var(--c-a)", base_B: "var(--c-b)", base_C: "var(--c-c)", base_H3e: "var(--c-h3e)",
  sparrow_a120: "var(--c-sparrow)", sparrow_b600: "var(--c-sparrow2)",
  kas_acc2: "var(--c-kas)", kas_new_s0: "var(--c-kas)", kas_new_s1: "var(--c-kas2)",
  kas_base_s0: "var(--c-kasbase)", kas_base_s1: "var(--c-kasbase2)",
  kas_dev200_new: "var(--c-kas)", kas_dev200_base: "var(--c-kasbase)", kas_q0: "var(--c-kas)", kas_circles: "var(--c-kas)",
  circ_shelf: "var(--c-shelf)", circ_hex: "var(--c-hex)",
};
export const colorOf = (k: string) => COLORS[k] ?? "var(--c-a)";
const ORDER = ["shelf", "circ_shelf", "base_A", "base_C", "base_B", "circ_hex", "sparrow_a120", "sparrow_b600", "base_H3e",
  "kas_base_s0", "kas_base_s1", "kas_dev200_base", "kas_acc2", "kas_new_s0", "kas_new_s1", "kas_dev200_new", "kas_q0", "kas_circles"];
export const orderOf = (k: string) => { const i = ORDER.indexOf(k); return i < 0 ? 99 : i; };

const SCOPE: Record<string, string> = { kas_dev200_new: "dev_200", kas_dev200_base: "dev_200", kas_q0: "q0", kas_circles: "circles", circ_shelf: "circles", circ_hex: "circles" };
export const inScope = (key: string, ds: string) => (SCOPE[key] ? SCOPE[key] === ds : ds === "mini_30" || ds === "dev_200");

export function methodsFor(summary: Summary, insts: string[], minCover = 0.5, ds = "mini_30"): Method[] {
  return summary.methods
    .filter((m) => inScope(m.key, ds))
    .filter((m) => insts.filter((s) => m.results[s]).length >= Math.max(1, minCover * insts.length))
    .sort((a, b) => orderOf(a.key) - orderOf(b.key));
}

// ---------- layout -> drawable ----------
export function drawableFromDoc(doc: LayoutDoc, key: string): Drawable | null {
  const run = doc.runs[key];
  if (!run) return null;
  const defs = doc.pieces.map((p) => {
    if (p.r !== undefined) return { id: p.id, r: p.r, area: p.area };
    const v = p.v!; let mx = 0, my = 0; const k = v.length / 2;
    for (let i = 0; i < v.length; i += 2) { mx += v[i]; my += v[i + 1]; }
    mx /= k; my /= k;
    let d = "";
    for (let i = 0; i < v.length; i += 2) d += (i ? "L" : "M") + (v[i] - mx).toFixed(1) + " " + (v[i + 1] - my).toFixed(1);
    return { id: p.id, d: d + "Z", area: p.area, _v: v, _mx: mx, _my: my } as any;
  });
  let xmax = 0;
  const items = run.pl.map(([kit, type, th, x, y]) => {
    const d: any = defs[type];
    if (d.r !== undefined) xmax = Math.max(xmax, x + d.r);
    else {
      const c = Math.cos(th), s = Math.sin(th), v: number[] = d._v;
      for (let i = 0; i < v.length; i += 2) {
        const px = v[i] - d._mx, py = v[i + 1] - d._my;
        const X = x + c * px - s * py;
        if (X > xmax) xmax = X;
      }
    }
    return { kit, type, x, y, deg: (th * 180) / Math.PI };
  });
  return { L: doc.L, W: doc.W, defs, items, blocks: run.blocks?.blocks, xmax };
}

export function kitColor(kit: number) {
  const h = (kit * 137.508) % 360;
  return `hsl(${h.toFixed(0)} 62% 58%)`;
}
export function typeColor(t: number) {
  const h = (t * 47 + 20) % 360;
  return `hsl(${h.toFixed(0)} 65% ${t % 2 ? 52 : 64}%)`;
}
