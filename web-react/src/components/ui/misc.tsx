import type { ReactNode } from "react";
import { AlertTriangle, CheckCircle2, Info, XCircle } from "lucide-react";
import { cn } from "../../lib/utils";

export function Skeleton({ className }: { className?: string }) { return <div className={cn("skeleton", className)} aria-hidden />; }

export function Callout({ kind = "info", children, className }: { kind?: "info" | "warn" | "good" | "bad"; children: ReactNode; className?: string }) {
  const Icon = kind === "warn" ? AlertTriangle : kind === "good" ? CheckCircle2 : kind === "bad" ? XCircle : Info;
  const tone = kind === "warn" ? "text-warn" : kind === "good" ? "text-good" : kind === "bad" ? "text-bad" : "text-muted";
  return (
    <div role="note" className={cn("flex gap-2.5 rounded-xl border border-line bg-surface2 px-3.5 py-3 text-[13px] leading-relaxed", className)}
      style={kind === "warn" ? { background: "var(--warn-soft)", borderColor: "transparent" } : undefined}>
      <Icon className={cn("mt-0.5 h-4 w-4 shrink-0", tone)} aria-hidden />
      <div className="min-w-0">{children}</div>
    </div>
  );
}

export function Seg<T extends string>({ value, options, onChange, label, className }: { value: T; options: { v: T; l: string }[]; onChange: (v: T) => void; label: string; className?: string }) {
  return (
    <div className={cn("seg", className)} role="group" aria-label={label}>
      {options.map((o) => <button key={o.v} type="button" aria-pressed={o.v === value} onClick={() => onChange(o.v)}>{o.l}</button>)}
    </div>
  );
}

export function SectionHead({ eyebrow, title, lead }: { eyebrow?: string; title: ReactNode; lead?: ReactNode }) {
  return (
    <header className="max-w-3xl">
      {eyebrow && <p className="label-xs mb-3">{eyebrow}</p>}
      <h2 className="text-[28px] font-semibold leading-tight tracking-tight sm:text-[34px]">{title}</h2>
      {lead && <p className="mt-3 text-base leading-relaxed text-muted">{lead}</p>}
    </header>
  );
}
