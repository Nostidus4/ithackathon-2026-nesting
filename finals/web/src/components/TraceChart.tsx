import type { JobState } from "../types";
import { niceStep } from "../exporters";
import { fmt } from "./ui";

export function TraceChart({ trace, total }: { trace: JobState["trace"]; total?: number }) {
  const w = 460, h = 150, l = 38, r = 10, t = 10, b = 22;
  if (trace.length === 0) return <div className="flex h-[150px] items-center justify-center rounded border border-dashed border-line text-[12.5px] text-muted">Đồ thị hiệu suất theo thời gian sẽ hiện khi có kết quả đầu tiên.</div>;
  const tmax = Math.max(total ?? 0, trace[trace.length - 1].t, 1);
  const ys = trace.map((p) => p.efficiency); let y0 = Math.min(...ys), y1 = Math.max(...ys);
  const pad = Math.max((y1 - y0) * 0.2, 1); y0 = Math.max(0, y0 - pad); y1 = Math.min(100, y1 + pad); if (y1 - y0 < 2) y1 = y0 + 2;
  const X = (v: number) => l + (v / tmax) * (w - l - r), Y = (v: number) => t + (1 - (v - y0) / (y1 - y0)) * (h - t - b);
  const path = trace.map((p, i) => `${i ? "L" : "M"}${X(p.t).toFixed(1)},${Y(p.efficiency).toFixed(1)}`).join(" ");
  const ys_step = niceStep(y1 - y0, 4), xs_step = niceStep(tmax, 5);
  const yt: number[] = []; for (let v = Math.ceil(y0 / ys_step) * ys_step; v <= y1; v += ys_step) yt.push(v);
  const xt: number[] = []; for (let v = 0; v <= tmax; v += xs_step) xt.push(v);
  const last = trace[trace.length - 1];
  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="w-full max-h-[170px]" role="img" aria-label="Hiệu suất tốt nhất theo thời gian">
      {yt.map((v) => <g key={v}><line x1={l} x2={w - r} y1={Y(v)} y2={Y(v)} stroke="#e3e6e9" /><text x={l - 5} y={Y(v) + 3.5} textAnchor="end" fontSize="10" fill="#5a6672">{fmt(v, v % 1 ? 1 : 0)}%</text></g>)}
      {xt.map((v) => <text key={v} x={X(v)} y={h - 6} textAnchor="middle" fontSize="10" fill="#5a6672">{v}s</text>)}
      <path d={path} fill="none" stroke="#14507a" strokeWidth="2" strokeLinejoin="round" />
      <circle cx={X(last.t)} cy={Y(last.efficiency)} r="3.5" fill="#14507a" />
      <text x={Math.min(X(last.t) + 6, w - 40)} y={Y(last.efficiency) - 7} fontSize="11" fontWeight="600" fill="#14507a">{fmt(last.efficiency)}%</text>
    </svg>
  );
}
