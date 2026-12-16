/* Two real layouts of the same instance (KAS left, sparrow right) with a draggable divider, or stacked. Shared camera. */
import { useRef, useState } from "react";
import { GripVertical } from "lucide-react";
import { useApp } from "../lib/app";
import type { Drawable } from "../types";
import { LayoutCanvas } from "../viewer/LayoutCanvas";
import type { ViewStore } from "../viewer/viewStore";
import { cn } from "../lib/utils";

export function SplitCompare({ a, b, store, la, lb, mode, height }: { a: Drawable; b: Drawable; store: ViewStore; la: string; lb: string; mode: "split" | "stack"; height: number }) {
  const { theme, reduceMotion } = useApp();
  const [pct, setPct] = useState(50);
  const box = useRef<HTMLDivElement>(null);
  const drag = useRef(false);
  const setFrom = (x: number) => { const r = box.current!.getBoundingClientRect(); setPct(Math.min(98, Math.max(2, ((x - r.left) / r.width) * 100))); };
  if (mode === "stack") {
    return (
      <div className="grid grid-rows-2" style={{ height: `clamp(320px, 38vw, ${height * 1.5}px)` }}>
        {[[a, la, "var(--kas)"], [b, lb, "var(--rival-fill)"]].map(([d, l, c], i) => (
          <div key={i} className={cn("relative grid-bg", i === 0 && "border-b border-line")}>
            <LayoutCanvas drawable={d as Drawable} store={store} theme={theme} colorBy="kit" reduceMotion={reduceMotion} interactive={i === 0} label={l as string} />
            <Tag color={c as string}>{l as string}</Tag>
          </div>))}
      </div>
    );
  }
  return (
    <div ref={box} className="relative grid-bg select-none" style={{ height: `clamp(190px, 24vw, ${height}px)` }}>
      <LayoutCanvas drawable={a} store={store} theme={theme} colorBy="kit" reduceMotion={reduceMotion} label={`${la}. Kéo thanh chia để so sánh với ${lb}.`} />
      <div className="pointer-events-none absolute inset-0 bg-bg" style={{ clipPath: `inset(0 0 0 ${pct}%)` }}>
        <div className="grid-bg h-full w-full"><LayoutCanvas drawable={b} store={store} theme={theme} colorBy="kit" reduceMotion={reduceMotion} interactive={false} label={lb} /></div>
      </div>
      <Tag color="var(--kas)">{la}</Tag><Tag color="var(--rival-fill)" right>{lb}</Tag>
      <div className="absolute inset-y-0 z-10 w-0" style={{ left: `${pct}%` }}>
        <div className="absolute inset-y-0 -left-px w-0.5" style={{ background: "var(--text)", opacity: 0.75 }} />
        <div role="slider" tabIndex={0} aria-label="Vị trí thanh chia KAS | sparrow" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(pct)}
          className="absolute top-1/2 grid h-9 w-9 -translate-x-1/2 -translate-y-1/2 cursor-ew-resize touch-none place-items-center rounded-full border border-line-strong bg-surface text-fg shadow-lg"
          onPointerDown={(e) => { drag.current = true; e.currentTarget.setPointerCapture(e.pointerId); }}
          onPointerMove={(e) => { if (drag.current) setFrom(e.clientX); }}
          onPointerUp={() => { drag.current = false; }} onPointerCancel={() => { drag.current = false; }}
          onKeyDown={(e) => { if (e.key === "ArrowLeft") setPct((p) => Math.max(2, p - 5)); if (e.key === "ArrowRight") setPct((p) => Math.min(98, p + 5)); }}>
          <GripVertical className="h-4 w-4" aria-hidden />
        </div>
      </div>
    </div>
  );
}

function Tag({ children, color, right }: { children: React.ReactNode; color: string; right?: boolean }) {
  return (
    <span className={cn("pointer-events-none absolute top-3 z-[5] inline-flex items-center gap-1.5 rounded-md border border-line bg-surface/95 px-2 py-1 text-[12px] font-medium shadow-sm backdrop-blur", right ? "right-3" : "left-3")}>
      <i className="h-2 w-2 rounded-full" style={{ background: color }} />{children}
    </span>
  );
}
