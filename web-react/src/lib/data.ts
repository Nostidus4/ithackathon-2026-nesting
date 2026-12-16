import { useEffect, useState } from "react";
import type { Drawable, LayoutDoc, Method, PieceDef, ReplayDoc, ReplaySnapshot, Summary, DefGeom, Item } from "../types";

const base = import.meta.env.BASE_URL;
export const dataUrl = (p: string) => `${base}data/${p}`;

export function useSummary() {
  const [s, setS] = useState<Summary | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    fetch(dataUrl("summary.json"))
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
    p = fetch(dataUrl(`layouts/${name}.json`)).then((r) => {
      if (!r.ok) throw new Error(`layout ${name}: HTTP ${r.status}`);
      return r.json();
    });
    p.catch(() => layoutCache.delete(name));
    layoutCache.set(name, p);
  }
  return p;
}

// ---------- replay (real solver snapshots; fixture only when built with VITE_FIXTURES=1) ----------
const replayCache = new Map<string, Promise<ReplayDoc | null>>();
export function loadReplay(set: string, available: boolean): Promise<ReplayDoc | null> {
  let p = replayCache.get(set);
  if (!p) {
    p = (async () => {
      if (available) {
        try {
          const r = await fetch(dataUrl(`replay/${set}/index.json`));
          if (r.ok) return (await r.json()) as ReplayDoc;
        } catch { /* fall through */ }
      }
      if (import.meta.env.VITE_FIXTURES === "1") {
        const mods = import.meta.glob("../__fixtures__/replay/*/index.json");
        const k = Object.keys(mods).find((x) => x.includes(`/${set}/`));
        if (k) { const m: any = await mods[k](); return { ...(m.default ?? m), fixture: true } as ReplayDoc; }
      }
      return null;
    })();
    replayCache.set(set, p);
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
export const fmt = (x: number | null | undefined, d = 3) => (x != null && Number.isFinite(x) ? x.toFixed(d) : "–");
export const pct = (x: number, d = 1) => (Number.isFinite(x) ? (100 * x).toFixed(d) + "%" : "–");
export const num = (x: number) => x.toLocaleString("vi-VN").replace(/\./g, "\u202f");

// ---------- method presentation: colour by ROLE, not by method ----------
export const roleVar = (role: string) => (role === "kas" ? "var(--kas)" : role === "rival" ? "var(--rival-fill)" : "var(--base-fill)");
export const roleOf = (s: Summary, key: string) => s.methods.find((m) => m.key === key)?.role ?? "base";
export const colorOf = (s: Summary, key: string) => roleVar(roleOf(s, key));
export const shortOf = (s: Summary, key: string) => s.methods.find((m) => m.key === key)?.short_label ?? key;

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
/** Run keys that exist in a layout doc, in presentation order. */
export const defaultRun = (keys: string[]) => keys.find((k) => /^kas_(new_s0|dev200_new|q0|circles)$/.test(k)) ?? keys[0];

// ---------- layout -> drawable ----------
export function defsFromPieces(pieces: PieceDef[]): DefGeom[] {
  return pieces.map((p) => {
    if (p.r !== undefined) return { id: p.id, r: p.r, area: p.area, pts: [], rad: p.r };
    const v = p.v!; let mx = 0, my = 0; const k = v.length / 2;
    for (let i = 0; i < v.length; i += 2) { mx += v[i]; my += v[i + 1]; }
    mx /= k; my /= k;
    const pts: number[] = []; let rad = 0;
    for (let i = 0; i < v.length; i += 2) {
      const x = v[i] - mx, y = v[i + 1] - my;
      pts.push(x, y); rad = Math.max(rad, Math.hypot(x, y));
    }
    return { id: p.id, area: p.area, pts, rad };
  });
}
export function xmaxOf(defs: DefGeom[], items: Item[]) {
  let xmax = 0;
  for (const it of items) {
    const d = defs[it.type];
    if (d.r !== undefined) { xmax = Math.max(xmax, it.x + d.r); continue; }
    const c = Math.cos(it.th), s = Math.sin(it.th);
    for (let i = 0; i < d.pts.length; i += 2) {
      const X = it.x + c * d.pts[i] - s * d.pts[i + 1];
      if (X > xmax) xmax = X;
    }
  }
  return xmax;
}
export function itemsFromPl(pl: number[][]): Item[] {
  return pl.map(([kit, type, th, x, y]) => ({ kit, type, x, y, th }));
}
export function drawableFromDoc(doc: { L: number; W: number; pieces: PieceDef[] }, pl: number[][], blocks?: number[][], defs?: DefGeom[]): Drawable {
  const d = defs ?? defsFromPieces(doc.pieces);
  const items = itemsFromPl(pl);
  return { L: doc.L, W: doc.W, defs: d, items, blocks, xmax: xmaxOf(d, items) };
}
export function drawableFromRun(doc: LayoutDoc, key: string): Drawable | null {
  const run = doc.runs[key];
  return run ? drawableFromDoc(doc, run.pl, run.blocks?.blocks) : null;
}
export function drawableFromSnapshot(doc: ReplayDoc, sn: ReplaySnapshot, defs?: DefGeom[]): Drawable {
  return drawableFromDoc(doc, sn.pl, sn.blocks?.map((b) => [b[0], b[1], b[2]]), defs);
}

// ---------- kit palette: monochrome paper tones (the signal orange is reserved for KAS / the accent kit); adjacent kits differ in lightness
const KIT_L_LIGHT = [96, 82, 90, 76, 93.5, 79, 87, 73, 85], KIT_L_DARK = [22, 31, 26, 35, 20, 29, 24, 33, 27];
export function kitColors(dark: boolean, n = 9) {
  return (dark ? KIT_L_DARK : KIT_L_LIGHT).slice(0, n).map((l) => `hsl(40 ${dark ? 5 : 16}% ${l}%)`);
}
export function typeColors(dark: boolean, n: number) {
  return Array.from({ length: n }, (_, t) => { const k = (t * 5) % Math.max(1, n); const f = n > 1 ? k / (n - 1) : 0;
    return `hsl(${30 + (t % 3) * 8} ${dark ? 6 : 14 + (t % 2) * 6}% ${dark ? 18 + f * 22 : 96 - f * 28}%)`; });
}
