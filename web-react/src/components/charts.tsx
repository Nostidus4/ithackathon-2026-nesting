import { useEffect, useRef } from "react";
import { animate } from "framer-motion";
import { useApp } from "../lib/app";
import { cn } from "../lib/utils";
import { fmt, roleVar } from "../lib/data";
import type { Method, Summary } from "../types";

/** Number that counts up once on mount (final value is always the real text if motion is reduced). */
export function CountUp({ value, digits = 3, className, duration = 0.9, format }: { value: number; digits?: number; className?: string; duration?: number; format?: (v: number) => string }) {
  const { reduceMotion } = useApp();
  const ref = useRef<HTMLSpanElement>(null);
  const f = format ?? ((v: number) => v.toFixed(digits));
  useEffect(() => {
    const el = ref.current; if (!el) return;
    if (reduceMotion) { el.textContent = f(value); return; }
    const c = animate(0, value, { duration, ease: [0.16, 1, 0.3, 1], onUpdate: (v) => { el.textContent = f(v); } });
    return () => c.stop();
  }, [value, reduceMotion]); // eslint-disable-line react-hooks/exhaustive-deps
  return <span ref={ref} className={cn("tnum", className)}>{f(value)}</span>;
}

export interface BarRow { key: string; label: string; value: number; role: string; note?: string; count?: number; strong?: boolean; faint?: boolean }
/** Ranking bars: colour = ROLE (KAS blue, sparrow orange, baseline grey). Axis is cut at `min`, which is printed. */
export function BarList({ rows, min = 0.7, floorRows = [], onPick, reveal = true, activeKey }: { rows: BarRow[]; min?: number; floorRows?: BarRow[]; onPick?: (k: string) => void; reveal?: boolean; activeKey?: string | null }) {
  const maxV = Math.max(...rows.map((r) => r.value));
  const max = Math.max(min + 0.05, Math.ceil((maxV + 0.005) * 20) / 20);
  return (
    <div>
      <ul className="space-y-2.5" role="list">
        {rows.map((r, i) => {
          const w = Math.max(0, (r.value - min) / (max - min));
          const Tag = onPick ? "button" : "div";
          return (
            <li key={r.key}>
              <Tag type={onPick ? "button" : undefined} onClick={onPick ? () => onPick(r.key) : undefined}
                className={cn("grid w-full grid-cols-[minmax(88px,150px)_1fr_auto] items-center gap-3 rounded-lg text-left sm:grid-cols-[170px_1fr_auto]", onPick && "hover:bg-surface2", activeKey === r.key && "bg-surface2")}>
                <span className={cn("truncate text-[13.5px]", r.strong ? "font-semibold" : "text-muted", r.faint && "opacity-80")}>{r.label}</span>
                <span className="relative h-5 overflow-hidden rounded-md bg-surface2" aria-hidden>
                  <span className="absolute inset-y-0 left-0 rounded-md"
                    style={{ width: reveal ? `${w * 100}%` : "0%", background: roleVar(r.role), opacity: r.strong ? 1 : 0.55, transition: `width .8s cubic-bezier(.16,1,.3,1) ${i * 70}ms` }} />
                </span>
                <span className={cn("tnum w-[84px] text-right text-[14px]", r.strong ? "font-semibold" : "text-muted")}>{fmt(r.value)}{r.count != null && <span className="ml-1 text-[11px] font-normal text-muted">({r.count})</span>}</span>
              </Tag>
              {r.note && <p className="ml-0 mt-0.5 pl-0 text-xs text-muted sm:pl-[182px]">{r.note}</p>}
            </li>
          );
        })}
      </ul>
      <p className="mt-3 flex items-center gap-2 text-xs text-muted"><span aria-hidden className="inline-block h-px w-6 border-t border-dashed border-muted" />Trục cắt tại {min.toFixed(2)}: độ dài thanh chỉ so sánh được giữa các dòng, không phải tỉ lệ so với 0.</p>
      {floorRows.map((r) => <p key={r.key} className="mt-1 text-xs text-muted">Mốc sàn ({r.label}): <b className="tnum text-fg">{fmt(r.value)}</b>, nằm dưới trục.</p>)}
    </div>
  );
}

export interface DumbRow { id: string; a: number; b: number; label: string; ub: number; na: number; nb: number }
/** Per-instance dumbbell. Position encodes n/UB, line colour is only a hint (labels carry n). */
export function Dumbbell({ rows, A, B, s, onRow, height }: { rows: DumbRow[]; A: Method; B: Method; s: Summary; onRow?: (id: string) => void; height?: number }) {
  const rh = height ?? 22, top = 30, left = 92, W = 500, right = 14;
  const H = top + rows.length * rh + 26;
  const vals = rows.flatMap((r) => [r.a, r.b]);
  const maxv = Math.min(1, Math.max(...vals) + 0.02), lo = Math.floor((Math.min(...vals) - 0.02) * 20) / 20;
  const X = (v: number) => left + ((v - lo) / (maxv - lo)) * (W - left - right);
  const ticks: number[] = []; for (let t = Math.ceil(lo * 20) / 20; t <= maxv + 1e-9; t += 0.05) ticks.push(+t.toFixed(2));
  const ca = roleVar(A.role), cb = roleVar(B.role);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label={`n/UB từng instance: ${A.short_label} so với ${B.short_label}`} style={{ display: "block" }}>
      {ticks.map((t) => (<g key={t}><line x1={X(t)} x2={X(t)} y1={top - 8} y2={H - 22} stroke="var(--line)" /><text x={X(t)} y={top - 14} textAnchor="middle" fontSize={10.5} fill="var(--muted)" className="tnum">{t.toFixed(2)}</text></g>))}
      {maxv >= 0.995 && <><line x1={X(1)} x2={X(1)} y1={top - 8} y2={H - 22} stroke="var(--good)" strokeDasharray="4 3" /><text x={X(1)} y={H - 8} textAnchor="middle" fontSize={10.5} fill="var(--good)">UB</text></>}
      {rows.map((r, i) => {
        const y = top + i * rh + rh / 2; const col = r.a > r.b ? "var(--good)" : r.a < r.b ? "var(--bad)" : "var(--muted)";
        return (
          <g key={r.id} style={{ cursor: onRow ? "pointer" : undefined }} onClick={onRow ? () => onRow(r.id) : undefined}>
            <rect x={0} y={y - rh / 2} width={W} height={rh} fill="transparent" />
            <text x={left - 8} y={y + 3.5} textAnchor="end" fontSize={10} fill="var(--text)" className="mono">{r.label}</text>
            <line x1={X(r.a)} x2={X(r.b)} y1={y} y2={y} stroke={col} strokeWidth={2.5} opacity={0.65} />
            <circle cx={X(r.b)} cy={y} r={4.5} fill={cb} stroke="var(--surface)" strokeWidth={1.5}><title>{`${B.short_label}: n=${r.nb}/${r.ub} (${r.b.toFixed(3)})`}</title></circle>
            <circle cx={X(r.a)} cy={y} r={5.5} fill={ca} stroke="var(--surface)" strokeWidth={1.5}><title>{`${A.short_label}: n=${r.na}/${r.ub} (${r.a.toFixed(3)})`}</title></circle>
          </g>
        );
      })}
    </svg>
  );
}
export function Legend({ items }: { items: { color: string; label: string; ring?: boolean }[] }) {
  return <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted">{items.map((i) => <span key={i.label} className="inline-flex items-center gap-1.5"><i className="inline-block h-2.5 w-2.5 rounded-full" style={{ background: i.color }} />{i.label}</span>)}</div>;
}
