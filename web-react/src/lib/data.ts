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

// ---------- kit palette: muted "textile dye" hues (no orange: that is the signal colour). Same kit = same hue;
// three small lightness steps per piece type keep a kit readable as one garment without looking flat.
// [hue, saturation %, lightness % light theme, lightness % dark theme]; order alternates warm/cool so neighbours differ.
const DYES: [number, number, number, number][] = [
  [222, 34, 60, 46],  // indigo / denim
  [176, 28, 56, 42],  // teal
  [345, 30, 70, 48],  // dusty rose
  [72, 26, 56, 42],   // olive
  [205, 26, 66, 50],  // slate blue
  [44, 36, 66, 48],   // ochre
  [292, 20, 62, 46],  // plum
  [140, 22, 58, 42],  // sage / moss
  [24, 24, 52, 40],   // clay brown
  [196, 30, 48, 38],  // petrol
  [38, 22, 78, 56],   // sand
  [258, 22, 66, 50],  // lavender grey
];
export function kitPalette(dark: boolean, muted = false): string[][] {
  return DYES.map(([h, sat, ll, ld]) => {
    const S = sat * (muted ? 0.7 : 1) * (dark ? 0.9 : 0.88), L = dark ? ld + 2 : ll + 2;
    return [0, 1, 2].map((v) => `hsl(${h} ${S.toFixed(0)}% ${(L + (v - 1) * (dark ? 3.5 : 4)).toFixed(1)}%)`);
  });
}
export function kitColors(dark: boolean, n = DYES.length) {
  return kitPalette(dark).slice(0, n).map((x) => x[1]);
}
export function typeColors(dark: boolean, n: number) {
  const P = kitPalette(dark);
  return Array.from({ length: n }, (_, t) => P[t % P.length][Math.floor(t / P.length) % 3]);
}
