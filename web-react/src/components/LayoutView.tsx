import { memo, useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { Drawable } from "../types";
import { kitColor, typeColor } from "../data";

export interface View { k: number; tx: number; ty: number }
export const HOME: View = { k: 1, tx: 0, ty: 0 };

const Pieces = memo(function Pieces({ dr, colorBy, hide }: { dr: Drawable; colorBy: "kit" | "type"; hide: number }) {
  return (
    <g stroke="var(--piece-stroke)" strokeWidth={1.2} vectorEffect="non-scaling-stroke">
      <defs>
        {dr.defs.map((d, i) => d.d ? <path key={i} id={`d${hide}_${i}`} d={d.d} /> : <circle key={i} id={`d${hide}_${i}`} r={d.r} />)}
      </defs>
      {dr.items.map((it, i) => (
        <use key={i} href={`#d${hide}_${it.type}`} data-i={i}
          transform={`translate(${it.x} ${it.y}) rotate(${it.deg.toFixed(3)})`}
          fill={colorBy === "kit" ? kitColor(it.kit) : typeColor(it.type)} />
      ))}
    </g>
  );
});

interface Props {
  dr: Drawable; colorBy: "kit" | "type"; showBlocks: boolean; uid: number;
  view: View; setView: (v: View) => void; title: string;
}

export function LayoutView({ dr, colorBy, showBlocks, uid, view, setView, title }: Props) {
  const ref = useRef<SVGSVGElement>(null);
  const [hover, setHover] = useState<{ i: number; x: number; y: number } | null>(null);
  const drag = useRef<{ x: number; y: number; tx: number; ty: number } | null>(null);
  const { L, W } = dr;
  const PAD = 170;
  const vb = `${-PAD} ${-PAD} ${L + 2 * PAD} ${W + 2 * PAD}`;

  const toSvg = useCallback((cx: number, cy: number) => {
    const s = ref.current!; const pt = s.createSVGPoint(); pt.x = cx; pt.y = cy;
    const m = s.getScreenCTM()!.inverse(); const p = pt.matrixTransform(m);
    return { x: p.x, y: p.y };
  }, []);

  const viewRef = useRef(view); viewRef.current = view;
  useEffect(() => {
    const el = ref.current; if (!el) return;
    const onWheel = (e: WheelEvent) => {
      e.preventDefault();
      const v = viewRef.current; const p = toSvg(e.clientX, e.clientY);
      const k2 = Math.min(40, Math.max(1, v.k * Math.exp(-e.deltaY * 0.0015)));
      // keep point under cursor fixed: p = v.t + v.k*q  ->  t2 = p - k2*q
      const qx = (p.x - v.tx) / v.k, qy = (p.y - v.ty) / v.k;
      setView(k2 === 1 ? HOME : { k: k2, tx: p.x - k2 * qx, ty: p.y - k2 * qy });
    };
    el.addEventListener("wheel", onWheel, { passive: false });
    return () => el.removeEventListener("wheel", onWheel);
  }, [toSvg, setView]);

  const onDown = (e: React.PointerEvent) => {
    (e.currentTarget as Element).setPointerCapture(e.pointerId);
    drag.current = { x: e.clientX, y: e.clientY, tx: view.tx, ty: view.ty };
  };
  const onMove = (e: React.PointerEvent) => {
    if (drag.current) {
      const s = ref.current!; const r = s.getBoundingClientRect();
      const scale = (L + 2 * PAD) / r.width;
      setView({ ...view, tx: drag.current.tx + (e.clientX - drag.current.x) * scale, ty: drag.current.ty + (e.clientY - drag.current.y) * scale });
      return;
    }
    const t = e.target as Element;
    const i = t.getAttribute?.("data-i");
    if (i !== null && i !== undefined) setHover({ i: +i, x: e.clientX, y: e.clientY });
    else if (hover) setHover(null);
  };
  const onUp = () => { drag.current = null; };

  const hi = hover ? dr.items[hover.i] : null;
  const hd = hi ? dr.defs[hi.type] : null;
  const tail = Math.max(0, L - dr.xmax);
  const tr = `translate(${view.tx} ${view.ty}) scale(${view.k})`;
  const ticks = useMemo(() => { const t = []; for (let x = 0; x <= L; x += 500) t.push(x); return t; }, [L]);

  const zoomBtn = (f: number) => () => {
    const c = { x: L / 2, y: W / 2 }; const v = view;
    const k2 = Math.min(40, Math.max(1, v.k * f));
    const qx = (c.x - v.tx) / v.k, qy = (c.y - v.ty) / v.k;
    setView(k2 === 1 ? HOME : { k: k2, tx: c.x - k2 * qx, ty: c.y - k2 * qy });
  };

  return (
    <div className="lv">
      <svg ref={ref} viewBox={vb} role="img" aria-label={title}
        onPointerDown={onDown} onPointerMove={onMove} onPointerUp={onUp} onPointerLeave={() => { onUp(); setHover(null); }}
        style={{ cursor: drag.current ? "grabbing" : "grab", touchAction: "none" }}>
        <defs><clipPath id={`clip${uid}`}><rect x={-PAD} y={-PAD} width={L + 2 * PAD} height={W + 2 * PAD} /></clipPath></defs>
        <rect x={0} y={0} width={L} height={W} fill="var(--sheet)" stroke="var(--sheet-stroke)" strokeWidth={3} />
        <g clipPath={`url(#clip${uid})`}>
          <g transform={tr}>
            <g transform={`translate(0 ${W}) scale(1 -1)`}>
              {tail > 0 && <rect x={dr.xmax} y={0} width={tail} height={W} fill="var(--tail)" opacity={0.55} />}
              <Pieces dr={dr} colorBy={colorBy} hide={uid} />
              {hi && (hd?.d
                ? <path d={hd.d} transform={`translate(${hi.x} ${hi.y}) rotate(${hi.deg})`} fill="none" stroke="var(--hover)" strokeWidth={3} vectorEffect="non-scaling-stroke" pointerEvents="none" />
                : <circle r={hd?.r} cx={hi.x} cy={hi.y} fill="none" stroke="var(--hover)" strokeWidth={3} vectorEffect="non-scaling-stroke" pointerEvents="none" />)}
              <line x1={dr.xmax} x2={dr.xmax} y1={-20} y2={W + 20} stroke="var(--accent)" strokeWidth={2} strokeDasharray="14 8" vectorEffect="non-scaling-stroke" pointerEvents="none" />
              {showBlocks && dr.blocks?.map((b, i) => (
                <line key={i} x1={b[1]} x2={b[1]} y1={0} y2={W} stroke="var(--block)" strokeWidth={1.5} strokeDasharray="6 5" vectorEffect="non-scaling-stroke" pointerEvents="none" />
              ))}
            </g>
          </g>
        </g>
        {ticks.map((x) => (
          <g key={x} pointerEvents="none">
            <line x1={x} x2={x} y1={W} y2={W + 22} stroke="var(--muted)" strokeWidth={2} />
            <text x={x} y={W + 84} textAnchor="middle" fontSize={56} fill="var(--muted)">{x}</text>
          </g>
        ))}
        <text x={-22} y={W} fontSize={56} fill="var(--muted)" textAnchor="end" pointerEvents="none">0</text>
        <text x={-22} y={50} fontSize={56} fill="var(--muted)" textAnchor="end" pointerEvents="none">{W}</text>
      </svg>
      <div className="lv-ctl">
        <button className="btn sm" onClick={zoomBtn(1.6)} aria-label="Phóng to">+</button>
        <button className="btn sm" onClick={zoomBtn(1 / 1.6)} aria-label="Thu nhỏ">−</button>
        <button className="btn sm" onClick={() => setView(HOME)} aria-label="Đặt lại khung nhìn">⟲</button>
      </div>
      {hi && hd && hover && (
        <div className="tip" style={{ left: hover.x + 14, top: hover.y + 14 }}>
          <b>{hi.label ?? hd.id}</b> · bộ #{hi.kit}<br />
          loại #{hi.type} · diện tích {Math.round(hd.area).toLocaleString("vi-VN")} mm²<br />
          góc xoay {((hi.deg % 360) + 360) % 360 < 0.01 ? "0" : (((hi.deg % 360) + 360) % 360).toFixed(1)}° · tâm ({hi.x.toFixed(0)}, {hi.y.toFixed(0)})
        </div>
      )}
    </div>
  );
}
