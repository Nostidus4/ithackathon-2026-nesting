/* Shared recharts styling: hairline grid, mono ticks, square ink tooltip. */
import type { ReactNode } from "react";

export const AX = {
  stroke: "var(--line-strong)", tickLine: false, axisLine: false,
  tick: { fill: "var(--muted)", fontSize: 11.5, fontFamily: "JetBrains Mono Variable, ui-monospace, monospace" },
} as const;
export const GRID = { stroke: "var(--line)", strokeDasharray: "0", vertical: false } as const;

export interface TipRow { color?: string; label: ReactNode; value: ReactNode; dashed?: boolean }
export function TipBox({ title, rows, foot }: { title?: ReactNode; rows: TipRow[]; foot?: ReactNode }) {
  return (
    <div className="min-w-[160px] border border-[var(--ink)] bg-[var(--bg)] px-3 py-2 text-[12.5px]" style={{ boxShadow: "var(--shadow-md)" }}>
      {title && <p className="mb-1.5 font-medium text-fg">{title}</p>}
      <ul className="space-y-1">
        {rows.map((r, i) => (
          <li key={i} className="flex items-center justify-between gap-4">
            <span className="inline-flex items-center gap-1.5 text-muted">{r.color && <i className="h-2 w-2" style={{ background: r.color }} />}{r.label}</span>
            <span className="num font-semibold text-fg">{r.value}</span>
          </li>))}
      </ul>
      {foot && <p className="mt-1.5 border-t border-line pt-1.5 text-[11px] text-muted">{foot}</p>}
    </div>
  );
}
