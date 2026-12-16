import { forwardRef, useCallback, useEffect, useImperativeHandle, useRef } from "react";
import type { Drawable } from "../types";
import { Canvas2DRenderer } from "./canvas2d";
import type { LayoutRenderer, View } from "./renderer";
import type { ViewStore } from "./viewStore";
import { cn } from "../lib/utils";

export interface HoverInfo { item: number; kit: number; x: number; y: number }
export interface LayoutCanvasHandle { fit(): void; zoomBy(f: number): void; flyTo(x: number, y: number, k?: number): void; frameStats(): number[] }
interface Props {
  drawable: Drawable | null; store: ViewStore; theme: "light" | "dark"; colorBy: "kit" | "type";
  highlightKit?: number | null; accentKit?: number | null; negative?: boolean; showBlocks?: boolean; outlineOnly?: boolean; outlineColor?: string; kitAlpha?: (kit: number) => number;
  interactive?: boolean; onHover?: (h: HoverInfo | null) => void; onSelect?: (kit: number | null) => void; onStepKit?: (d: 1 | -1) => void;
  label: string; className?: string; reduceMotion?: boolean; bare?: boolean; ruler?: boolean;
}

export const LayoutCanvas = forwardRef<LayoutCanvasHandle, Props>(function LayoutCanvas(props, ref) {
  const { drawable, store, interactive = true } = props;
  const wrap = useRef<HTMLDivElement>(null), cv = useRef<HTMLCanvasElement>(null);
  const R = useRef<LayoutRenderer | null>(null);
  const P = useRef(props); P.current = props;
  const raf = useRef(0), dirty = useRef(true), moving = useRef(0), hoverItem = useRef<number | null>(null);
  const frames = useRef<number[]>([]);
  const ptrs = useRef(new Map<number, { x: number; y: number }>());
  const last = useRef<{ d: number; mx: number; my: number } | null>(null);
  const anim = useRef(0);

  const schedule = useCallback(() => {
    dirty.current = true;
    if (raf.current) return;
    raf.current = requestAnimationFrame((t0) => {
      raf.current = 0;
      const r = R.current; if (!r || !dirty.current) return;
      dirty.current = false;
      const p = P.current; const t1 = performance.now();
      r.setDrawable(p.drawable);
      r.render({ view: store.get(), colorBy: p.colorBy, theme: p.theme, highlightKit: p.highlightKit ?? null, showBlocks: !!p.showBlocks,
        outlineOnly: p.outlineOnly, outlineColor: p.outlineColor, kitAlpha: p.kitAlpha, accentKit: p.accentKit ?? null, negative: !!p.negative, hoverItem: hoverItem.current, fast: performance.now() - moving.current < 160 });
      const fr = frames.current; fr.push(performance.now() - t1); if (fr.length > 600) fr.shift();
      void t0;
    });
  }, [store]);

  useEffect(() => {
    const el = cv.current!, box = wrap.current!;
    const r = new Canvas2DRenderer(el, P.current.bare, P.current.ruler !== false); R.current = r;
    const ro = new ResizeObserver(() => {
      const b = box.getBoundingClientRect(); r.resize(b.width, b.height, Math.min(2.5, window.devicePixelRatio || 1)); schedule();
    });
    ro.observe(box);
    let settle = 0;
    const unsub = store.subscribe(() => { moving.current = performance.now(); schedule(); clearTimeout(settle); settle = window.setTimeout(schedule, 220); });
    return () => { clearTimeout(settle); ro.disconnect(); unsub(); cancelAnimationFrame(raf.current); raf.current = 0; cancelAnimationFrame(anim.current); r.dispose(); R.current = null; };
  }, [store, schedule]);

  useEffect(() => { schedule(); }, [drawable, props.theme, props.colorBy, props.highlightKit, props.showBlocks, props.outlineOnly, props.outlineColor, props.kitAlpha, props.accentKit, props.negative, schedule]);

  const rect = () => cv.current!.getBoundingClientRect();
  const tween = (to: View) => {
    cancelAnimationFrame(anim.current);
    if (P.current.reduceMotion) { store.set(to); return; }
    const from = store.get(); const t0 = performance.now(); const D = 450;
    const step = () => {
      const u = Math.min(1, (performance.now() - t0) / D), e = 1 - Math.pow(1 - u, 3);
      // interpolate zoom geometrically
      store.set({ k: from.k * Math.pow(to.k / from.k, e), cx: from.cx + (to.cx - from.cx) * e, cy: from.cy + (to.cy - from.cy) * e });
      if (u < 1) anim.current = requestAnimationFrame(step);
    };
    anim.current = requestAnimationFrame(step);
  };
  useImperativeHandle(ref, () => ({
    fit: () => tween({ k: 1, cx: store.L / 2, cy: store.W / 2 }),
    zoomBy: (f) => { const b = rect(), r = R.current!; store.set(r.zoomAt(store.get(), b.width / 2, b.height / 2, store.get().k * f)); },
    flyTo: (x, y, k = 6) => tween({ k, cx: x, cy: y }),
    frameStats: () => frames.current.slice(),
  }), [store]); // eslint-disable-line react-hooks/exhaustive-deps

  // wheel (non-passive) -> zoom at cursor
  useEffect(() => {
    const el = cv.current!; if (!interactive) return;
    const onWheel = (e: WheelEvent) => {
      e.preventDefault();
      const b = el.getBoundingClientRect(), r = R.current!; const v = store.get();
      const f = Math.exp(-e.deltaY * (e.deltaMode === 1 ? 0.05 : 0.0016));
      store.set(r.zoomAt(v, e.clientX - b.left, e.clientY - b.top, v.k * f));
    };
    el.addEventListener("wheel", onWheel, { passive: false });
    return () => el.removeEventListener("wheel", onWheel);
  }, [store, interactive]);

  const emitHover = useRef(0);
  const doHover = (px: number, py: number, cx: number, cy: number) => {
    if (emitHover.current) return;
    emitHover.current = requestAnimationFrame(() => {
      emitHover.current = 0;
      const r = R.current, d = P.current.drawable; if (!r || !d) return;
      const i = r.hitTest(px, py, store.get());
      if (i !== hoverItem.current) { hoverItem.current = i; schedule(); }
      P.current.onHover?.(i == null ? null : { item: i, kit: d.items[i].kit, x: cx, y: cy });
    });
  };
  const onDown = (e: React.PointerEvent) => {
    if (!interactive) return;
    (e.currentTarget as Element).setPointerCapture(e.pointerId);
    ptrs.current.set(e.pointerId, { x: e.clientX, y: e.clientY });
    cancelAnimationFrame(anim.current);
    if (ptrs.current.size === 2) {
      const [a, b] = [...ptrs.current.values()];
      last.current = { d: Math.hypot(a.x - b.x, a.y - b.y), mx: (a.x + b.x) / 2, my: (a.y + b.y) / 2 };
    }
  };
  const onMove = (e: React.PointerEvent) => {
    if (!interactive) return;
    const b = rect(), r = R.current; if (!r) return;
    const prev = ptrs.current.get(e.pointerId);
    if (!prev) { doHover(e.clientX - b.left, e.clientY - b.top, e.clientX, e.clientY); return; }
    const cur = { x: e.clientX, y: e.clientY };
    if (ptrs.current.size === 1) {
      store.set(r.panBy(store.get(), cur.x - prev.x, cur.y - prev.y));
    } else if (ptrs.current.size === 2 && last.current) {
      ptrs.current.set(e.pointerId, cur);
      const [p1, p2] = [...ptrs.current.values()];
      const d = Math.hypot(p1.x - p2.x, p1.y - p2.y), mx = (p1.x + p2.x) / 2, my = (p1.y + p2.y) / 2;
      let v = r.panBy(store.get(), mx - last.current.mx, my - last.current.my);
      v = r.zoomAt(v, mx - b.left, my - b.top, v.k * (d / Math.max(1, last.current.d)));
      store.set(v); last.current = { d, mx, my };
      return;
    }
    ptrs.current.set(e.pointerId, cur);
  };
  const moved = useRef(0);
  const onUp = (e: React.PointerEvent) => {
    if (!interactive) return;
    const p = ptrs.current.get(e.pointerId);
    ptrs.current.delete(e.pointerId); last.current = null;
    if (p && Math.hypot(e.clientX - p.x, e.clientY - p.y) < 3 && moved.current < 4) {
      // tap/click -> select kit
      const b = rect(); const i = R.current?.hitTest(e.clientX - b.left, e.clientY - b.top, store.get());
      const d = P.current.drawable;
      P.current.onSelect?.(i != null && d ? d.items[i].kit : null);
    }
    moved.current = 0;
  };
  const onDbl = (e: React.MouseEvent) => {
    if (!interactive) return;
    const b = rect(), r = R.current!; const v = store.get();
    tween(r.zoomAt(v, e.clientX - b.left, e.clientY - b.top, v.k * 2.2));
  };
  const onKey = (e: React.KeyboardEvent) => {
    if (!interactive) return;
    const r = R.current!, b = rect(), v = store.get(); const step = 0.15 * Math.min(b.width, b.height);
    const act: Record<string, () => void> = {
      ArrowLeft: () => store.set(r.panBy(v, step, 0)), ArrowRight: () => store.set(r.panBy(v, -step, 0)),
      ArrowUp: () => store.set(r.panBy(v, 0, step)), ArrowDown: () => store.set(r.panBy(v, 0, -step)),
      "+": () => store.set(r.zoomAt(v, b.width / 2, b.height / 2, v.k * 1.4)), "=": () => store.set(r.zoomAt(v, b.width / 2, b.height / 2, v.k * 1.4)),
      "-": () => store.set(r.zoomAt(v, b.width / 2, b.height / 2, v.k / 1.4)),
      "0": () => tween({ k: 1, cx: store.L / 2, cy: store.W / 2 }), f: () => tween({ k: 1, cx: store.L / 2, cy: store.W / 2 }),
      "[": () => P.current.onStepKit?.(-1), "]": () => P.current.onStepKit?.(1), Escape: () => P.current.onSelect?.(null),
    };
    const f = act[e.key]; if (f) { e.preventDefault(); f(); }
  };

  return (
    <div ref={wrap} className={cn("relative h-full w-full select-none overflow-hidden", props.className)}>
      <canvas ref={cv} role="application" aria-label={props.label} aria-roledescription="bố cục vải"
        tabIndex={interactive ? 0 : -1} aria-keyshortcuts="ArrowLeft ArrowRight ArrowUp ArrowDown + - F [ ]"
        className="block h-full w-full outline-none focus-visible:ring-2 focus-visible:ring-[var(--focus)]"
        style={{ touchAction: "none", cursor: interactive ? "grab" : "default", pointerEvents: interactive ? "auto" : "none" }}
        onPointerDown={onDown} onPointerMove={(e) => { if (ptrs.current.size) moved.current += Math.abs(e.movementX) + Math.abs(e.movementY); onMove(e); }}
        onPointerUp={onUp} onPointerCancel={onUp} onPointerLeave={() => { if (!ptrs.current.size) { hoverItem.current = null; P.current.onHover?.(null); schedule(); } }}
        onDoubleClick={onDbl} onKeyDown={onKey} />
    </div>
  );
});
