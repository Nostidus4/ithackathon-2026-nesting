/* Editorial charts: monochrome ink + one signal orange for KAS, direct labels, italic annotations, no legends. Pure SVG. */
import { useState, type ReactNode } from "react";
import { roi, vd, type Product } from "../lib/product";
import { cn } from "../lib/utils";

const MONO = "JetBrains Mono Variable, ui-monospace, monospace";
const SANS = "Archivo Variable, system-ui, sans-serif";
const SERIF = "Newsreader Variable, Georgia, serif";

export interface FairT { T: number; kas_nub: number; sparrow_nub: number; wins: number; ties: number; losses: number; paired: number }

/** n/UB vs time budget (log x): KAS orange, sparrow ink-grey, direct end labels, two annotations. */
export function FairLine({ rows, className, compact }: { rows: FairT[]; className?: string; compact?: boolean }) {
  if (!rows.length) return null;
  const w = 640, h = compact ? 300 : 340, m = { l: 44, r: 104, t: 28, b: 38 };
  const Ts = rows.map((r) => r.T), t0 = Math.min(...Ts), t1 = Math.max(...Ts);
  const lo = Math.floor((Math.min(...rows.map((r) => r.sparrow_nub)) - 0.015) * 100) / 100, hi = Math.ceil((Math.max(...rows.map((r) => r.kas_nub)) + 0.015) * 100) / 100;
  const x = (T: number) => m.l + (t1 === t0 ? 0.5 : (Math.log(T) - Math.log(t0)) / (Math.log(t1) - Math.log(t0))) * (w - m.l - m.r);
  const y = (v: number) => m.t + ((hi - v) / (hi - lo)) * (h - m.t - m.b);
  const ticks: number[] = []; for (let v = Math.ceil(lo * 20) / 20; v <= hi + 1e-9; v += 0.05) ticks.push(+v.toFixed(2));
  const path = (k: "kas_nub" | "sparrow_nub") => rows.map((r, i) => `${i ? "L" : "M"}${x(r.T)} ${y(r[k])}`).join("");
  const f = rows[0], l = rows[rows.length - 1];
  return (
    <svg viewBox={`0 0 ${w} ${h}`} className={cn("block h-auto w-full overflow-visible", className)} role="img"
      aria-label={`n/UB theo ngân sách thời gian: KAS ${rows.map((r) => vd(r.kas_nub, 3)).join(", ")}; sparrow ${rows.map((r) => vd(r.sparrow_nub, 3)).join(", ")}`}>
      <text x={m.l} y={12} fontFamily={SANS} fontSize={12} fill="var(--muted)">n/UB trung bình, {f.paired} bộ rập</text>
      {ticks.map((v) => <g key={v}><line x1={m.l} x2={w - m.r + 80} y1={y(v)} y2={y(v)} stroke="var(--line)" /><text x={m.l - 8} y={y(v) + 4} textAnchor="end" fontFamily={MONO} fontSize={11.5} fill="var(--muted)">{vd(v, 2)}</text></g>)}
      <line x1={m.l} x2={w - m.r + 80} y1={h - m.b} y2={h - m.b} stroke="var(--text)" />
      {rows.map((r) => <text key={r.T} x={x(r.T)} y={h - m.b + 20} textAnchor="middle" fontFamily={MONO} fontSize={11.5} fill="var(--muted)">{r.T} s</text>)}
      {/* gap band */}
      <path d={`${path("kas_nub")}${[...rows].reverse().map((r) => `L${x(r.T)} ${y(r.sparrow_nub)}`).join("")}Z`} fill="var(--kas)" opacity={0.1} />
      <path d={path("sparrow_nub")} fill="none" stroke="var(--rival-fill)" strokeWidth={2.2} />
      <path d={path("kas_nub")} fill="none" stroke="var(--kas)" strokeWidth={3} />
      {rows.map((r) => <g key={r.T}><circle cx={x(r.T)} cy={y(r.sparrow_nub)} r={3.6} fill="var(--rival-fill)" /><circle cx={x(r.T)} cy={y(r.kas_nub)} r={4.4} fill="var(--kas)" /></g>)}
      <text x={x(l.T) + 10} y={y(l.kas_nub) + 5} fontFamily={SANS} fontWeight={700} fontSize={14} fill="var(--kas-text)">KAS {vd(l.kas_nub, 3)}</text>
      <text x={x(l.T) + 10} y={y(l.sparrow_nub) + 5} fontFamily={SANS} fontWeight={700} fontSize={14} fill="var(--rival)">sparrow {vd(l.sparrow_nub, 3)}</text>
      {/* annotations */}
      <line x1={x(f.T) + 14} x2={x(f.T) + 14} y1={y(f.kas_nub) + 7} y2={y(f.sparrow_nub) - 7} stroke="var(--text)" />
      <text fontFamily={SERIF} fontStyle="italic" fontSize={15} fill="var(--text)">
        <tspan x={x(f.T) + 24} y={(y(f.kas_nub) + y(f.sparrow_nub)) / 2 - 4}>Ở {f.T} giây, KAS thắng</tspan>
        <tspan x={x(f.T) + 24} dy={19}>{f.wins}/{f.paired} bộ rập.</tspan></text>
      {rows.length > 2 && <text fontFamily={SERIF} fontStyle="italic" fontSize={15} fill="var(--muted)" textAnchor="middle">
        <tspan x={(x(rows[rows.length - 2].T) + x(l.T)) / 2 - 20} y={Math.max(y(rows[rows.length - 2].sparrow_nub), y(l.sparrow_nub)) + 36}>Sau {l.T} giây: {l.wins} thắng,</tspan>
        <tspan x={(x(rows[rows.length - 2].T) + x(l.T)) / 2 - 20} dy={19}>{l.ties} hoà, {l.losses ? `${l.losses} thua` : "không thua bộ nào"}.</tspan></text>}
    </svg>
  );
}

