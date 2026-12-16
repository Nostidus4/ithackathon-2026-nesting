import type { ReactNode } from "react";
import { AlertTriangle, CheckCircle2, Info, XCircle } from "lucide-react";
import { cn } from "../../lib/utils";

export function Skeleton({ className }: { className?: string }) { return <div className={cn("skeleton", className)} aria-hidden />; }

export function Callout({ kind = "info", children, className }: { kind?: "info" | "warn" | "good" | "bad"; children: ReactNode; className?: string }) {
  const Icon = kind === "warn" ? AlertTriangle : kind === "good" ? CheckCircle2 : kind === "bad" ? XCircle : Info;
  const tone = kind === "warn" ? "text-warn" : kind === "good" ? "text-good" : kind === "bad" ? "text-bad" : "text-muted";
  return (
    <div role="note" className={cn("flex gap-2.5 border-l-[3px] px-3.5 py-2.5 text-[13.5px] leading-relaxed", className)}
      style={{ borderColor: kind === "warn" ? "var(--warn)" : kind === "bad" ? "var(--bad)" : kind === "good" ? "var(--kas)" : "var(--ink)", background: kind === "warn" ? "var(--warn-soft)" : "var(--surface-2)" }}>
      <Icon className={cn("mt-0.5 h-4 w-4 shrink-0", tone)} aria-hidden />
      <div className="min-w-0">{children}</div>
    </div>
  );
}

export function Seg<T extends string>({ value, options, onChange, label, className }: { value: T; options: { v: T; l: string }[]; onChange: (v: T) => void; label: string; className?: string }) {
  return (
    <div className={cn("seg", className)} role="group" aria-label={label} onKeyDown={onArrowNav}>
      {options.map((o) => <button key={o.v} type="button" aria-pressed={o.v === value} onClick={() => onChange(o.v)}>{o.l}</button>)}
    </div>
  );
}

export function SectionHead({ eyebrow, title, lead }: { eyebrow?: string; title: ReactNode; lead?: ReactNode }) {
  return (
    <header className="max-w-3xl">
      {eyebrow && <p className="kicker mb-3">{eyebrow}</p>}
      <h2 className="serif text-[28px] font-medium leading-tight tracking-tight sm:text-[34px]">{title}</h2>
      {lead && <p className="serif mt-3 text-[18px] leading-relaxed text-muted">{lead}</p>}
    </header>
  );
}

/** Arrow-key roving for a row of buttons/links (role=tablist or group). */
export function onArrowNav(e: React.KeyboardEvent<HTMLElement>) {
  if (!["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown", "Home", "End"].includes(e.key)) return;
  const items = [...e.currentTarget.querySelectorAll<HTMLElement>("button:not([disabled]), a[href]")];
  const i = items.indexOf(document.activeElement as HTMLElement); if (i < 0) return;
  e.preventDefault();
  const j = e.key === "Home" ? 0 : e.key === "End" ? items.length - 1 : (i + (e.key === "ArrowLeft" || e.key === "ArrowUp" ? -1 : 1) + items.length) % items.length;
  items[j].focus();
  if (items[j].tagName === "BUTTON") items[j].click();
}

