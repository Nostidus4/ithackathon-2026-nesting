import type { ReactNode } from "react";

export function Card({ title, sub, children, className = "", right }: { title?: ReactNode; sub?: ReactNode; children: ReactNode; className?: string; right?: ReactNode }) {
  return (
    <section className={`card ${className}`}>
      {(title || right) && (
        <header className="card-h">
          <div><h3>{title}</h3>{sub && <p className="sub">{sub}</p>}</div>
          {right}
        </header>
      )}
      {children}
    </section>
  );
}
export function Seg<T extends string>({ value, options, onChange, label }: { value: T; options: { v: T; l: string }[]; onChange: (v: T) => void; label: string }) {
  return (
    <div className="seg" role="group" aria-label={label}>
      {options.map((o) => (
        <button key={o.v} className={o.v === value ? "on" : ""} aria-pressed={o.v === value} onClick={() => onChange(o.v)}>{o.l}</button>
      ))}
    </div>
  );
}
export function Field({ label, children }: { label: string; children: ReactNode }) {
  return <label className="field"><span>{label}</span>{children}</label>;
}
export function Note({ children, kind = "info" }: { children: ReactNode; kind?: "info" | "warn" }) {
  return <div className={`note ${kind}`} role="note">{children}</div>;
}
export function Kpi({ label, value, sub, color }: { label: string; value: string; sub?: ReactNode; color?: string }) {
  return (
    <div className="kpi">
      <div className="kpi-l">{color && <i style={{ background: color }} />}{label}</div>
      <div className="kpi-v">{value}</div>
      {sub && <div className="kpi-s">{sub}</div>}
    </div>
  );
}
