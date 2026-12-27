import { useId } from "react";
import type { JobState } from "../types";
import { niceStep } from "../exporters";
import { fmt } from "./ui";
import { maxOf, minOf } from "../safe";

/** Efficiency over time. The curve draws itself on first appearance, then grows with the data. */
export function TraceChart({ trace, total }: { trace: JobState["trace"]; total?: number }) {
  const w = 460,
    h = 150,
    l = 40,
    r = 12,
    t = 12,
    b = 22;
  const cid = useId().replace(/:/g, "");
  if (trace.length === 0)
    return (
      <div className="relative grid h-[150px] place-items-center overflow-hidden rounded-md border border-dashed border-line-strong text-[12.5px] text-muted">
        <svg
          className="absolute inset-0 h-full w-full opacity-40"
          preserveAspectRatio="none"
          viewBox="0 0 100 40"
          aria-hidden
        >
          <path
            d="M2 34 C 25 30, 40 20, 98 8"
            fill="none"
            stroke="var(--line-strong)"
            strokeWidth="1.2"
            strokeDasharray="3 3"
            vectorEffect="non-scaling-stroke"
          />
        </svg>
        <span className="relative">Đường hiệu suất sẽ vẽ dần khi có kết quả đầu tiên.</span>
      </div>
    );
  const tmax = Math.max(total ?? 0, trace[trace.length - 1].t, 1);
  const ys = trace.map((p) => p.efficiency);
  let y0 = minOf(ys),
    y1 = maxOf(ys);
  const pad = Math.max((y1 - y0) * 0.2, 1);
  y0 = Math.max(0, y0 - pad);
  y1 = Math.min(100, y1 + pad);
  if (y1 - y0 < 2) y1 = y0 + 2;
  const X = (v: number) => l + (v / tmax) * (w - l - r),
    Y = (v: number) => t + (1 - (v - y0) / (y1 - y0)) * (h - t - b);
  const pts = trace.map((p) => `${X(p.t).toFixed(1)},${Y(p.efficiency).toFixed(1)}`);
  const path = pts.map((p, i) => (i ? "L" : "M") + p).join(" ");
  const base = h - b;
  const area = `${path} L${X(trace[trace.length - 1].t).toFixed(1)},${base} L${X(trace[0].t).toFixed(1)},${base} Z`;
  const ys_step = niceStep(y1 - y0, 4),
    xs_step = niceStep(tmax, 5);
  const yt: number[] = [];
  for (let v = Math.ceil(y0 / ys_step) * ys_step; v <= y1; v += ys_step) yt.push(v);
  const xt: number[] = [];
  for (let v = 0; v <= tmax; v += xs_step) xt.push(v);
  const last = trace[trace.length - 1];
  const lx = X(last.t),
    ly = Y(last.efficiency);
  return (
    <svg
      viewBox={`0 0 ${w} ${h}`}
      className="w-full max-h-[190px]"
      role="img"
      aria-label={`Hiệu suất tốt nhất theo thời gian, hiện ${fmt(last.efficiency)}%`}
    >
      <defs>
        <linearGradient id={cid + "g"} x1="0" x2="0" y1="0" y2="1">
          <stop offset="0" stopColor="var(--accent)" stopOpacity=".22" />
          <stop offset="1" stopColor="var(--accent)" stopOpacity="0" />
        </linearGradient>
        <clipPath id={cid + "c"}>
          <rect className="trace-reveal" x="0" y="0" width={w} height={h} />
        </clipPath>
      </defs>
      {yt.map((v) => (
        <g key={v}>
          <line x1={l} x2={w - r} y1={Y(v)} y2={Y(v)} stroke="var(--line)" />
          <text x={l - 6} y={Y(v) + 3.5} textAnchor="end" fontSize="10" fill="var(--muted)">
            {fmt(v, v % 1 ? 1 : 0)}%
          </text>
        </g>
      ))}
      {xt.map((v) => (
        <text key={v} x={X(v)} y={h - 6} textAnchor="middle" fontSize="10" fill="var(--muted)">
          {v}s
        </text>
      ))}
      <g clipPath={`url(#${cid}c)`}>
        <path d={area} fill={`url(#${cid}g)`} />
        <path
          d={path}
          fill="none"
          stroke="var(--accent)"
          strokeWidth="2.2"
          strokeLinejoin="round"
          strokeLinecap="round"
        />
      </g>
      <circle className="trace-pulse" cx={lx} cy={ly} r="6" fill="var(--accent)" />
      <circle cx={lx} cy={ly} r="3.6" fill="var(--accent)" stroke="var(--surface)" strokeWidth="1.5" />
      <text x={Math.min(lx + 8, w - 44)} y={Math.max(ly - 8, 12)} fontSize="11.5" fontWeight="650" fill="var(--accent)">
        {fmt(last.efficiency)}%
      </text>
    </svg>
  );
}
