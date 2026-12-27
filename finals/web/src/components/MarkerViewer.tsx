import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { bbox, pointInPoly, type BBox } from "../geometry";
import { DIM_B, RULER_L, RULER_T, drawBase, drawOverlay, type DrawEnv } from "./viewer/draw";
import { idOf, keyed } from "./viewer/layoutKeys";
import type { PieceAnim, View, ViewerProps } from "./viewer/types";
import { TOOLBAR_HEIGHT, ViewerBar } from "./viewer/ViewerBar";

export type { ViewerProps } from "./viewer/types";
const reduced = () => typeof matchMedia !== "undefined" && matchMedia("(prefers-reduced-motion: reduce)").matches;

export function MarkerViewer(p: ViewerProps) {
  const wrap = useRef<HTMLDivElement>(null),
    cv = useRef<HTMLCanvasElement>(null);
  const baseCv = useRef<HTMLCanvasElement | null>(null);
  const baseKey = useRef("");
  const view = useRef<View>({ s: 0.1, tx: 0, ty: 0 });
  const size = useRef({ w: 300, h: 200, dpr: 1 });
  const raf = useRef(0);
  const fitted = useRef<string | number | undefined>(undefined);
  const props = useRef(p);
  props.current = p;
  const [hover, setHover] = useState<number | null>(null);
  const hoverRef = useRef<number | null>(null);
  const tipRef = useRef<HTMLDivElement>(null);
  const boxes = useMemo<BBox[]>(() => p.placements.map((q) => bbox(q.vertices)), [p.placements]);
  const boxesRef = useRef(boxes);
  boxesRef.current = boxes;
  const pts = useRef(new Map<number, { x: number; y: number }>());
  const drag = useRef<null | {
    kind: "pan" | "piece";
    x: number;
    y: number;
    vx: number;
    vy: number;
    idx: number;
    moved: boolean;
    hist: { t: number; x: number; y: number }[];
  }>(null);
  const pinch = useRef<null | { d: number; cx: number; cy: number; s: number; tx: number; ty: number }>(null);
  const hatch = useRef<CanvasPattern | null>(null);
  const userMoved = useRef(false);
  const pats = useRef<Record<string, CanvasPattern | null>>({});
  const anim = useRef(0);
  const inertia = useRef(0);
  const zoomT = useRef<null | { s: number; mx: number; my: number }>(null);
  const [full, setFull] = useState(false);
  // piece animation (settling in, gliding between layouts)
  const pa = useRef<PieceAnim | null>(null);
  const prevLayout = useRef<{
    keys: string[];
    first: [number, number][];
    rot: (number | undefined)[];
    fit: string | number | undefined;
  } | null>(null);
  const flash = useRef<{ idx: number; t0: number } | null>(null);

  const fit = useCallback(() => {
    const { w, h } = size.current;
    const q = props.current;
    const L = Math.max(q.length, q.limitLength ?? 0, 100);
    const aw = w - RULER_L - 16,
      ah = h - RULER_T - 12 - (q.presentation ? 0 : DIM_B);
    const sw = aw / L;
    const s = Math.max(1e-4, Math.min(q.fillHeight ? Math.min(sw * q.fillHeight, ah / q.W) : sw, ah / q.W));
    view.current = {
      s,
      tx: RULER_L + 4 + (q.presentation ? (aw - L * s) / 2 : 0),
      ty: RULER_T + 4 + (ah - q.W * s) / 2,
    };
  }, []);

  const draw = useCallback(() => {
    raf.current = 0;
    const c = cv.current;
    if (!c) return;
    const ctx = c.getContext("2d");
    if (!ctx) return;
    const t0 = performance.now();
    const q = props.current;
    const { w, h, dpr } = size.current;
    const v = view.current;
    if (!baseCv.current) baseCv.current = document.createElement("canvas");
    const b = baseCv.current;
    if (b.width !== c.width || b.height !== c.height) {
      b.width = c.width;
      b.height = c.height;
      baseKey.current = "";
    }
    const a = pa.current;
    let animating = false;
    if (a) {
      if (t0 - a.t0 >= a.dur) pa.current = null;
      else animating = true;
    }
    const env: DrawEnv = {
      q,
      size: size.current,
      view: v,
      boxes: boxesRef.current,
      pats: pats.current,
      hatch,
      pa: pa.current,
      flash,
      hover: hoverRef.current,
    };
    const off = q.dragOffset;
    const mv = off && q.selected ? [...q.selected].sort().join(",") : "";
    const key = [
      v.s.toFixed(5),
      v.tx.toFixed(1),
      v.ty.toFixed(1),
      w,
      h,
      dpr,
      idOf(q.placements),
      idOf(q.locked),
      q.colorBy,
      q.labels,
      q.highlightSize,
      q.patterns,
      q.presentation,
      !!q.sideTools,
      q.limitLength,
      q.limitKind,
      q.W,
      q.length,
      mv,
    ].join("|");
    if (animating || baseKey.current !== key) {
      drawBase(env, b.getContext("2d")!, t0);
      baseKey.current = animating ? "" : key;
    }
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, c.width, c.height);
    ctx.drawImage(b, 0, 0);
    drawOverlay(env, ctx, t0);
    const ms = performance.now() - t0;
    const st = (window as unknown as { __vms?: number[] }).__vms;
    if (st) st.push(ms);
    if (animating || flash.current) raf.current = requestAnimationFrame(draw);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const schedule = useCallback(() => {
    if (!raf.current) raf.current = requestAnimationFrame(draw);
  }, [draw]);

  useEffect(() => {
    const c = cv.current!;
    const el = c.parentElement!;
    const ro = new ResizeObserver(() => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      size.current = {
        w: Math.max(100, el.clientWidth),
        h: Math.max(80, el.clientHeight - (!props.current.sideTools ? TOOLBAR_HEIGHT : 0)),
        dpr,
      };
      c.width = Math.round(size.current.w * dpr);
      c.height = Math.round(size.current.h * dpr);
      c.style.width = size.current.w + "px";
      c.style.height = size.current.h + "px";
      if (fitted.current === undefined || !userMoved.current) {
        fitted.current = props.current.fitKey ?? "init";
        fit();
      }
      schedule();
    });
    ro.observe(el);
    const onWheel = (e: WheelEvent) => {
      const q = props.current;
      if (q.compact && !(e.ctrlKey || e.metaKey)) return;
      e.preventDefault();
      const r = c.getBoundingClientRect();
      const mx = e.clientX - r.left,
        my = e.clientY - r.top;
      const f = Math.exp(-e.deltaY * (e.ctrlKey ? 0.01 : 0.0016));
      zoomTo(mx, my, (zoomT.current?.s ?? view.current.s) * f);
    };
    c.addEventListener("wheel", onWheel, { passive: false });
    return () => {
      ro.disconnect();
      c.removeEventListener("wheel", onWheel);
      if (raf.current) {
        cancelAnimationFrame(raf.current);
        raf.current = 0;
      }
      cancelAnimationFrame(anim.current);
      cancelAnimationFrame(inertia.current);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  /** smooth (exponentially eased) zoom towards a target scale around a screen point */
  function zoomTo(mx: number, my: number, target: number) {
    const ts = Math.min(40, Math.max(0.005, target));
    zoomT.current = { s: ts, mx, my };
    cancelAnimationFrame(anim.current);
    cancelAnimationFrame(inertia.current);
    userMoved.current = true;
    if (reduced()) {
      applyZoom(ts, mx, my);
      zoomT.current = null;
      return;
    }
    const tick = () => {
      const z = zoomT.current;
      if (!z) return;
      const v = view.current;
      const ns = Math.abs(z.s - v.s) / z.s < 0.002 ? z.s : v.s + (z.s - v.s) * 0.28;
      applyZoom(ns, z.mx, z.my);
      if (ns === z.s) zoomT.current = null;
      else anim.current = requestAnimationFrame(tick);
    };
    anim.current = requestAnimationFrame(tick);
  }
  function applyZoom(ns: number, mx: number, my: number) {
    const v = view.current;
    const k = ns / v.s;
    view.current = { s: ns, tx: mx - (mx - v.tx) * k, ty: my - (my - v.ty) * k };
    schedule();
  }
  function animateTo(t: View) {
    cancelAnimationFrame(anim.current);
    cancelAnimationFrame(inertia.current);
    zoomT.current = null;
    const a = { ...view.current };
    const t0 = performance.now();
    userMoved.current = true;
    if (reduced()) {
      view.current = t;
      schedule();
      return;
    }
    const step = (now: number) => {
      const k = Math.min(1, (now - t0) / 260),
        e = 1 - Math.pow(1 - k, 3);
      view.current = { s: a.s * Math.pow(t.s / a.s, e), tx: a.tx + (t.tx - a.tx) * e, ty: a.ty + (t.ty - a.ty) * e };
      draw();
      if (k < 1) anim.current = requestAnimationFrame(step);
    };
    anim.current = requestAnimationFrame(step);
  }
  function zoomSmooth(mx: number, my: number, f: number) {
    zoomTo(mx, my, (zoomT.current?.s ?? view.current.s) * f);
  }
  function refit() {
    const keep = view.current;
    fit();
    const t = view.current;
    view.current = keep;
    userMoved.current = false;
    animateTo(t);
    userMoved.current = false;
  }
  const toggleFull = () => {
    const el = wrap.current;
    if (!el) return;
    if (document.fullscreenElement) void document.exitFullscreen();
    else void el.requestFullscreen?.();
  };
  useEffect(() => {
    const h = () => {
      setFull(document.fullscreenElement === wrap.current);
      setTimeout(() => {
        userMoved.current = false;
        fit();
        schedule();
      }, 60);
    };
    document.addEventListener("fullscreenchange", h);
    return () => document.removeEventListener("fullscreenchange", h);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  const onKey = (e: React.KeyboardEvent) => {
    const { w, h } = size.current;
    const v = view.current;
    if (e.key === "+" || e.key === "=") {
      zoomSmooth(w / 2, h / 2, 1.4);
      e.preventDefault();
    } else if (e.key === "-" || e.key === "_") {
      zoomSmooth(w / 2, h / 2, 1 / 1.4);
      e.preventDefault();
    } else if (e.key === "0") {
      refit();
      e.preventDefault();
    } else if (e.key === "f" || e.key === "F") {
      toggleFull();
      e.preventDefault();
    } else if (e.key.startsWith("Arrow") && !p.editable && !p.presentation) {
      const d = 80;
      animateTo({
        ...v,
        tx: v.tx + (e.key === "ArrowLeft" ? d : e.key === "ArrowRight" ? -d : 0),
        ty: v.ty + (e.key === "ArrowUp" ? d : e.key === "ArrowDown" ? -d : 0),
      });
      e.preventDefault();
    }
  };

  // placements changed: settle in on a new marker, glide on the same one
  useEffect(() => {
    const keys = keyed(p.placements);
    const first = p.placements.map((q) => q.vertices[0] as [number, number]);
    const rot = p.placements.map((q) => q.rotation);
    const prev = prevLayout.current;
    const fk = p.fitKey ?? "init";
    if (!reduced() && p.placements.length) {
      if (!prev || prev.fit !== fk) pa.current = { t0: performance.now(), dur: 700, kind: "appear", keys };
      else if (p.animateChanges && !p.dragOffset) {
        const pm = new Map<string, [number, number]>();
        prev.keys.forEach((k, i) => pm.set(k, prev.first[i]));
        const from = new Map<string, [number, number]>();
        let any = false;
        keys.forEach((k, i) => {
          const o = pm.get(k);
          if (
            o &&
            (Math.abs(o[0] - first[i][0]) > 0.5 || Math.abs(o[1] - first[i][1]) > 0.5) &&
            prev.rot[prev.keys.indexOf(k)] === rot[i]
          ) {
            from.set(k, [o[0] - first[i][0], o[1] - first[i][1]]);
            any = true;
          }
        });
        if (any) pa.current = { t0: performance.now(), dur: 650, kind: "glide", from, keys };
      }
    }
    prevLayout.current = { keys, first, rot, fit: fk };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [p.placements]);
  useEffect(() => {
    if (p.focusIdx != null && p.placements[p.focusIdx]) {
      flash.current = { idx: p.focusIdx, t0: performance.now() };
      const b = boxesRef.current[p.focusIdx];
      const { w, h } = size.current;
      const v = view.current;
      const cx = v.tx + ((b.x0 + b.x1) / 2) * v.s,
        cy = v.ty + (p.W - (b.y0 + b.y1) / 2) * v.s;
      if (cx < RULER_L || cx > w || cy < RULER_T || cy > h)
        animateTo({ ...v, tx: v.tx + w / 2 - cx, ty: v.ty + h / 2 - cy });
      schedule();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [p.focusKey]);
  const lastLen = useRef(p.length);
  useEffect(() => {
    if (!userMoved.current && lastLen.current !== p.length && Math.abs(lastLen.current - p.length) > 50) {
      lastLen.current = p.length;
      fit();
    }
    if (fitted.current !== undefined && fitted.current !== (p.fitKey ?? "init")) {
      fitted.current = p.fitKey ?? "init";
      userMoved.current = false;
      fit();
    }
    schedule();
  });

  const worldAt = (mx: number, my: number): [number, number] => {
    const v = view.current;
    return [(mx - v.tx) / v.s, p.W - (my - v.ty) / v.s];
  };
  const hit = (mx: number, my: number): number => {
    const [wx, wy] = worldAt(mx, my);
    const off = p.dragOffset;
    const sel = p.selected;
    for (let i = p.placements.length - 1; i >= 0; i--) {
      const o = off && sel?.has(i) ? off : null;
      const ox = o ? o[0] : 0,
        oy = o ? o[1] : 0;
      const b = boxes[i];
      if (wx < b.x0 + ox || wx > b.x1 + ox || wy < b.y0 + oy || wy > b.y1 + oy) continue;
      if (pointInPoly(wx - ox, wy - oy, p.placements[i].vertices)) return i;
    }
    return -1;
  };
  const pos = (e: React.PointerEvent) => {
    const r = cv.current!.getBoundingClientRect();
    return [e.clientX - r.left, e.clientY - r.top] as const;
  };
  const setHoverIdx = (i: number | null) => {
    if (hoverRef.current === i) return;
    hoverRef.current = i;
    p.onHover?.(i);
    setHover(i);
    schedule();
  };

  const onDown = (e: React.PointerEvent) => {
    const [mx, my] = pos(e);
    (e.target as HTMLElement).setPointerCapture(e.pointerId);
    pts.current.set(e.pointerId, { x: mx, y: my });
    cancelAnimationFrame(inertia.current);
    cancelAnimationFrame(anim.current);
    zoomT.current = null;
    wrap.current?.focus({ preventScroll: true });
    if (pts.current.size === 2) {
      // two fingers: pinch and pan
      const [a, b] = [...pts.current.values()];
      const v = view.current;
      drag.current = null;
      pinch.current = {
        d: Math.hypot(a.x - b.x, a.y - b.y) || 1,
        cx: (a.x + b.x) / 2,
        cy: (a.y + b.y) / 2,
        s: v.s,
        tx: v.tx,
        ty: v.ty,
      };
      return;
    }
    if (e.button === 1 || e.button === 2 || e.altKey || !p.editable) {
      drag.current = {
        kind: "pan",
        x: mx,
        y: my,
        vx: view.current.tx,
        vy: view.current.ty,
        idx: -1,
        moved: false,
        hist: [{ t: e.timeStamp, x: mx, y: my }],
      };
      return;
    }
    const i = hit(mx, my);
    if (i < 0) {
      if (!(e.shiftKey || e.ctrlKey || e.metaKey)) p.onSelect?.(null, false);
      drag.current = {
        kind: "pan",
        x: mx,
        y: my,
        vx: view.current.tx,
        vy: view.current.ty,
        idx: -1,
        moved: false,
        hist: [{ t: e.timeStamp, x: mx, y: my }],
      };
      return;
    }
    const additive = e.shiftKey || e.ctrlKey || e.metaKey;
    if (additive || !p.selected?.has(i)) p.onSelect?.(i, additive);
    if (additive) {
      drag.current = null;
      return;
    }
    if (p.canDrag && !p.canDrag(i)) {
      drag.current = null;
      return;
    }
    drag.current = { kind: "piece", x: mx, y: my, vx: 0, vy: 0, idx: i, moved: false, hist: [] };
  };
  const onMove = (e: React.PointerEvent) => {
    const [mx, my] = pos(e);
    if (pts.current.has(e.pointerId)) pts.current.set(e.pointerId, { x: mx, y: my });
    if (pinch.current && pts.current.size >= 2) {
      const [a, b] = [...pts.current.values()];
      const pc = pinch.current;
      const d = Math.hypot(a.x - b.x, a.y - b.y) || 1;
      const cx = (a.x + b.x) / 2,
        cy = (a.y + b.y) / 2;
      const ns = Math.min(40, Math.max(0.005, (pc.s * d) / pc.d));
      const k = ns / pc.s;
      view.current = { s: ns, tx: cx - (pc.cx - pc.tx) * k, ty: cy - (pc.cy - pc.ty) * k };
      userMoved.current = true;
      schedule();
      return;
    }
    const d = drag.current;
    if (!d) {
      if (e.buttons === 0) {
        const i = hit(mx, my);
        setHoverIdx(i < 0 ? null : i);
        const t = tipRef.current;
        if (t) {
          t.style.transform = `translate(${Math.min(mx + 14, size.current.w - 190)}px, ${Math.min(my + 14, size.current.h - 100)}px)`;
        }
      }
      return;
    }
    if (d.kind === "pan") {
      view.current = { ...view.current, tx: d.vx + (mx - d.x), ty: d.vy + (my - d.y) };
      d.moved = true;
      userMoved.current = true;
      d.hist.push({ t: e.timeStamp, x: mx, y: my });
      if (d.hist.length > 6) d.hist.shift();
      schedule();
      return;
    }
    const dx = (mx - d.x) / view.current.s,
      dy = -(my - d.y) / view.current.s;
    if (!d.moved && Math.hypot(mx - d.x, my - d.y) < 3) return;
    d.moved = true;
    setHoverIdx(null);
    p.onDragMove?.(dx, dy, view.current.s);
  };
  const onUp = (e: React.PointerEvent) => {
    pts.current.delete(e.pointerId);
    if (pts.current.size < 2) pinch.current = null;
    const d = drag.current;
    drag.current = null;
    if (!d) return;
    if (d.kind === "piece") {
      // a plain click on one piece of a larger selection means that piece alone; a drag keeps moving them all
      if (!d.moved && (p.selected?.size ?? 0) > 1) p.onSelect?.(d.idx, false);
      p.onDragEnd?.(d.moved);
      return;
    }
    if (d.moved && d.hist.length >= 2 && !reduced()) {
      // kinetic pan
      const a = d.hist[0],
        b = d.hist[d.hist.length - 1];
      const dt = Math.max(1, b.t - a.t);
      let vx = ((b.x - a.x) / dt) * 16,
        vy = ((b.y - a.y) / dt) * 16;
      if (Math.hypot(vx, vy) > 1.5) {
        const tick = () => {
          vx *= 0.93;
          vy *= 0.93;
          view.current = { ...view.current, tx: view.current.tx + vx, ty: view.current.ty + vy };
          draw();
          if (Math.hypot(vx, vy) > 0.3) inertia.current = requestAnimationFrame(tick);
        };
        inertia.current = requestAnimationFrame(tick);
      }
    }
  };

  const hp = hover !== null ? p.placements[hover] : null;
  return (
    <div
      ref={wrap}
      tabIndex={0}
      onKeyDown={onKey}
      aria-label="Hình sơ đồ. Phím + và - để phóng thu, 0 để vừa khung, F để toàn màn hình, phím mũi tên để di chuyển"
      className={
        "relative overflow-hidden bg-[#eef0f2] border border-line focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent " +
        (p.className || "") +
        (full ? " !h-screen" : "")
      }
    >
      <div className={p.sideTools ? "drawing-surface" : "absolute inset-0"} style={{ backgroundColor: "#f7f9fc" }}>
        <canvas
          ref={cv}
          className={"block touch-none " + (p.editable ? "cursor-default" : "cursor-grab")}
          onPointerDown={onDown}
          onPointerMove={onMove}
          onPointerUp={onUp}
          onPointerCancel={onUp}
          onPointerLeave={() => setHoverIdx(null)}
          onContextMenu={(e) => e.preventDefault()}
          onDoubleClick={refit}
          style={{ backgroundColor: "#f7f9fc" }}
        />
      </div>
      <ViewerBar
        sideTools={p.sideTools}
        live={p.live}
        length={p.length}
        W={p.W}
        compact={p.compact}
        presentation={p.presentation}
        full={full}
        onZoomIn={() => zoomSmooth(size.current.w / 2, size.current.h / 2, 1.5)}
        onZoomOut={() => zoomSmooth(size.current.w / 2, size.current.h / 2, 1 / 1.5)}
        onFit={refit}
        onFull={toggleFull}
      />
      {hp && hover !== null && (
        <div
          ref={tipRef}
          className="pointer-events-none absolute left-0 top-0 z-10 rounded border border-line-strong bg-white px-2 py-1.5 text-[12px] shadow-md leading-snug will-change-transform"
        >
          <div className="font-semibold">
            {hp.piece_id}{" "}
            <span className="font-normal text-muted">
              cỡ {hp.size}, bộ {hp.set_id}
            </span>
          </div>
          <div className="text-muted">
            Góc {hp.rotation ?? 0}° {p.locked?.has(hover) ? "· đã khóa" : ""}
          </div>
          <div className="font-mono text-[11px] text-muted">
            {Math.round(boxes[hover].x1 - boxes[hover].x0)} × {Math.round(boxes[hover].y1 - boxes[hover].y0)} mm · x{" "}
            {Math.round(boxes[hover].x0)}, y {Math.round(boxes[hover].y0)}
          </div>
        </div>
      )}
    </div>
  );
}
