import { useEffect, useRef, useState } from "react";
import type { Drawable } from "../types";
import { LayoutCanvas } from "./LayoutCanvas";
import { ViewStore } from "./viewStore";

/** Whole-fabric thumbnail with the current viewport rectangle; click/drag to move the camera. */
export function Minimap({ drawable, store, theme, main }: { drawable: Drawable | null; store: ViewStore; theme: "light" | "dark"; main: { w: number; h: number } }) {
  const mini = useRef(new ViewStore(store.L, store.W)).current;
  const box = useRef<HTMLDivElement>(null);
  const [v, setV] = useState(store.get());
  useEffect(() => store.subscribe(() => setV(store.get())), [store]);
  const L = store.L, W = store.W;
  // main canvas fit scale (mirrors Canvas2DRenderer.fit)
  const fit = Math.min((main.w - 36) / L, (main.h - 18 - 30 - 8) / W) || 1;
  const vw = main.w / (fit * v.k), vh = (main.h - 30) / (fit * v.k);
  const wb = box.current?.getBoundingClientRect();
  const sc = wb ? Math.min((wb.width - 4) / L, (wb.height - 4) / W) : 0;
  const ox = wb ? wb.width / 2 - (L / 2) * sc : 0, oy = wb ? wb.height / 2 - (W / 2) * sc : 0;
  const rect = { left: ox + (v.cx - vw / 2) * sc, width: vw * sc, top: oy + (W - (v.cy + vh / 2)) * sc, height: vh * sc };
  const move = (e: React.PointerEvent) => {
    if (!wb || !sc) return;
    if (e.type === "pointermove" && e.buttons !== 1) return;
    const x = (e.clientX - wb.left - ox) / sc, y = W - (e.clientY - wb.top - oy) / sc;
    store.set({ ...store.get(), cx: Math.min(L, Math.max(0, x)), cy: Math.min(W, Math.max(0, y)) });
  };
  return (
    <div ref={box} className="relative h-[52px] w-[168px] cursor-pointer overflow-hidden rounded-lg border border-line bg-surface/95 shadow-md backdrop-blur"
      onPointerDown={(e) => { (e.currentTarget as Element).setPointerCapture(e.pointerId); move(e); }} onPointerMove={move} role="img" aria-label="Bản đồ thu nhỏ của tấm vải">
      <LayoutCanvas drawable={drawable} store={mini} theme={theme} colorBy="kit" interactive={false} bare label="Bản đồ thu nhỏ" />
      {sc > 0 && <div className="pointer-events-none absolute rounded-[3px] border-2 border-kas bg-kas/10" style={{ left: rect.left, top: rect.top, width: Math.max(4, rect.width), height: Math.max(4, rect.height) }} />}
    </div>
  );
}
