import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Maximize, Maximize2, Minimize, Minus, Plus } from "lucide-react";
import type { Placement } from "../types";
import { bbox, centroid, pointInPoly, type BBox } from "../geometry";
import { setColor, sizeColor, sizePattern, studioColor } from "../colors";
import { niceStep } from "../exporters";

export interface ViewerProps {
  placements: Placement[]; W: number; length: number;
  colorBy: "size" | "set"; labels: boolean;
  locked?: Set<number>; selected?: Set<number>; overlap?: Set<number>; outside?: Set<number>;
  /** pairs of piece indexes that overlap; the shared area is painted red */
  overlapPairs?: [number, number][];
  /** snap/contact guides while dragging: world x (along the cloth) or y (across) */
  guides?: { x?: number; y?: number }[];
  /** pieces glide to their new positions when the placements change under the same fitKey */
  animateChanges?: boolean;
  sideTools?: React.ReactNode;
  presentation?: boolean; patterns?: boolean; highlightSize?: string;
  editable?: boolean; compact?: boolean; limitLength?: number | null; limitKind?: "user" | "auto"; live?: boolean;
  dragOffset?: [number, number] | null;
  onSelect?: (idx: number | null, additive: boolean) => void;
  onDragMove?: (dx: number, dy: number, scale: number) => void;
  onDragEnd?: (moved: boolean) => void;
  canDrag?: (idx: number) => boolean;
  onHover?: (idx: number | null) => void;
  /** piece index to flash (e.g. "go to the offending piece") */
  focusIdx?: number | null; focusKey?: number;
  className?: string; fitKey?: string | number;
  /** a long marker starts zoomed in (up to this many times the width fit) so the pieces use the height; pan to see the rest */
  fillHeight?: number;
}
interface View { s: number; tx: number; ty: number }
const TOOLBAR_HEIGHT = 42;
const RULER_T = 22, RULER_L = 44, DIM_B = 40;
const fmtM = (mm: number) => (mm / 1000).toLocaleString("vi-VN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const reduced = () => typeof matchMedia !== "undefined" && matchMedia("(prefers-reduced-motion: reduce)").matches;
const ease = (k: number) => 1 - Math.pow(1 - k, 3);
const ids = new WeakMap<object, number>(); let idCount = 0;
const idOf = (o: object | undefined | null) => { if (!o) return 0; let v = ids.get(o); if (!v) { v = ++idCount; ids.set(o, v); } return v; };
const pkey = (q: Placement) => `${q.size}|${q.piece_id}|${q.set_id}`;
/** a size/piece/set key plus its n-th occurrence, so identical pieces keep their identity between two layouts */
function keyed(pl: Placement[]) { const seen = new Map<string, number>(); return pl.map((q) => { const k = pkey(q); const n = seen.get(k) ?? 0; seen.set(k, n + 1); return k + "#" + n; }); }

export function MarkerViewer(p: ViewerProps) {
  const wrap = useRef<HTMLDivElement>(null), cv = useRef<HTMLCanvasElement>(null);
  const baseCv = useRef<HTMLCanvasElement | null>(null); const baseKey = useRef("");
  const view = useRef<View>({ s: 0.1, tx: 0, ty: 0 });
  const size = useRef({ w: 300, h: 200, dpr: 1 });
  const raf = useRef(0); const fitted = useRef<string | number | undefined>(undefined);
  const props = useRef(p); props.current = p;
  const [hover, setHover] = useState<number | null>(null); const hoverRef = useRef<number | null>(null); const tipRef = useRef<HTMLDivElement>(null);
  const boxes = useMemo<BBox[]>(() => p.placements.map((q) => bbox(q.vertices)), [p.placements]);
  const boxesRef = useRef(boxes); boxesRef.current = boxes;
  const pts = useRef(new Map<number, { x: number; y: number }>());
  const drag = useRef<null | { kind: "pan" | "piece"; x: number; y: number; vx: number; vy: number; idx: number; moved: boolean; hist: { t: number; x: number; y: number }[] }>(null);
  const pinch = useRef<null | { d: number; cx: number; cy: number; s: number; tx: number; ty: number }>(null);
  const hatch = useRef<CanvasPattern | null>(null); const userMoved = useRef(false);
  const pats = useRef<Record<string, CanvasPattern | null>>({}); const anim = useRef(0); const inertia = useRef(0); const zoomT = useRef<null | { s: number; mx: number; my: number }>(null);
  const [full, setFull] = useState(false);
  // piece animation (settling in, gliding between layouts)
  const pa = useRef<null | { t0: number; dur: number; kind: "appear" | "glide"; from?: Map<string, [number, number]>; keys: string[] }>(null);
  const prevLayout = useRef<{ keys: string[]; first: [number, number][]; rot: (number | undefined)[]; fit: string | number | undefined } | null>(null);
  const flash = useRef<{ idx: number; t0: number } | null>(null);

  const fit = useCallback(() => {
    const { w, h } = size.current; const q = props.current;
    const L = Math.max(q.length, q.limitLength ?? 0, 100);
    const aw = w - RULER_L - 16, ah = h - RULER_T - 12 - (q.presentation ? 0 : DIM_B);
    const sw = aw / L; const s = Math.max(1e-4, Math.min(q.fillHeight ? Math.min(sw * q.fillHeight, ah / q.W) : sw, ah / q.W));
    view.current = { s, tx: RULER_L + 4 + (q.presentation ? (aw - L * s) / 2 : 0), ty: RULER_T + 4 + (ah - q.W * s) / 2 };
  }, []);

  const patternFor = (ctx: CanvasRenderingContext2D, size: string) => {
    const kind = sizePattern(size); if (kind === "none") return null;
    if (pats.current[kind] === undefined) {
      const pc = document.createElement("canvas"); pc.width = pc.height = 8; const g = pc.getContext("2d")!;
      g.strokeStyle = "rgba(15,26,34,.55)"; g.fillStyle = "rgba(15,26,34,.6)"; g.lineWidth = 1;
      if (kind === "lines") { g.beginPath(); g.moveTo(0, 2.5); g.lineTo(8, 2.5); g.moveTo(0, 6.5); g.lineTo(8, 6.5); g.stroke(); }
      else if (kind === "dots") { g.beginPath(); g.arc(2, 2, 1.1, 0, 7); g.arc(6, 6, 1.1, 0, 7); g.fill(); }
      else { g.beginPath(); g.moveTo(0.5, 0); g.lineTo(0.5, 8); g.moveTo(0, 0.5); g.lineTo(8, 0.5); g.stroke(); }
      pats.current[kind] = ctx.createPattern(pc, "repeat");
    }
    return pats.current[kind];
  };

  /** per-piece animation offset (world mm) and opacity at time `now` */
  const animFor = (i: number, now: number): { ox: number; oy: number; a: number } => {
    const a = pa.current; if (!a) return { ox: 0, oy: 0, a: 1 };
    const k = Math.min(1, (now - a.t0) / a.dur);
    if (a.kind === "appear") { const x = boxesRef.current[i] ? boxesRef.current[i].x0 / Math.max(1, props.current.length) : 0; const kk = Math.max(0, Math.min(1, k * 1.6 - x * 0.6)); return { ox: 0, oy: 0, a: ease(kk) }; }
    const f = a.from?.get(a.keys[i]); if (!f) return { ox: 0, oy: 0, a: ease(k) };
    const e = 1 - ease(k); return { ox: f[0] * e, oy: f[1] * e, a: 1 };
  };

  const pathOf = (ctx: CanvasRenderingContext2D, v: [number, number][], sx: (x: number) => number, sy: (y: number) => number, ox: number, oy: number) => {
    ctx.beginPath(); for (let k = 0; k < v.length; k++) { const X = sx(v[k][0] + ox), Y = sy(v[k][1] + oy); if (k) ctx.lineTo(X, Y); else ctx.moveTo(X, Y); } ctx.closePath();
  };

  /** the expensive static layer: cloth, pieces (except those being dragged), labels, limit lines, rulers */
  const drawBase = (ctx: CanvasRenderingContext2D, now: number) => {
    const q = props.current; const { w, h, dpr } = size.current; const { s, tx, ty } = view.current;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, w, h);
    const background = q.presentation ? "#f7f9fc" : "#eef0f2";
    ctx.fillStyle = background; ctx.fillRect(0, 0, w, h);
    const sx = (x: number) => tx + x * s, sy = (y: number) => ty + (q.W - y) * s;
    const L = Math.max(q.length, 1);
    ctx.fillStyle = "#fff"; ctx.fillRect(sx(0), sy(q.W), L * s, q.W * s);
    const vx0 = (RULER_L - tx) / s, vx1 = (w - tx) / s, vy0 = q.W - (h - ty) / s, vy1 = q.W - (RULER_T - ty) / s;
    if (!hatch.current) {
      const pc = document.createElement("canvas"); pc.width = pc.height = 8; const g = pc.getContext("2d")!;
      g.strokeStyle = "rgba(20,30,40,.55)"; g.lineWidth = 1.2; g.beginPath(); g.moveTo(-1, 9); g.lineTo(9, -1); g.moveTo(-1, 5); g.lineTo(5, -1); g.moveTo(3, 9); g.lineTo(9, 3); g.stroke();
      hatch.current = ctx.createPattern(pc, "repeat");
    }
    const bxs = boxesRef.current; const off = q.dragOffset; const sel = q.selected; const moving = (i: number) => !!(off && sel && sel.has(i));
    ctx.lineJoin = "round"; const live = !!pa.current;
    for (let i = 0; i < q.placements.length; i++) {
      if (moving(i)) continue;
      const pl = q.placements[i]; const b = bxs[i]; const an = live ? animFor(i, now) : { ox: 0, oy: 0, a: 1 }; const ox = an.ox, oy = an.oy;
      if (b.x1 + ox < vx0 || b.x0 + ox > vx1 || b.y1 + oy < vy0 || b.y0 + oy > vy1) continue;
      pathOf(ctx, pl.vertices, sx, sy, ox, oy);
      const col = q.colorBy === "set" ? setColor(pl.set_id) : q.sideTools ? studioColor(pl.size) : sizeColor(pl.size);
      const muted = q.highlightSize && q.highlightSize !== pl.size;
      ctx.globalAlpha = an.a * (muted ? 0.14 : q.sideTools ? 1 : q.presentation ? 0.74 : 0.55); ctx.fillStyle = col; ctx.fill();
      ctx.globalAlpha = an.a;
      if (!muted && q.colorBy === "size" && (!q.presentation || q.patterns)) { const pt = patternFor(ctx, pl.size); if (pt) { ctx.fillStyle = pt; ctx.fill(); } }
      if (q.locked?.has(i) && hatch.current) { ctx.fillStyle = hatch.current; ctx.fill(); }
      ctx.lineWidth = q.presentation ? 0.85 : 1;
      ctx.strokeStyle = muted ? "#d7dee8" : q.sideTools ? "#39485e" : q.presentation ? "#25385b88" : "#25303b"; ctx.stroke(); ctx.globalAlpha = 1;
    }
    ctx.textAlign = "center"; ctx.textBaseline = "middle";
    for (let i = 0; i < q.placements.length; i++) {
      if (moving(i)) continue;
      const b = bxs[i]; const bw = (b.x1 - b.x0) * s, bh = (b.y1 - b.y0) * s;
      if (bw < 26 || bh < 12) continue;
      const an = live ? animFor(i, now) : { ox: 0, oy: 0, a: 1 }; const ox = an.ox, oy = an.oy;
      if (b.x1 + ox < vx0 || b.x0 + ox > vx1 || b.y1 + oy < vy0 || b.y0 + oy > vy1) continue;
      ctx.globalAlpha = an.a;
      const pl = q.placements[i]; const c = centroid(pl.vertices); const cx = sx(c[0] + ox), cy = sy(c[1] + oy);
      if (q.presentation) {
        if (!q.labels || bw < 66 || bh < 32 || (q.highlightSize && q.highlightSize !== pl.size)) { ctx.globalAlpha = 1; continue; }
        const label = pl.size + "  ·  " + pl.piece_id;
        ctx.font = "600 " + (bh > 65 ? 14 : 12) + "px 'Inter Variable', system-ui, sans-serif";
        const half = ctx.measureText(label).width / 2 + 5;
        if (half * 2 > bw || ![-half, 0, half].every((dx) => [-10, 10].every((dy) => pointInPoly(c[0] + dx / s, c[1] + dy / s, pl.vertices)))) { ctx.globalAlpha = 1; continue; }
        if (q.patterns) { ctx.fillStyle = "#ffffffdf"; ctx.fillRect(cx - half, cy - 10, half * 2, 20); }
        ctx.fillStyle = "#102341"; ctx.fillText(label, cx, cy); ctx.globalAlpha = 1; continue;
      }
      const L2 = Math.min(bw * 0.4, Math.max(34, Math.min(bw, bh) * 0.35)); const dirR = (pl.rotation ?? 0) === 0;
      ctx.strokeStyle = "#111"; ctx.fillStyle = "#111"; ctx.lineWidth = 1.2;
      const ay = cy + (q.labels && bh > 30 ? 8 : 0);
      ctx.beginPath(); ctx.moveTo(cx - L2 / 2, ay); ctx.lineTo(cx + L2 / 2, ay); ctx.stroke();
      const hx = dirR ? cx + L2 / 2 : cx - L2 / 2, d = dirR ? -1 : 1;
      ctx.beginPath(); ctx.moveTo(hx, ay); ctx.lineTo(hx + d * 5, ay - 3); ctx.lineTo(hx + d * 5, ay + 3); ctx.closePath(); ctx.fill();
      if (q.labels && bh > 34 && bw > 52) {
        const cand = bw > 150 ? [`${pl.size} · ${pl.piece_id} · bộ ${pl.set_id}`, pl.piece_id] : [pl.piece_id]; let txt = ""; let fs = 10;
        const maxFs = Math.min(17, bh / 3.2);
        for (const cd of cand) { ctx.font = "700 10px 'Inter Variable', system-ui, sans-serif"; const f = Math.min(maxFs, (bw * 0.88 / ctx.measureText(cd).width) * 10); if (f >= (cd === pl.piece_id ? 8 : 10)) { txt = cd; fs = f; break; } }
        if (txt) {
          ctx.font = `700 ${fs.toFixed(1)}px 'Inter Variable', system-ui, sans-serif`;
          ctx.lineWidth = 3; ctx.strokeStyle = "rgba(255,255,255,.85)"; ctx.strokeText(txt, cx, cy - 4);
          ctx.fillStyle = "#0e151b"; ctx.fillText(txt, cx, cy - 4);
        }
      }
      ctx.globalAlpha = 1;
    }
    // padlocks: the lock state is visible at a glance
    if (q.locked && q.locked.size) {
      for (const i of q.locked) {
        const b = bxs[i]; if (!b || moving(i)) continue; const bw = (b.x1 - b.x0) * s; if (bw < 16) continue;
        if (b.x1 < vx0 || b.x0 > vx1 || b.y1 < vy0 || b.y0 > vy1) continue;
        const X = sx(b.x0) + 4, Y = sy(b.y1) + 4, u = Math.min(1.25, Math.max(0.8, bw / 70));
        ctx.save(); ctx.translate(X, Y); ctx.scale(u, u);
        ctx.fillStyle = "#0f1a22"; ctx.strokeStyle = "#0f1a22"; ctx.lineWidth = 1.6;
        ctx.beginPath(); ctx.arc(6, 5, 3.6, Math.PI, 0); ctx.stroke(); ctx.fillRect(1.5, 5.5, 9, 7); ctx.fillStyle = "#fff"; ctx.fillRect(5.2, 7.6, 1.6, 3); ctx.restore();
      }
    }
    ctx.lineWidth = q.presentation ? 1 : 1.5; ctx.strokeStyle = q.presentation ? "#9daabb" : "#16202a"; ctx.strokeRect(sx(0), sy(q.W), L * s, q.W * s);
    const yb = sy(0) + 16;
    const dim = (x0: number, x1: number, y: number, label: string, col: string) => {
      ctx.strokeStyle = col; ctx.lineWidth = 1.3; ctx.setLineDash([]);
      ctx.beginPath(); ctx.moveTo(x0, y); ctx.lineTo(x1, y); ctx.moveTo(x0, y - 5); ctx.lineTo(x0, y + 5); ctx.moveTo(x1, y - 5); ctx.lineTo(x1, y + 5); ctx.stroke();
      ctx.font = "600 12px 'Inter Variable', system-ui, sans-serif"; ctx.textBaseline = "middle"; ctx.textAlign = "center";
      const tw = ctx.measureText(label).width; const cxm = Math.max(RULER_L + tw / 2 + 6, Math.min((x0 + x1) / 2, w - tw / 2 - 6));
      ctx.fillStyle = background; ctx.fillRect(cxm - tw / 2 - 3, y - 8, tw + 6, 16); ctx.fillStyle = col; ctx.fillText(label, cxm, y);
    };
    if (!q.presentation) dim(sx(0), sx(L), yb, `Sơ đồ dài ${fmtM(L)} m`, "#16202a");
    if (q.limitLength && q.limitLength > 0) {
      const T = q.limitLength; const fits = L <= T + 0.5; const col = fits ? "#1b6f47" : "#b3261e";
      if (fits && T > L) { ctx.fillStyle = "rgba(27,111,71,.10)"; ctx.fillRect(sx(L), sy(q.W), (T - L) * s, q.W * s); }
      ctx.setLineDash([7, 4]); ctx.lineWidth = 2; ctx.strokeStyle = col; ctx.beginPath(); ctx.moveTo(sx(T), sy(q.W) - 8); ctx.lineTo(sx(T), sy(0) + 8); ctx.stroke(); ctx.setLineDash([]);
      const longT = `Bàn cắt ${fmtM(T)} m${q.limitKind === "user" ? " (bạn nhập)" : " (đề xuất)"}` + (fits ? ` · còn dư ${fmtM(T - L)} m, sơ đồ vừa bàn` : ` · vượt ${fmtM(L - T)} m, KHÔNG vừa`);
      const shortT = `Bàn cắt ${fmtM(T)} m` + (fits ? ` · dư ${fmtM(T - L)} m` : ` · vượt ${fmtM(L - T)} m`);
      ctx.font = "600 12px 'Inter Variable', system-ui, sans-serif";   // same font as dim(): pick the text that fits between the two ends
      const room = Math.max(0, Math.min(w, sx(T)) - Math.max(RULER_L, sx(0))) - 24;
      dim(sx(0), sx(T), yb + 22, ctx.measureText(longT).width < room ? longT : shortT, col);
    }
    ctx.fillStyle = "#f8f9fa"; ctx.fillRect(0, 0, w, RULER_T); ctx.fillRect(0, 0, RULER_L, h);
    ctx.strokeStyle = "#b9c0c7"; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(0, RULER_T + 0.5); ctx.lineTo(w, RULER_T + 0.5); ctx.moveTo(RULER_L + 0.5, 0); ctx.lineTo(RULER_L + 0.5, h); ctx.stroke();
    ctx.fillStyle = "#3a4651"; ctx.font = "10.5px 'JetBrains Mono Variable', monospace"; ctx.textBaseline = "middle";
    const stepX = niceStep(Math.max(1, 90 / s), 1); ctx.textAlign = "left";
    for (let x = Math.ceil(Math.max(0, vx0) / stepX) * stepX; x <= vx1 && x <= L + stepX; x += stepX) {
      const X = sx(x); if (X < RULER_L) continue;
      ctx.beginPath(); ctx.moveTo(X + 0.5, RULER_T - 6); ctx.lineTo(X + 0.5, RULER_T); ctx.stroke(); ctx.fillText(String(Math.round(x)), X + 3, RULER_T / 2 - 1);
    }
    const stepY = niceStep(Math.max(1, 46 / s), 1); ctx.textAlign = "right";
    for (let y = 0; y <= q.W + 1e-6; y += stepY) {
      const Y = sy(y); if (Y < RULER_T || Y > h) continue;
      ctx.beginPath(); ctx.moveTo(RULER_L - 6, Y + 0.5); ctx.lineTo(RULER_L, Y + 0.5); ctx.stroke(); ctx.fillText(String(Math.round(y)), RULER_L - 8, Y);
    }
    ctx.textAlign = "center"; ctx.fillStyle = "#5d6874"; ctx.fillText("mm", RULER_L / 2, RULER_T / 2);
  };

  /** cheap dynamic layer drawn over the cached base: dragged pieces, red conflicts, hover, selection, guides */
  const drawOverlay = (ctx: CanvasRenderingContext2D, now: number) => {
    const q = props.current; const { w, dpr } = size.current; const { s, tx, ty } = view.current; void w;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const sx = (x: number) => tx + x * s, sy = (y: number) => ty + (q.W - y) * s;
    const off = q.dragOffset; const sel = q.selected; const pl = q.placements; ctx.lineJoin = "round";
    ctx.save(); ctx.beginPath(); ctx.rect(RULER_L, RULER_T, size.current.w - RULER_L, size.current.h - RULER_T); ctx.clip();
    const an = (i: number) => (pa.current ? animFor(i, now) : { ox: 0, oy: 0, a: 1 });
    // conflicts
    const bad = new Set<number>(); q.overlap?.forEach((i) => bad.add(i)); q.outside?.forEach((i) => bad.add(i));
    for (const i of bad) {
      if (!pl[i]) continue; const mv = !!(off && sel?.has(i)); const a = an(i);
      pathOf(ctx, pl[i].vertices, sx, sy, mv ? off![0] : a.ox, mv ? off![1] : a.oy);
      ctx.fillStyle = "rgba(214,69,69,.5)"; ctx.fill(); ctx.lineWidth = 1.8; ctx.strokeStyle = "#8b1111"; ctx.stroke();
    }
    if (q.overlapPairs?.length) {
      for (const [i, j] of q.overlapPairs) {
        if (!pl[i] || !pl[j]) continue; const oi = off && sel?.has(i) ? off : null, oj = off && sel?.has(j) ? off : null;
        ctx.save(); pathOf(ctx, pl[i].vertices, sx, sy, oi ? oi[0] : 0, oi ? oi[1] : 0); ctx.clip();
        pathOf(ctx, pl[j].vertices, sx, sy, oj ? oj[0] : 0, oj ? oj[1] : 0); ctx.fillStyle = "rgba(190,20,20,.85)"; ctx.fill(); ctx.restore();
      }
    }
    // dragged pieces (not in the base layer)
    if (off && sel) {
      for (const i of sel) {
        if (!pl[i]) continue; const b = boxesRef.current[i];
        ctx.setLineDash([4, 3]); pathOf(ctx, pl[i].vertices, sx, sy, 0, 0); ctx.lineWidth = 1; ctx.strokeStyle = "rgba(11,92,173,.55)"; ctx.stroke(); ctx.setLineDash([]);
        void b; pathOf(ctx, pl[i].vertices, sx, sy, off[0], off[1]);
        if (!bad.has(i)) { ctx.globalAlpha = 0.8; ctx.fillStyle = q.colorBy === "set" ? setColor(pl[i].set_id) : sizeColor(pl[i].size); ctx.fill(); ctx.globalAlpha = 1; }
        ctx.lineWidth = 1.4; ctx.strokeStyle = "#25303b"; ctx.stroke();
      }
    }
    // hover
    const hv = hoverRef.current;
    if (hv !== null && pl[hv] && !(off && sel?.has(hv))) { const a = an(hv); pathOf(ctx, pl[hv].vertices, sx, sy, a.ox, a.oy); ctx.fillStyle = "rgba(255,255,255,.35)"; ctx.fill(); ctx.lineWidth = 2; ctx.strokeStyle = "#0b5cad"; ctx.stroke(); }
    // selection outline
    if (sel) for (const i of sel) { if (!pl[i]) continue; pathOf(ctx, pl[i].vertices, sx, sy, off?.[0] || 0, off?.[1] || 0); ctx.lineWidth = 2.6; ctx.strokeStyle = "#0b5cad"; ctx.stroke(); }
    // flash on "go to piece"
    const f = flash.current;
    if (f && pl[f.idx]) { const k = (now - f.t0) / 1800; if (k < 1) { const pulse = 0.5 + 0.5 * Math.sin(k * Math.PI * 7); pathOf(ctx, pl[f.idx].vertices, sx, sy, 0, 0); ctx.lineWidth = 3 + 3 * pulse; ctx.strokeStyle = `rgba(214,69,69,${0.9 - k * 0.6})`; ctx.stroke(); } else flash.current = null; }
    // snap guides
    if (q.guides?.length) {
      ctx.setLineDash([5, 4]); ctx.lineWidth = 1.2; ctx.strokeStyle = "#d4469c";
      for (const g of q.guides) { ctx.beginPath(); if (g.x !== undefined) { ctx.moveTo(sx(g.x) + 0.5, RULER_T); ctx.lineTo(sx(g.x) + 0.5, size.current.h); } if (g.y !== undefined) { ctx.moveTo(RULER_L, sy(g.y) + 0.5); ctx.lineTo(size.current.w, sy(g.y) + 0.5); } ctx.stroke(); }
      ctx.setLineDash([]);
    }
    ctx.restore();
  };

  const draw = useCallback(() => {
    raf.current = 0;
    const c = cv.current; if (!c) return; const ctx = c.getContext("2d"); if (!ctx) return;
    const t0 = performance.now(); const q = props.current; const { w, h, dpr } = size.current; const v = view.current;
    if (!baseCv.current) baseCv.current = document.createElement("canvas");
    const b = baseCv.current; if (b.width !== c.width || b.height !== c.height) { b.width = c.width; b.height = c.height; baseKey.current = ""; }
    const a = pa.current; let animating = false;
    if (a) { if (t0 - a.t0 >= a.dur) pa.current = null; else animating = true; }
    const off = q.dragOffset; const mv = off && q.selected ? [...q.selected].sort().join(",") : "";
    const key = [v.s.toFixed(5), v.tx.toFixed(1), v.ty.toFixed(1), w, h, dpr, idOf(q.placements), idOf(q.locked), q.colorBy, q.labels, q.highlightSize, q.patterns, q.presentation, !!q.sideTools, q.limitLength, q.limitKind, q.W, q.length, mv].join("|");
    if (animating || baseKey.current !== key) { drawBase(b.getContext("2d")!, t0); baseKey.current = animating ? "" : key; }
    ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.clearRect(0, 0, c.width, c.height); ctx.drawImage(b, 0, 0);
    drawOverlay(ctx, t0);
    const ms = performance.now() - t0; const st = (window as unknown as { __vms?: number[] }).__vms; if (st) st.push(ms);
    if (animating || flash.current) raf.current = requestAnimationFrame(draw);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const schedule = useCallback(() => { if (!raf.current) raf.current = requestAnimationFrame(draw); }, [draw]);

  useEffect(() => {
    const c = cv.current!; const el = c.parentElement!;
    const ro = new ResizeObserver(() => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      size.current = { w: Math.max(100, el.clientWidth), h: Math.max(80, el.clientHeight - (props.current.presentation && !props.current.sideTools ? TOOLBAR_HEIGHT : 0)), dpr };
      c.width = Math.round(size.current.w * dpr); c.height = Math.round(size.current.h * dpr);
      c.style.width = size.current.w + "px"; c.style.height = size.current.h + "px";
      if (fitted.current === undefined || !userMoved.current) { fitted.current = props.current.fitKey ?? "init"; fit(); }
      schedule();
    });
    ro.observe(el);
    const onWheel = (e: WheelEvent) => {
      const q = props.current; if (q.compact && !(e.ctrlKey || e.metaKey)) return;
      e.preventDefault(); const r = c.getBoundingClientRect(); const mx = e.clientX - r.left, my = e.clientY - r.top;
      const f = Math.exp(-e.deltaY * (e.ctrlKey ? 0.01 : 0.0016)); zoomTo(mx, my, (zoomT.current?.s ?? view.current.s) * f);
    };
    c.addEventListener("wheel", onWheel, { passive: false });
    return () => { ro.disconnect(); c.removeEventListener("wheel", onWheel); if (raf.current) { cancelAnimationFrame(raf.current); raf.current = 0; } cancelAnimationFrame(anim.current); cancelAnimationFrame(inertia.current); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  /** smooth (exponentially eased) zoom towards a target scale around a screen point */
  function zoomTo(mx: number, my: number, target: number) {
    const ts = Math.min(40, Math.max(0.005, target)); zoomT.current = { s: ts, mx, my }; cancelAnimationFrame(anim.current); cancelAnimationFrame(inertia.current); userMoved.current = true;
    if (reduced()) { applyZoom(ts, mx, my); zoomT.current = null; return; }
    const tick = () => {
      const z = zoomT.current; if (!z) return; const v = view.current; const ns = Math.abs(z.s - v.s) / z.s < 0.002 ? z.s : v.s + (z.s - v.s) * 0.28;
      applyZoom(ns, z.mx, z.my); if (ns === z.s) zoomT.current = null; else anim.current = requestAnimationFrame(tick);
    };
    anim.current = requestAnimationFrame(tick);
  }
  function applyZoom(ns: number, mx: number, my: number) { const v = view.current; const k = ns / v.s; view.current = { s: ns, tx: mx - (mx - v.tx) * k, ty: my - (my - v.ty) * k }; schedule(); }
  function animateTo(t: View) {
    cancelAnimationFrame(anim.current); cancelAnimationFrame(inertia.current); zoomT.current = null; const a = { ...view.current }; const t0 = performance.now(); userMoved.current = true;
    if (reduced()) { view.current = t; schedule(); return; }
    const step = (now: number) => {
      const k = Math.min(1, (now - t0) / 260), e = 1 - Math.pow(1 - k, 3);
      view.current = { s: a.s * Math.pow(t.s / a.s, e), tx: a.tx + (t.tx - a.tx) * e, ty: a.ty + (t.ty - a.ty) * e }; draw();
      if (k < 1) anim.current = requestAnimationFrame(step);
    };
    anim.current = requestAnimationFrame(step);
  }
  function zoomSmooth(mx: number, my: number, f: number) { zoomTo(mx, my, (zoomT.current?.s ?? view.current.s) * f); }
  function refit() { const keep = view.current; fit(); const t = view.current; view.current = keep; userMoved.current = false; animateTo(t); userMoved.current = false; }
  const toggleFull = () => { const el = wrap.current; if (!el) return; if (document.fullscreenElement) void document.exitFullscreen(); else void el.requestFullscreen?.(); };
  useEffect(() => {
    const h = () => { setFull(document.fullscreenElement === wrap.current); setTimeout(() => { userMoved.current = false; fit(); schedule(); }, 60); };
    document.addEventListener("fullscreenchange", h); return () => document.removeEventListener("fullscreenchange", h);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  const onKey = (e: React.KeyboardEvent) => {
    const { w, h } = size.current; const v = view.current;
    if (e.key === "+" || e.key === "=") { zoomSmooth(w / 2, h / 2, 1.4); e.preventDefault(); }
    else if (e.key === "-" || e.key === "_") { zoomSmooth(w / 2, h / 2, 1 / 1.4); e.preventDefault(); }
    else if (e.key === "0") { refit(); e.preventDefault(); }
    else if (e.key === "f" || e.key === "F") { toggleFull(); e.preventDefault(); }
    else if (e.key.startsWith("Arrow") && !p.editable && !p.presentation) { const d = 80; animateTo({ ...v, tx: v.tx + (e.key === "ArrowLeft" ? d : e.key === "ArrowRight" ? -d : 0), ty: v.ty + (e.key === "ArrowUp" ? d : e.key === "ArrowDown" ? -d : 0) }); e.preventDefault(); }
  };

  // placements changed: settle in on a new marker, glide on the same one
  useEffect(() => {
    const keys = keyed(p.placements); const first = p.placements.map((q) => q.vertices[0] as [number, number]); const rot = p.placements.map((q) => q.rotation);
    const prev = prevLayout.current; const fk = p.fitKey ?? "init";
    if (!reduced() && p.placements.length) {
      if (!prev || prev.fit !== fk) pa.current = { t0: performance.now(), dur: 520, kind: "appear", keys };
      else if (p.animateChanges && !p.dragOffset) {
        const pm = new Map<string, [number, number]>(); prev.keys.forEach((k, i) => pm.set(k, prev.first[i])); const from = new Map<string, [number, number]>(); let any = false;
        keys.forEach((k, i) => { const o = pm.get(k); if (o && (Math.abs(o[0] - first[i][0]) > 0.5 || Math.abs(o[1] - first[i][1]) > 0.5) && prev.rot[prev.keys.indexOf(k)] === rot[i]) { from.set(k, [o[0] - first[i][0], o[1] - first[i][1]]); any = true; } });
        if (any) pa.current = { t0: performance.now(), dur: 650, kind: "glide", from, keys };
      }
    }
    prevLayout.current = { keys, first, rot, fit: fk };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [p.placements]);
  useEffect(() => { if (p.focusIdx != null && p.placements[p.focusIdx]) { flash.current = { idx: p.focusIdx, t0: performance.now() }; const b = boxesRef.current[p.focusIdx]; const { w, h } = size.current; const v = view.current; const cx = v.tx + ((b.x0 + b.x1) / 2) * v.s, cy = v.ty + (p.W - (b.y0 + b.y1) / 2) * v.s; if (cx < RULER_L || cx > w || cy < RULER_T || cy > h) animateTo({ ...v, tx: v.tx + w / 2 - cx, ty: v.ty + h / 2 - cy }); schedule(); }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [p.focusKey]);
  const lastLen = useRef(p.length);
  useEffect(() => { if (!userMoved.current && lastLen.current !== p.length && Math.abs(lastLen.current - p.length) > 50) { lastLen.current = p.length; fit(); } if (fitted.current !== undefined && fitted.current !== (p.fitKey ?? "init")) { fitted.current = p.fitKey ?? "init"; userMoved.current = false; fit(); } schedule(); });

  const worldAt = (mx: number, my: number): [number, number] => { const v = view.current; return [(mx - v.tx) / v.s, p.W - (my - v.ty) / v.s]; };
  const hit = (mx: number, my: number): number => {
    const [wx, wy] = worldAt(mx, my); const off = p.dragOffset; const sel = p.selected;
    for (let i = p.placements.length - 1; i >= 0; i--) {
      const o = off && sel?.has(i) ? off : null; const ox = o ? o[0] : 0, oy = o ? o[1] : 0; const b = boxes[i];
      if (wx < b.x0 + ox || wx > b.x1 + ox || wy < b.y0 + oy || wy > b.y1 + oy) continue;
      if (pointInPoly(wx - ox, wy - oy, p.placements[i].vertices)) return i;
    }
    return -1;
  };
  const pos = (e: React.PointerEvent) => { const r = cv.current!.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top] as const; };
  const setHoverIdx = (i: number | null) => { if (hoverRef.current === i) return; hoverRef.current = i; p.onHover?.(i); setHover(i); schedule(); };

  const onDown = (e: React.PointerEvent) => {
    const [mx, my] = pos(e); (e.target as HTMLElement).setPointerCapture(e.pointerId); pts.current.set(e.pointerId, { x: mx, y: my });
    cancelAnimationFrame(inertia.current); cancelAnimationFrame(anim.current); zoomT.current = null; wrap.current?.focus({ preventScroll: true });
    if (pts.current.size === 2) { // two fingers: pinch and pan
      const [a, b] = [...pts.current.values()]; const v = view.current; drag.current = null;
      pinch.current = { d: Math.hypot(a.x - b.x, a.y - b.y) || 1, cx: (a.x + b.x) / 2, cy: (a.y + b.y) / 2, s: v.s, tx: v.tx, ty: v.ty }; return;
    }
    if (e.button === 1 || e.button === 2 || e.altKey || !p.editable) {
      drag.current = { kind: "pan", x: mx, y: my, vx: view.current.tx, vy: view.current.ty, idx: -1, moved: false, hist: [{ t: e.timeStamp, x: mx, y: my }] }; return;
    }
    const i = hit(mx, my);
    if (i < 0) { if (!(e.shiftKey || e.ctrlKey || e.metaKey)) p.onSelect?.(null, false); drag.current = { kind: "pan", x: mx, y: my, vx: view.current.tx, vy: view.current.ty, idx: -1, moved: false, hist: [{ t: e.timeStamp, x: mx, y: my }] }; return; }
    const additive = e.shiftKey || e.ctrlKey || e.metaKey;
    if (additive || !p.selected?.has(i)) p.onSelect?.(i, additive);
    if (additive) { drag.current = null; return; }
    if (p.canDrag && !p.canDrag(i)) { drag.current = null; return; }
    drag.current = { kind: "piece", x: mx, y: my, vx: 0, vy: 0, idx: i, moved: false, hist: [] };
  };
  const onMove = (e: React.PointerEvent) => {
    const [mx, my] = pos(e);
    if (pts.current.has(e.pointerId)) pts.current.set(e.pointerId, { x: mx, y: my });
    if (pinch.current && pts.current.size >= 2) {
      const [a, b] = [...pts.current.values()]; const pc = pinch.current; const d = Math.hypot(a.x - b.x, a.y - b.y) || 1; const cx = (a.x + b.x) / 2, cy = (a.y + b.y) / 2;
      const ns = Math.min(40, Math.max(0.005, pc.s * d / pc.d)); const k = ns / pc.s;
      view.current = { s: ns, tx: cx - (pc.cx - pc.tx) * k, ty: cy - (pc.cy - pc.ty) * k }; userMoved.current = true; schedule(); return;
    }
    const d = drag.current;
    if (!d) { if (e.buttons === 0) { const i = hit(mx, my); setHoverIdx(i < 0 ? null : i); const t = tipRef.current; if (t) { t.style.transform = `translate(${Math.min(mx + 14, size.current.w - 190)}px, ${Math.min(my + 14, size.current.h - 100)}px)`; } } return; }
    if (d.kind === "pan") { view.current = { ...view.current, tx: d.vx + (mx - d.x), ty: d.vy + (my - d.y) }; d.moved = true; userMoved.current = true; d.hist.push({ t: e.timeStamp, x: mx, y: my }); if (d.hist.length > 6) d.hist.shift(); schedule(); return; }
    const dx = (mx - d.x) / view.current.s, dy = -(my - d.y) / view.current.s;
    if (!d.moved && Math.hypot(mx - d.x, my - d.y) < 3) return;
    d.moved = true; setHoverIdx(null); p.onDragMove?.(dx, dy, view.current.s);
  };
  const onUp = (e: React.PointerEvent) => {
    pts.current.delete(e.pointerId); if (pts.current.size < 2) pinch.current = null;
    const d = drag.current; drag.current = null; if (!d) return;
    if (d.kind === "piece") { p.onDragEnd?.(d.moved); return; }
    if (d.moved && d.hist.length >= 2 && !reduced()) { // kinetic pan
      const a = d.hist[0], b = d.hist[d.hist.length - 1]; const dt = Math.max(1, b.t - a.t); let vx = (b.x - a.x) / dt * 16, vy = (b.y - a.y) / dt * 16;
      if (Math.hypot(vx, vy) > 1.5) {
        const tick = () => { vx *= 0.93; vy *= 0.93; view.current = { ...view.current, tx: view.current.tx + vx, ty: view.current.ty + vy }; draw(); if (Math.hypot(vx, vy) > 0.3) inertia.current = requestAnimationFrame(tick); };
        inertia.current = requestAnimationFrame(tick);
      }
    }
  };

  const hp = hover !== null ? p.placements[hover] : null;
  return (
    <div ref={wrap} tabIndex={0} onKeyDown={onKey} aria-label="Hình sơ đồ. Phím + và - để phóng thu, 0 để vừa khung, F để toàn màn hình, phím mũi tên để di chuyển" className={"relative overflow-hidden bg-[#eef0f2] border border-line focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent " + (p.className || "") + (full ? " !h-screen" : "")}>
      <div className={p.sideTools ? "drawing-surface" : "absolute inset-0"}>
        <canvas ref={cv} className={"block touch-none " + (p.editable ? "cursor-default" : "cursor-grab")} onPointerDown={onDown} onPointerMove={onMove} onPointerUp={onUp} onPointerCancel={onUp} onPointerLeave={() => setHoverIdx(null)} onContextMenu={(e) => e.preventDefault()} onDoubleClick={refit} />
      </div>
      <div className={p.sideTools ? "drawing-tools" : p.presentation ? "canvas-tools absolute inset-x-0 bottom-0" : "absolute right-2 top-[28px] flex gap-1 " + (p.live ? "hidden" : "")} style={p.presentation && !p.sideTools ? { height: TOOLBAR_HEIGHT } : undefined}>
        {p.sideTools}
        {p.presentation && !p.sideTools && <span>{fmtM(p.length)} × {fmtM(p.W)} m</span>}
        <button className="vbtn" title="Phóng to (+)" aria-label="Phóng to" onClick={() => zoomSmooth(size.current.w / 2, size.current.h / 2, 1.5)}><Plus size={15} /></button>
        <button className="vbtn" title="Thu nhỏ (-)" aria-label="Thu nhỏ" onClick={() => zoomSmooth(size.current.w / 2, size.current.h / 2, 1 / 1.5)}><Minus size={15} /></button>
        <button className="vbtn" title="Vừa khung (0, hoặc nhấp đúp vào hình)" aria-label="Vừa khung" onClick={refit}><Maximize2 size={14} /></button>
        <button className="vbtn" title={full ? "Thoát toàn màn hình (Esc)" : "Toàn màn hình (F)"} aria-label="Toàn màn hình" onClick={toggleFull}>{full ? <Minimize size={14} /> : <Maximize size={14} />}</button>
      </div>
      {p.compact && !p.live && !p.presentation && <div className="absolute left-[50px] bottom-1.5 text-[10.5px] text-muted bg-white/80 px-1.5 rounded">Kéo để di chuyển, Ctrl + cuộn để phóng, F toàn màn hình</div>}
      {hp && hover !== null && (
        <div ref={tipRef} className="pointer-events-none absolute left-0 top-0 z-10 rounded border border-line-strong bg-white px-2 py-1.5 text-[12px] shadow-md leading-snug will-change-transform">
          <div className="font-semibold">{hp.piece_id} <span className="font-normal text-muted">cỡ {hp.size}, bộ {hp.set_id}</span></div>
          <div className="text-muted">Góc {(hp.rotation ?? 0)}° {p.locked?.has(hover) ? "· đã khóa" : ""}</div>
          <div className="font-mono text-[11px] text-muted">{Math.round(boxes[hover].x1 - boxes[hover].x0)} × {Math.round(boxes[hover].y1 - boxes[hover].y0)} mm · x {Math.round(boxes[hover].x0)}, y {Math.round(boxes[hover].y0)}</div>
        </div>
      )}
    </div>
  );
}
