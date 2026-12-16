import { Info } from "lucide-react";
import type { ReactNode } from "react";
import { Tip } from "./ui/tooltip";

export function Kpi({ label, value, sub, source, tone = "kas" }: { label: string; value: ReactNode; sub?: ReactNode; source: string; tone?: "kas" | "rival" | "good" }) {
  const c = tone === "rival" ? "var(--rival)" : tone === "good" ? "var(--good)" : "var(--kas)";
  return (
    <div className="card flex flex-col p-4">
      <div className="flex items-start justify-between gap-2">
        <p className="label-xs">{label}</p>
        <Tip content={<><b>Nguồn:</b> <span className="mono text-[11.5px] break-all">{source}</span></>}>
          <button type="button" className="-m-1 rounded p-1 text-muted hover:text-fg" aria-label={`Nguồn của ${label}`}><Info className="h-3.5 w-3.5" /></button>
        </Tip>
      </div>
      <p className="tnum mt-2 text-[30px] font-semibold leading-none tracking-tight" style={{ color: c }}>{value}</p>
      {sub && <p className="mt-2 text-[13px] leading-snug text-muted">{sub}</p>}
    </div>
  );
}

export function PageHead({ eyebrow, title, lead }: { eyebrow: string; title: ReactNode; lead?: ReactNode }) {
  return (
    <header className="max-w-3xl">
      <p className="label-xs mb-2">{eyebrow}</p>
      <h1 className="text-[28px] font-semibold leading-tight tracking-tight sm:text-[34px]">{title}</h1>
      {lead && <p className="mt-3 text-base leading-relaxed text-muted">{lead}</p>}
    </header>
  );
}

export function Src({ children }: { children: ReactNode }) {
  return <p className="mt-2 text-xs text-muted">Nguồn: <span className="mono">{children}</span></p>;
}
