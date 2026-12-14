import { Pause, Play, RotateCcw } from "lucide-react";
import { tOf, uOf, type TimeAxis } from "./replay";
import { cn } from "../lib/utils";

const TICKS = [0.01, 0.1, 1, 10, 100, 1000];
/** Step curve n(t) with a log-time axis; marks are the real commits. */
export function CommitCurve({ commits, axis, ub, u, height = 84, label, onPick }: { commits: [number, number][]; axis: TimeAxis; ub: number; u?: number | null; height?: number; label: string; onPick?: (u: number) => void }) {
  const W = 640, H = height, l = 28, r = 8, t = 8, b = 18;
  const X = (tt: number) => l + uOf(axis, tt) * (W - l - r), Y = (n: number) => t + (1 - n / Math.max(1, ub)) * (H - t - b);
  let d = ""; let best = 0; const pts: [number, number][] = [];
  for (const [tt, n] of commits) { if (n <= best) continue; d += d ? `H${X(tt)}V${Y(n)}` : `M${X(tt)} ${Y(n)}`; best = n; pts.push([tt, n]); }
  if (d) d += `H${W - r}`;
  return (
    <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label={label} style={{ display: "block" }}
      onClick={onPick ? (e) => { const b0 = e.currentTarget.getBoundingClientRect(); const x = ((e.clientX - b0.left) / b0.width) * W; onPick(Math.min(1, Math.max(0, (x - l) / (W - l - r)))); } : undefined}>
      <line x1={l} x2={W - r} y1={Y(ub)} y2={Y(ub)} stroke="var(--good)" strokeDasharray="4 3" opacity={0.7} />
      <text x={l - 4} y={Y(ub) + 3.5} textAnchor="end" fontSize={10} fill="var(--good)" className="tnum">{ub}</text>
      <text x={l - 4} y={Y(0) + 3.5} textAnchor="end" fontSize={10} fill="var(--muted)">0</text>
      {TICKS.filter((x) => x >= axis.t0 && x <= axis.t1).map((x) => (
        <g key={x}><line x1={X(x)} x2={X(x)} y1={t} y2={H - b} stroke="var(--line)" /><text x={X(x)} y={H - 4} textAnchor="middle" fontSize={10} fill="var(--muted)" className="tnum">{x} s</text></g>))}
      <path d={d} fill="none" stroke="var(--kas)" strokeWidth={2} />
      {pts.map(([tt, n], i) => <circle key={i} cx={X(tt)} cy={Y(n)} r={3} fill="var(--kas)" stroke="var(--surface)" strokeWidth={1}><title>{`${tt} s: n = ${n}`}</title></circle>)}
      {u != null && <line x1={l + u * (W - l - r)} x2={l + u * (W - l - r)} y1={t - 2} y2={H - b} stroke="var(--text)" strokeWidth={1.5} />}
    </svg>
  );
}

export interface ReplayBarProps {
  axis: TimeAxis; commits: [number, number][]; ub: number; u: number; setU: (u: number) => void; playing: boolean; toggle: () => void;
  nNow: number; real: boolean; fixture?: boolean; extra?: string; disabled?: boolean;
}
export function ReplayBar(p: ReplayBarProps) {
  const t = tOf(p.axis, p.u);
  return (
    <div className="flex flex-col gap-1.5 sm:flex-row sm:items-center sm:gap-4" data-testid="replay-bar">
      <div className="flex items-center gap-2">
        <button className="btn btn-primary btn-icon h-10 w-10" onClick={p.toggle} aria-label={p.playing ? "Tạm dừng replay" : "Phát replay"} disabled={p.disabled}>{p.playing ? <Pause className="h-4 w-4" /> : p.u >= 1 ? <RotateCcw className="h-4 w-4" /> : <Play className="h-4 w-4" />}</button>
        <div className="w-[104px] leading-tight sm:w-[120px]"><p className="tnum text-[17px] font-semibold" data-testid="replay-n">{p.nNow} <span className="text-xs font-normal text-muted">/ {p.ub} kit</span></p><p className="tnum text-xs text-muted">t = {t < 1 ? t.toFixed(3) : t.toFixed(2)} s</p></div>
      </div>
      <div className="min-w-0 flex-1">
        <CommitCurve commits={p.commits} axis={p.axis} ub={p.ub} u={p.u} onPick={p.setU} height={64} label="Số kit theo thời gian (trục thời gian log), mỗi chấm là một commit của solver" />
        <input type="range" min={0} max={1000} value={Math.round(p.u * 1000)} onChange={(e) => p.setU(+e.target.value / 1000)} aria-label="Thời điểm replay (thang log)"
          className="-mt-1 h-5 w-full accent-[var(--kas)]" />
      </div>
      <div className="flex shrink-0 flex-wrap items-center gap-1.5 sm:w-[210px] sm:flex-col sm:items-start">
        <span className={cn("chip", p.real ? "" : "chip-warn")}>{p.real ? (p.fixture ? "Dữ liệu thử (fixture), KHÔNG phải kết quả thật" : "Replay thật của solver") : "Chưa có snapshot thật"}</span>
        {p.extra && <span className="text-[11px] leading-snug text-muted">{p.extra}</span>}
      </div>
    </div>
  );
}
