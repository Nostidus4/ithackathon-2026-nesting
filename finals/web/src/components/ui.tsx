import { useEffect, type ReactNode } from "react";
import { X } from "lucide-react";
import clsx from "clsx";
import { createPortal } from "react-dom";
import { sizeColor, sizePattern } from "../colors";

export function Modal({ title, onClose, children, wide, footer }: { title: string; onClose: () => void; children: ReactNode; wide?: boolean; footer?: ReactNode }) {
  useEffect(() => { const h = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); }; window.addEventListener("keydown", h); return () => window.removeEventListener("keydown", h); }, [onClose]);
  return createPortal(
    <div className="no-print fixed inset-0 z-50 flex items-center justify-center bg-ink/40 p-4" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div role="dialog" aria-label={title} className={clsx("flex max-h-[92vh] w-full flex-col rounded-lg border border-line-strong bg-white shadow-xl", wide ? "max-w-[900px]" : "max-w-[560px]")}>
        <div className="flex items-center justify-between border-b border-line px-4 py-2.5">
          <h2 className="text-[15px] font-semibold">{title}</h2>
          <button className="btn btn-sm border-transparent" onClick={onClose} aria-label="Đóng"><X size={15} /></button>
        </div>
        <div className="scroll-thin min-h-0 flex-1 overflow-auto p-4">{children}</div>
        {footer && <div className="flex justify-end gap-2 border-t border-line px-4 py-2.5">{footer}</div>}
      </div>
    </div>,
    document.body
  );
}

export function Seg<T extends string | number>({ value, options, onChange, size = "md" }: { value: T; options: { v: T; label: string; title?: string }[]; onChange: (v: T) => void; size?: "sm" | "md" }) {
  return (
    <div className="inline-flex overflow-hidden rounded border border-line-strong bg-white" role="group">
      {options.map((o, i) => (
        <button key={String(o.v)} title={o.title} onClick={() => onChange(o.v)} aria-pressed={o.v === value}
          className={clsx("font-medium transition-colors", size === "sm" ? "px-2 py-1 text-[12px]" : "px-2.5 py-1.5 text-[13px]", i > 0 && "border-l border-line-strong", o.v === value ? "bg-accent text-white" : "hover:bg-surface2")}>{o.label}</button>
      ))}
    </div>
  );
}

export function Badge({ kind, children }: { kind: "good" | "bad" | "warn" | "info" | "neutral"; children: ReactNode }) {
  const c = { good: "bg-good-soft text-good", bad: "bg-bad-soft text-bad", warn: "bg-warn-soft text-warn", info: "bg-accent-soft text-accent", neutral: "bg-surface2 text-muted border border-line" }[kind];
  return <span className={clsx("badge", c)}>{children}</span>;
}

export function Section({ title, children, aside, id }: { title: string; children: ReactNode; aside?: ReactNode; id?: string }) {
  return (
    <section id={id} className="border-b border-line px-4 py-3">
      <div className="mb-2 flex items-center justify-between"><h3 className="h-sec">{title}</h3>{aside}</div>
      {children}
    </section>
  );
}

export const fmt = (n: number, d = 2) => (isFinite(n) ? n.toLocaleString("vi-VN", { minimumFractionDigits: d, maximumFractionDigits: d }) : "–");
export const fmtInt = (n: number) => n.toLocaleString("vi-VN");

const PAT: Record<string, string> = {
  none: "none",
  lines: "repeating-linear-gradient(0deg, transparent 0 2px, rgba(15,26,34,.55) 2px 3px)",
  dots: "radial-gradient(rgba(15,26,34,.6) 1px, transparent 1.2px) 0 0/4px 4px",
  grid: "linear-gradient(90deg, rgba(15,26,34,.5) 1px, transparent 1px) 0 0/4px 4px, linear-gradient(rgba(15,26,34,.5) 1px, transparent 1px) 0 0/4px 4px",
};
/** Size swatch: colour plus a pattern, so sizes stay distinguishable without colour vision. */
export function SizeSwatch({ size, className }: { size: string; className?: string }) {
  return <span aria-hidden className={clsx("mr-1 inline-block h-3 w-3 border border-ink/50 align-[-1px]", className)} style={{ backgroundColor: sizeColor(size), backgroundImage: PAT[sizePattern(size)] }} />;
}
