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
  sideTools?: React.ReactNode;
  presentation?: boolean; patterns?: boolean; highlightSize?: string;
  editable?: boolean; compact?: boolean; limitLength?: number | null; limitKind?: "user" | "auto"; live?: boolean;
  dragOffset?: [number, number] | null;
  onSelect?: (idx: number | null, additive: boolean) => void;
  onDragMove?: (dx: number, dy: number, scale: number) => void;
  onDragEnd?: (moved: boolean) => void;
  canDrag?: (idx: number) => boolean;
  className?: string; fitKey?: string | number;
}
interface View { s: number; tx: number; ty: number }
const TOOLBAR_HEIGHT = 42;
const RULER_T = 22, RULER_L = 44, DIM_B = 40;
const fmtM = (mm: number) => (mm / 1000).toLocaleString("vi-VN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export function MarkerViewer(p: ViewerProps) {
  const wrap = useRef<HTMLDivElement>(null), cv = useRef<HTMLCanvasElement>(null);
  const view = useRef<View>({ s: 0.1, tx: 0, ty: 0 });
  const size = useRef({ w: 300, h: 200, dpr: 1 });
  const raf = useRef(0); const fitted = useRef<string | number | undefined>(undefined);
  const props = useRef(p); props.current = p;
  const [hover, setHover] = useState<{ idx: number; x: number; y: number } | null>(null);
  const boxes = useMemo<BBox[]>(() => p.placements.map((q) => bbox(q.vertices)), [p.placements]);
  const boxesRef = useRef(boxes); boxesRef.current = boxes;
  const drag = useRef<null | { kind: "pan" | "piece"; x: number; y: number; vx: number; vy: number; idx: number; moved: boolean }>(null);
  const hatch = useRef<CanvasPattern | null>(null); const userMoved = useRef(false);
  const pats = useRef<Record<string, CanvasPattern | null>>({}); const anim = useRef(0); const [full, setFull] = useState(false);

  const fit = useCallback(() => {
    const { w, h } = size.current; const q = props.current;
    const L = Math.max(q.length, q.limitLength ?? 0, 100);
    const aw = w - RULER_L - 16, ah = h - RULER_T - 12 - (q.presentation ? 0 : DIM_B);
    const s = Math.max(1e-4, Math.min(aw / L, ah / q.W));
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

  const draw = useCallback(() => {
    raf.current = 0;
    const c = cv.current; if (!c) return; const ctx = c.getContext("2d"); if (!ctx) return;
    const q = props.current; const { w, h, dpr } = size.current; const { s, tx, ty } = view.current;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, w, h);
    const background = q.presentation ? "#f7f9fc" : "#eef0f2";
    ctx.fillStyle = background; ctx.fillRect(0, 0, w, h);
    const sx = (x: number) => tx + x * s, sy = (y: number) => ty + (q.W - y) * s;
    const L = Math.max(q.length, 1);
    // cloth
    ctx.fillStyle = "#fff"; ctx.fillRect(sx(0), sy(q.W), Math.max(L, 1) * s, q.W * s);
    // pieces
    const vx0 = (RULER_L - tx) / s, vx1 = (w - tx) / s, vy0 = q.W - (h - ty) / s, vy1 = q.W - (RULER_T - ty) / s;
    if (!hatch.current) {
      const pc = document.createElement("canvas"); pc.width = pc.height = 8; const g = pc.getContext("2d")!;
      g.strokeStyle = "rgba(20,30,40,.55)"; g.lineWidth = 1.2; g.beginPath(); g.moveTo(-1, 9); g.lineTo(9, -1); g.moveTo(-1, 5); g.lineTo(5, -1); g.moveTo(3, 9); g.lineTo(9, 3); g.stroke();
      hatch.current = ctx.createPattern(pc, "repeat");
    }
    const bxs = boxesRef.current; const off = q.dragOffset; const sel = q.selected;
    const post: number[] = [];
    ctx.lineJoin = "round";
    for (let i = 0; i < q.placements.length; i++) {
      const pl = q.placements[i]; const b = bxs[i]; const moving = !!(off && sel && sel.has(i));
      const ox = moving ? off![0] : 0, oy = moving ? off![1] : 0;
      if (b.x1 + ox < vx0 || b.x0 + ox > vx1 || b.y1 + oy < vy0 || b.y0 + oy > vy1) continue;
      const bad = q.overlap?.has(i) || q.outside?.has(i);
      const v = pl.vertices;
      ctx.beginPath();
      for (let k = 0; k < v.length; k++) { const X = sx(v[k][0] + ox), Y = sy(v[k][1] + oy); if (k) ctx.lineTo(X, Y); else ctx.moveTo(X, Y); }
      ctx.closePath();
      const col = q.colorBy === "set" ? setColor(pl.set_id) : q.sideTools ? studioColor(pl.size) : sizeColor(pl.size);
      const muted = q.highlightSize && q.highlightSize !== pl.size;
      ctx.globalAlpha = bad ? 0.85 : muted ? 0.14 : q.sideTools ? 1 : q.presentation ? 0.74 : 0.55; ctx.fillStyle = bad ? "#d64545" : col; ctx.fill(); ctx.globalAlpha = 1;
      if (!bad && !muted && q.colorBy === "size" && (!q.presentation || q.patterns)) { const pt = patternFor(ctx, pl.size); if (pt) { ctx.fillStyle = pt; ctx.fill(); } }
      if (q.locked?.has(i) && hatch.current) { ctx.fillStyle = hatch.current; ctx.fill(); }
      ctx.lineWidth = bad ? 1.8 : q.presentation ? 0.85 : 1;
      ctx.strokeStyle = bad ? "#8b1111" : muted ? "#d7dee8" : q.sideTools ? "#39485e" : q.presentation ? "#25385b88" : "#25303b";
      ctx.stroke();
      if (sel?.has(i)) post.push(i);
    }
    for (const i of post) { // selection outline on top
      const v = q.placements[i].vertices; ctx.beginPath();
      for (let k = 0; k < v.length; k++) { const X = sx(v[k][0] + (off?.[0] || 0)), Y = sy(v[k][1] + (off?.[1] || 0)); if (k) ctx.lineTo(X, Y); else ctx.moveTo(X, Y); }
      ctx.closePath(); ctx.lineWidth = 2.6; ctx.strokeStyle = "#0b5cad"; ctx.stroke();
    }
    // labels + direction arrows
    ctx.textAlign = "center"; ctx.textBaseline = "middle";
    for (let i = 0; i < q.placements.length; i++) {
      const b = bxs[i]; const bw = (b.x1 - b.x0) * s, bh = (b.y1 - b.y0) * s;
      if (bw < 26 || bh < 12) continue;
      const moving = !!(off && sel && sel.has(i)); const ox = moving ? off![0] : 0, oy = moving ? off![1] : 0;
      if (b.x1 + ox < vx0 || b.x0 + ox > vx1 || b.y1 + oy < vy0 || b.y0 + oy > vy1) continue;
      const pl = q.placements[i]; const c = centroid(pl.vertices); const cx = sx(c[0] + ox), cy = sy(c[1] + oy);
      if (q.presentation) {
        if (!q.labels || bw < 66 || bh < 32 || (q.highlightSize && q.highlightSize !== pl.size)) continue;
        const label = pl.size + "  ·  " + pl.piece_id;
        ctx.font = "600 " + (bh > 65 ? 14 : 12) + "px 'Inter Variable', system-ui, sans-serif";
        const half = ctx.measureText(label).width / 2 + 5;
        if (half * 2 > bw || ![-half, 0, half].every(dx => [-10, 10].every(dy =>
          pointInPoly(c[0] + dx/s, c[1] + dy/s, pl.vertices)))) continue;
        if (q.patterns) {
          ctx.fillStyle = "#ffffffdf";
          ctx.fillRect(cx-half, cy-10, half*2, 20);
        }
        ctx.fillStyle = "#102341"; ctx.fillText(label, cx, cy);
        continue;
      }
      const L2 = Math.min(bw * 0.4, Math.max(34, Math.min(bw, bh) * 0.35)); const dirR = (pl.rotation ?? 0) === 0;
      ctx.strokeStyle = "#111"; ctx.fillStyle = "#111"; ctx.lineWidth = 1.2;
      const ay = cy + (q.labels && bh > 30 ? 8 : 0);
      ctx.beginPath(); ctx.moveTo(cx - L2 / 2, ay); ctx.lineTo(cx + L2 / 2, ay); ctx.stroke();
      const hx = dirR ? cx + L2 / 2 : cx - L2 / 2, d = dirR ? -1 : 1;
      ctx.beginPath(); ctx.moveTo(hx, ay); ctx.lineTo(hx + d * 5, ay - 3); ctx.lineTo(hx + d * 5, ay + 3); ctx.closePath(); ctx.fill();
      if (q.labels && bh > 30 && bw > 36) {
        const cand = [`${pl.size} · ${pl.piece_id} · bộ ${pl.set_id}`, pl.piece_id]; let txt = ""; let fs = 10;
        const maxFs = Math.min(17, bh / 3.2);
        for (const c of cand) { ctx.font = "700 10px 'Inter Variable', system-ui, sans-serif"; const f = Math.min(maxFs, (bw * 0.88 / ctx.measureText(c).width) * 10); if (f >= (c === pl.piece_id ? 8 : 10)) { txt = c; fs = f; break; } }
        if (!txt) continue;
        ctx.font = `700 ${fs.toFixed(1)}px 'Inter Variable', system-ui, sans-serif`;
        ctx.lineWidth = 3; ctx.strokeStyle = "rgba(255,255,255,.85)"; ctx.strokeText(txt, cx, cy - 4);
        ctx.fillStyle = "#0e151b"; ctx.fillText(txt, cx, cy - 4);
      }
    }
    // cloth outline, table (bàn cắt) end and dimension lines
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
      dim(sx(0), sx(T), yb + 22, `Bàn cắt ${fmtM(T)} m${q.limitKind === "user" ? " (bạn nhập)" : " (đề xuất)"}` + (fits ? ` · còn dư ${fmtM(T - L)} m, sơ đồ vừa bàn` : ` · vượt ${fmtM(L - T)} m, KHÔNG vừa`), col);
    }
    // rulers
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
      const f = Math.exp(-e.deltaY * (e.ctrlKey ? 0.01 : 0.0016)); zoomAt(mx, my, f);
    };
    c.addEventListener("wheel", onWheel, { passive: false });
    return () => { ro.disconnect(); c.removeEventListener("wheel", onWheel); if (raf.current) cancelAnimationFrame(raf.current); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function zoomAt(mx: number, my: number, f: number) {
    const v = view.current; const ns = Math.min(40, Math.max(0.005, v.s * f)); const k = ns / v.s;
    cancelAnimationFrame(anim.current); view.current = { s: ns, tx: mx - (mx - v.tx) * k, ty: my - (my - v.ty) * k }; userMoved.current = true; schedule();
  }
  function animateTo(t: View) {
    cancelAnimationFrame(anim.current); const a = { ...view.current }; const t0 = performance.now(); userMoved.current = true;
    const step = (now: number) => {
      const k = Math.min(1, (now - t0) / 180), e = 1 - Math.pow(1 - k, 3);
      view.current = { s: a.s * Math.pow(t.s / a.s, e), tx: a.tx + (t.tx - a.tx) * e, ty: a.ty + (t.ty - a.ty) * e }; draw();
      if (k < 1) anim.current = requestAnimationFrame(step);
    };
    anim.current = requestAnimationFrame(step);
  }
  function zoomSmooth(mx: number, my: number, f: number) {
    const v = view.current; const ns = Math.min(40, Math.max(0.005, v.s * f)); const k = ns / v.s;
    animateTo({ s: ns, tx: mx - (mx - v.tx) * k, ty: my - (my - v.ty) * k });
  }
  function refit() {
    const keep = view.current; fit(); const t = view.current; view.current = keep; userMoved.current = false; animateTo(t); userMoved.current = false;
  }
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
    else if (e.key.startsWith("Arrow") && !p.editable) { const d = 80; animateTo({ ...v, tx: v.tx + (e.key === "ArrowLeft" ? d : e.key === "ArrowRight" ? -d : 0), ty: v.ty + (e.key === "ArrowUp" ? d : e.key === "ArrowDown" ? -d : 0) }); e.preventDefault(); }
  };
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

  const onDown = (e: React.PointerEvent) => {
    const [mx, my] = pos(e); (e.target as HTMLElement).setPointerCapture(e.pointerId);
    if (e.button === 1 || e.button === 2 || e.altKey || !p.editable) {
      drag.current = { kind: "pan", x: mx, y: my, vx: view.current.tx, vy: view.current.ty, idx: -1, moved: false }; return;
    }
    const i = hit(mx, my);
    if (i < 0) { if (!(e.shiftKey || e.ctrlKey || e.metaKey)) p.onSelect?.(null, false); drag.current = { kind: "pan", x: mx, y: my, vx: view.current.tx, vy: view.current.ty, idx: -1, moved: false }; return; }
    const additive = e.shiftKey || e.ctrlKey || e.metaKey;
    if (additive || !p.selected?.has(i)) p.onSelect?.(i, additive);
    if (additive) { drag.current = null; return; }
    if (p.canDrag && !p.canDrag(i)) { drag.current = null; return; }
    drag.current = { kind: "piece", x: mx, y: my, vx: 0, vy: 0, idx: i, moved: false };
  };
  const onMove = (e: React.PointerEvent) => {
    const [mx, my] = pos(e); const d = drag.current;
    if (!d) { if (e.buttons === 0) { const i = hit(mx, my); setHover((h) => (i < 0 ? (h ? null : h) : h && h.idx === i ? { ...h, x: mx, y: my } : { idx: i, x: mx, y: my })); } return; }
    if (d.kind === "pan") { view.current = { ...view.current, tx: d.vx + (mx - d.x), ty: d.vy + (my - d.y) }; d.moved = true; userMoved.current = true; schedule(); return; }
    const dx = (mx - d.x) / view.current.s, dy = -(my - d.y) / view.current.s;
    if (!d.moved && Math.hypot(mx - d.x, my - d.y) < 3) return;
    d.moved = true; setHover(null); p.onDragMove?.(dx, dy, view.current.s);
  };
  const onUp = () => { const d = drag.current; drag.current = null; if (d?.kind === "piece") p.onDragEnd?.(d.moved); };

  const hp = hover && p.placements[hover.idx];
  return (
    <div ref={wrap} tabIndex={0} onKeyDown={onKey} aria-label="Hình sơ đồ. Phím + và - để phóng thu, 0 để vừa khung, F để toàn màn hình, phím mũi tên để di chuyển" className={"relative overflow-hidden bg-[#eef0f2] border border-line focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent " + (p.className || "") + (full ? " !h-screen" : "")}>
      <div className={p.sideTools ? "drawing-surface" : "absolute inset-0"}>
      <canvas ref={cv} className={"block touch-none " + (p.editable ? "cursor-default" : "cursor-grab")} onPointerDown={onDown} onPointerMove={onMove} onPointerUp={onUp} onPointerLeave={() => setHover(null)} onContextMenu={(e) => e.preventDefault()} onDoubleClick={refit} />
      </div>
      <div className={p.sideTools ? "drawing-tools" : p.presentation ? "canvas-tools absolute inset-x-0 bottom-0" : "absolute right-2 top-[28px] flex gap-1 " + (p.live ? "hidden" : "")} style={p.presentation && !p.sideTools ? {height:TOOLBAR_HEIGHT} : undefined}>
        {p.sideTools}
        {p.presentation && !p.sideTools && <span>{fmtM(p.length)} × {fmtM(p.W)} m</span>}
        <button className="vbtn" title="Phóng to (+)" aria-label="Phóng to" onClick={() => zoomSmooth(size.current.w / 2, size.current.h / 2, 1.5)}><Plus size={15} /></button>
        <button className="vbtn" title="Thu nhỏ (-)" aria-label="Thu nhỏ" onClick={() => zoomSmooth(size.current.w / 2, size.current.h / 2, 1 / 1.5)}><Minus size={15} /></button>
        <button className="vbtn" title="Vừa khung (0, hoặc nhấp đúp vào hình)" aria-label="Vừa khung" onClick={refit}><Maximize2 size={14} /></button>
        <button className="vbtn" title={full ? "Thoát toàn màn hình (Esc)" : "Toàn màn hình (F)"} aria-label="Toàn màn hình" onClick={toggleFull}>{full ? <Minimize size={14} /> : <Maximize size={14} />}</button>
      </div>
      {p.compact && !p.live && !p.presentation && <div className="absolute left-[50px] bottom-1.5 text-[10.5px] text-muted bg-white/80 px-1.5 rounded">Kéo để di chuyển, Ctrl + cuộn để phóng, F toàn màn hình</div>}
      {hp && hover && (
        <div className="pointer-events-none absolute z-10 rounded border border-line-strong bg-white px-2 py-1.5 text-[12px] shadow-md leading-snug" style={{ left: Math.min(hover.x + 14, size.current.w - 190), top: Math.min(hover.y + 14, size.current.h - 100) }}>
          <div className="font-semibold">{hp.piece_id} <span className="font-normal text-muted">cỡ {hp.size}, bộ {hp.set_id}</span></div>
          <div className="text-muted">Góc {(hp.rotation ?? 0)}° {p.locked?.has(hover.idx) ? "· đã khóa" : ""}</div>
          <div className="font-mono text-[11px] text-muted">{Math.round(boxes[hover.idx].x1 - boxes[hover.idx].x0)} × {Math.round(boxes[hover.idx].y1 - boxes[hover.idx].y0)} mm · x {Math.round(boxes[hover.idx].x0)}, y {Math.round(boxes[hover.idx].y0)}</div>
        </div>
      )}
    </div>
  );
}
