import { useCallback, useEffect, useRef, useState } from "react";
import type { DefGeom, Drawable, Item, ReplayDoc } from "../types";
import { drawableFromSnapshot, xmaxOf, itemsFromPl } from "../lib/data";

/** Log-time axis shared by real replay and the commit-curve fallback. */
export interface TimeAxis { t0: number; t1: number }
export const uOf = (ax: TimeAxis, t: number) => Math.min(1, Math.max(0, Math.log(Math.max(t, ax.t0) / ax.t0) / Math.log(ax.t1 / ax.t0)));
export const tOf = (ax: TimeAxis, u: number) => ax.t0 * Math.pow(ax.t1 / ax.t0, u);
export function axisFor(times: number[], budget?: number | null): TimeAxis {
  const first = Math.max(0.001, Math.min(...times, budget ?? Infinity));
  const last = Math.max(...times, budget ?? 0, first * 2);
  return { t0: Math.max(0.001, first * 0.7), t1: last * 1.02 };
}

/** Playback clock over u in [0,1]; the whole replay takes `seconds` of wall time. */
export function useClock(seconds = 10, reduceMotion = false) {
  const [u, setU] = useState(0), [playing, setPlaying] = useState(false);
  const ref = useRef({ u: 0, playing: false }); ref.current = { u, playing };
  useEffect(() => {
    if (!playing) return;
    let id = 0, prev = performance.now();
    const tick = (now: number) => {
      const dt = (now - prev) / 1000; prev = now;
      const nu = Math.min(1, ref.current.u + dt / seconds);
      ref.current.u = nu; setU(nu);
      if (nu >= 1) { setPlaying(false); return; }
      id = requestAnimationFrame(tick);
    };
    id = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(id);
  }, [playing, seconds]);
  const toggle = useCallback(() => {
    if (reduceMotion) { setU((x) => (x >= 1 ? 0 : 1)); return; }
    setPlaying((p) => { if (!p && ref.current.u >= 1) setU(0); return !p; });
  }, [reduceMotion]);
  return { u, setU: (x: number) => { setPlaying(false); setU(x); }, playing, toggle, pause: () => setPlaying(false), play: () => { if (ref.current.u >= 1) setU(0); setPlaying(true); } };
}

const key = (kit: number, type: number, occ: number) => `${kit}:${type}:${occ}`;
function keyed(items: Item[]) {
  const occ = new Map<string, number>(), m = new Map<string, Item>();
  for (const it of items) { const b = `${it.kit}:${it.type}`; const o = occ.get(b) ?? 0; occ.set(b, o + 1); m.set(key(it.kit, it.type, o), it); }
  return m;
}
const angLerp = (a: number, b: number, p: number) => { let d = ((b - a + Math.PI) % (2 * Math.PI) + 2 * Math.PI) % (2 * Math.PI) - Math.PI; return a + d * p; };
const ease = (p: number) => 1 - Math.pow(1 - p, 3);

export interface ReplayScene { drawable: Drawable; n: number; t: number; seq: number; source: string; idx: number }

/** Precomputed per-document helpers so a frame is O(items). */
export class ReplayPlayer {
  items: Item[][]; xmax: number[]; us: number[];
  constructor(public doc: ReplayDoc, public defs: DefGeom[], public axis: TimeAxis, public tween = 0.04) {
    this.items = doc.snapshots.map((s) => itemsFromPl(s.pl));
    this.xmax = this.items.map((it) => xmaxOf(defs, it));
    this.us = doc.snapshots.map((s) => uOf(axis, s.t));
  }
  index(u: number) { let i = -1; for (let j = 0; j < this.us.length; j++) if (this.us[j] <= u + 1e-9) i = j; return i; }
  sceneAt(u: number): ReplayScene {
    const d = this.doc, i = this.index(u);
    if (i < 0) return { drawable: { L: d.L, W: d.W, defs: this.defs, items: [], xmax: 0 }, n: 0, t: tOf(this.axis, u), seq: -1, source: "", idx: -1 };
    const B = this.items[i], p = Math.min(1, (u - this.us[i]) / this.tween);
    let items = B;
    if (i > 0 && p < 1) {
      const e = ease(p), A = keyed(this.items[i - 1]), cur = keyed(B), out: Item[] = [];
      for (const [k, b] of cur) {
        const a = A.get(k);
        if (a) out.push({ ...b, x: a.x + (b.x - a.x) * e, y: a.y + (b.y - a.y) * e, th: angLerp(a.th, b.th, e) });
        else out.push({ ...b, a: e });
      }
      for (const [k, a] of A) if (!cur.has(k)) out.push({ ...a, a: 1 - e });
      items = out;
    } else if (i === 0 && p < 1) items = B.map((b) => ({ ...b, a: ease(p) }));
    const s = d.snapshots[i];
    return { drawable: { L: d.L, W: d.W, defs: this.defs, items, blocks: s.blocks?.map((b) => [b[0], b[1], b[2]]), xmax: this.xmax[i] }, n: s.n, t: tOf(this.axis, u), seq: s.seq, source: s.source, idx: i };
  }
  final(): Drawable { return drawableFromSnapshot(this.doc, this.doc.snapshots[this.doc.snapshots.length - 1], this.defs); }
}

/** Fallback (no real snapshots): n(t) from commits; kit visibility by x-rank, explicitly "not the solver's order". */
export function commitN(commits: [number, number][], t: number) {
  let n = 0; for (const [tt, nn] of commits) if (tt <= t) n = Math.max(n, nn); return n;
}
export function kitRanks(d: Drawable): Map<number, number> {
  const mn = new Map<number, number>();
  for (const it of d.items) mn.set(it.kit, Math.min(mn.get(it.kit) ?? Infinity, it.x));
  const order = [...mn.entries()].sort((a, b) => a[1] - b[1]);
  return new Map(order.map(([k], i) => [k, i]));
}