/** Fill-in-the-sentence ROI calculator (formula of product.business). */
export function RoiSentence({ b, className, compact, value, onChange }: {
  b: Product["business"]; className?: string; compact?: boolean;
  value?: { V: number; P: number; s: number }; onChange?: (v: { V: number; P: number; s: number }) => void;
}) {
  const d = b.defaults;
  const [own, setOwn] = useState({ V: d.V, P: d.P, s: d.s });
  const v = value ?? own, set = onChange ?? setOwn;
  const r = roi(d, v);
  const parse = (x: string) => +x.replace(/[\s. ]/g, "").replace(",", ".");
  const fmtIn = (x: number) => x.toLocaleString("vi-VN").replace(/\./g, " ");
  const presets = b.s_options.filter((o) => ["assumption", "grain", "sparrow", "traditional"].includes(o.vs));
  const uniq = presets.filter((o, i) => presets.findIndex((q) => q.value === o.value) === i).slice(0, 4);
  const tag: Record<string, string> = { assumption: "thận trọng", grain: "có canh sợi", sparrow: "so với sparrow", traditional: "so với truyền thống" };
  const pb = Number.isFinite(r.payback) ? `${vd(r.payback, 0)} ngày` : "không hoàn vốn";
  return (
    <div className={className}>
      <p className={cn("serif leading-[1.6]", compact ? "text-[21px]" : "text-[clamp(21px,2.2vw,27px)]")}>
        Xưởng cắt <input style={{ color: "var(--acc-text, var(--kas-text))", borderColor: "var(--acc, var(--kas))" }} aria-label="Vải cắt mỗi tháng (m)" className="fill-in w-[4.3em]" inputMode="numeric" value={fmtIn(v.V)} onChange={(e) => { const n = parse(e.target.value); if (Number.isFinite(n)) set({ ...v, V: n }); }} /> mét vải mỗi tháng,
        giá <input style={{ color: "var(--acc-text, var(--kas-text))", borderColor: "var(--acc, var(--kas))" }} aria-label="Giá vải (đồng/m)" className="fill-in w-[3.7em]" inputMode="numeric" value={fmtIn(v.P)} onChange={(e) => { const n = parse(e.target.value); if (Number.isFinite(n)) set({ ...v, P: n }); }} /> đồng một mét.
        Nếu KAS chỉ tiết kiệm <input style={{ color: "var(--acc-text, var(--kas-text))", borderColor: "var(--acc, var(--kas))" }} aria-label="Tỉ lệ vải tiết kiệm (%)" className="fill-in w-[2em]" inputMode="decimal" value={vd(v.s * 100, v.s * 100 % 1 ? 1 : 0)} onChange={(e) => { const n = parse(e.target.value); if (Number.isFinite(n)) set({ ...v, s: n / 100 }); }} /> % vải,
        khoản đầu tư {vd(d.upfront / 1e6, 0)} triệu đồng sẽ hoàn vốn sau <b className="font-semibold" style={{ background: "linear-gradient(transparent 60%, var(--acc-soft, var(--kas-soft)) 60%)" }} aria-live="polite">{pb}</b>.
      </p>
      <div className="mt-4 flex flex-wrap gap-2" role="group" aria-label="Mức tiết kiệm có sẵn">
        {uniq.map((o) => (
          <button key={o.value} type="button" aria-pressed={Math.abs(v.s - o.value) < 1e-9} onClick={() => set({ ...v, s: o.value })} title={o.label}
            className={cn("rounded-full border px-3 py-1 text-[12.5px] font-medium transition-colors", Math.abs(v.s - o.value) < 1e-9 ? "border-[var(--ink)] bg-[var(--ink)] text-[var(--bg)]" : "border-[var(--line-strong)] text-muted hover:border-[var(--ink)] hover:text-fg")}>
            {vd(o.value * 100, 1)} % · {tag[o.vs]}</button>))}
      </div>
      <p className="mt-3 text-[13px] leading-relaxed text-muted">Tiết kiệm <b className="num text-fg">{vd(r.sav / 1e6, 1)} triệu</b> đồng/tháng, trừ {vd(d.cash_cost_month / 1e6, 2)} triệu chi phí điện và nhân sự. Hoàn vốn = vốn ÷ ((tiết kiệm − chi phí tiền mặt) ÷ 30).</p>
    </div>
  );
}

/** Two-column label/value list, ruled (spec-sheet style). */
export function SpecList({ rows, className }: { rows: [ReactNode, ReactNode][]; className?: string }) {
  return (
    <dl className={cn("text-[13px]", className)}>
      {rows.map(([k, v], i) => <div key={i} className="flex items-baseline justify-between gap-4 border-b border-dashed border-line py-1.5"><dt className="text-muted">{k}</dt><dd className="num text-right font-medium">{v}</dd></div>)}
    </dl>
  );
}
