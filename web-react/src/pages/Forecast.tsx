import { useMemo, useState } from "react";
import { Area, Bar, BarChart, CartesianGrid, Cell, ComposedChart, ErrorBar, LabelList, Line, ReferenceLine, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis } from "recharts";
import { BrainCircuit, Lock } from "lucide-react";
import { useApp } from "../lib/app";
import { useProduct, vd, vp, type Product } from "../lib/product";
import { Card, CardHead, Expander, Legend, MiniBars, Page, PageError, PageHeader, PageLoading, Pill, Stat } from "../components/ds";
import { AX, GRID, TipBox } from "../components/chart";
import { Tip } from "../components/ui/tooltip";

const ORANGE = "var(--rival-fill)", BLUE = "var(--kas)", GOOD = "var(--good)", GREY = "var(--base-fill)";
const MODELS: [string, string][] = [["const", "Hằng số"], ["raw_nt", "n(t) thô"], ["feat_only", "Chỉ đặc trưng rập"], ["two_stage", "Hai bước (t = 5 s)"]];

export default function Forecast() {
  const { reduceMotion } = useApp();
  const { p, err } = useProduct();
  if (err) return <PageError msg={err} />;
  if (!p) return <PageLoading />;
  const f = p.forecast, fr = f.fresh150.status === "ready" ? f.fresh150.result ?? null : null;
  const ev = f.eval200;
  const ex = fr ? fr.two_stage.exact : ev.two_stage_2s.exact;
  const mape = fr ? fr.two_stage.MAPE.v : ev.two_stage_2s.mape.v;
  const g90 = fr?.gating["0.90"], g85 = fr?.gating["0.85"];
  const safe = fr?.headline_no_shortfall?.safe_alpha5;
  const anim = !reduceMotion;
  return (
    <Page>
      <PageHeader icon={BrainCircuit} title="Dự báo tiêu hao vải" sub="Biết số bộ và lượng vải trước khi xếp sơ đồ — mô hình đóng băng, chấm một lần trên 150 instance mới."
        actions={fr && <Tip content={<>SHA-256 của mô hình đóng băng: <span className="mono text-[11px]">{String(fr.meta.sha256_v2)}</span></>}><span><Pill tone="kas"><Lock className="h-3 w-3" />đóng băng · <span className="mono">{String(fr.meta.sha256_v2).slice(0, 8)}</span></Pill></span></Tip>} />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Stat label={`Đúng số bộ${fr ? " · fresh150" : ""}`} value={vp(ex.v, 0)} tone="rival" source={f.fresh150.source ?? ev.source}
          sub={<>CI95 [{vp(ex.lo, 0)}; {vp(ex.hi, 0)}] · sai ≤ 1 bộ: {fr ? vp(fr.two_stage.within1.v, 0) : "–"}</>}
          visual={fr && <MiniBars max={1} format={(v) => vp(v, 0)} rows={[{ label: "Hằng số", v: fr.const.exact.v, color: GREY }, { label: "Chỉ rập", v: fr.feat_only.exact.v, color: ORANGE }, { label: "Hai bước", v: fr.two_stage.exact.v, color: "var(--rival)", strong: true }]} />} />
        <Stat label="Sai số lượng vải (MAPE)" value={`${vd(mape, 2)}%`} tone="kas" source={f.fresh150.source ?? ev.source}
          sub={<>Chỉ đặc trưng rập (≈ 1 ms): {vd(fr ? fr.feat_only.MAPE.v : ev.feat_only.mape.v, 2)}%</>}
          visual={fr && <MiniBars format={(v) => `${vd(v, 1)}%`} rows={[{ label: "Hằng số", v: fr.const.MAPE.v, color: GREY }, { label: "Chỉ rập", v: fr.feat_only.MAPE.v, color: BLUE }, { label: "Hai bước", v: fr.two_stage.MAPE.v, color: "var(--kas-strong)", strong: true }]} />} />
        {g90 && <Stat label={`Trả lời sớm ở ${f.t_stop} s`} value={vp(g90.coverage.v, 1)} unit="đơn" tone="good" source={f.fresh150.source ?? ""}
          sub={<>đúng {vp(g90.accuracy_accepted.v, 1)} · phần còn lại chờ sơ đồ {f.t_full} s</>}
          visual={<CoverBar cov={g90.coverage.v} />} />}
        {safe && <Stat label="Mua vải không thiếu (α = 5%)" value={vp(safe.no_shortfall.v, 0)} unit="đơn" tone="good" source={f.fresh150.source ?? ""}
          sub={<>chỉ mua dư +{vd(safe.overbuy_pct.v, 2)}% · quy tắc n−1 dư +{vd(fr!.purchase_Q1000["n-1"].overbuy_pct.v, 1)}%</>}
          visual={<CoverBar cov={safe.no_shortfall.v} labels={["đủ vải", "thiếu"]} colors={[GOOD, "var(--bad)"]} />} />}
      </div>

      <div className="mt-4 grid grid-cols-12 gap-4">
        <Card className="col-span-12 lg:col-span-7">
          <CardHead title="Dự báo so với thực tế" hint={`${f.per_instance.rows.length} instance eval-200 · chỉ đặc trưng rập, dự báo trước khi chạy KAS`} source={f.per_instance.source}
            action={<Legend items={[{ color: GOOD, label: "đúng số bộ" }, { color: ORANGE, label: "lệch" }]} />} />
          <PredScatter rows={f.per_instance.rows} anim={anim} />
        </Card>
        <Card className="col-span-12 lg:col-span-5">
          <CardHead title="Sai lệch số bộ" hint="dự báo − thực tế, cùng 200 instance" source={f.per_instance.source} />
          <ErrHist rows={f.per_instance.rows} anim={anim} />
        </Card>

        {fr && <Card className="col-span-12 lg:col-span-6">
          <CardHead title="Độ phủ ↔ độ chính xác" hint={`Chỉ trả lời ở ${f.t_stop} s khi mô hình đủ chắc; nâng ngưỡng → ít đơn hơn, đúng hơn.`} source={`${f.fresh150.source}; CV: ${f.gating.source}`}
            action={<Legend items={[{ color: GOOD, label: "fresh150" }, { color: GREY, label: "CV 400 bộ", dashed: true }]} />} />
          <GateCurve p={p} anim={anim} />
        </Card>}
        {fr && <Card className="col-span-12 lg:col-span-6">
          <CardHead title="Mua vải: thiếu ↔ dư" hint="Mỗi điểm là một quy tắc mua; conformal α chọn điểm trên đường đánh đổi." source={f.fresh150.source}
            action={<Legend items={[{ color: BLUE, label: "conformal" }, { color: GREY, label: "tham chiếu" }]} />} />
          <BuyTrade p={p} anim={anim} />
        </Card>}

        <Card className="col-span-12 lg:col-span-7">
          <CardHead title="Đường học" hint="Đúng số bộ theo số bộ huấn luyện (CV lồng); dải = khoảng tin cậy." source={f.learning_curve.source}
            action={<Legend items={[{ color: ORANGE, label: "hai bước" }, { color: GREY, label: "chỉ rập" }]} />} />
          <Learning p={p} anim={anim} />
        </Card>
        {fr && <Card className="col-span-12 lg:col-span-5">
          <CardHead title="So sánh mô hình · fresh150" hint="Đúng số bộ, CI95 bootstrap" source={f.fresh150.source} />
          <CIBars rows={MODELS.filter(([k]) => fr[k]).map(([k, l]) => ({ label: l, ...fr[k].exact as { v: number; lo: number; hi: number }, strong: k === "two_stage" }))} />
        </Card>}
      </div>

      <Expander className="mt-4" title="Bảng số liệu: fresh150, CV 400 bộ, eval-200, từng instance">
        <Tables p={p} />
      </Expander>
    </Page>
  );
}

function CoverBar({ cov, labels = ["trả lời sớm", "chờ KAS"], colors = [GOOD, "var(--kas)"] }: { cov: number; labels?: string[]; colors?: string[] }) {
  return (
    <div aria-hidden>
      <div className="flex h-2 overflow-hidden rounded-full bg-surface3"><span style={{ width: `${cov * 100}%`, background: colors[0] }} /><span style={{ width: `${(1 - cov) * 100}%`, background: colors[1], opacity: 0.35 }} /></div>
      <div className="mt-1.5 flex justify-between text-[10.5px] text-muted"><span>{labels[0]}</span><span>{labels[1]} {vp(1 - cov, 0)}</span></div>
    </div>
  );
}

type Row = Product["forecast"]["per_instance"]["rows"][number];
function PredScatter({ rows, anim }: { rows: Row[]; anim: boolean }) {
  const mx = Math.ceil((Math.max(...rows.map((r) => Math.max(r.actual, r.pred_cont))) + 1) / 5) * 5;
  const mn = Math.max(0, Math.floor((Math.min(...rows.map((r) => Math.min(r.actual, r.pred_cont))) - 1) / 5) * 5);
  const data = rows.map((r) => ({ ...r, ok: r.pred === r.actual }));
  const ticks = Array.from({ length: Math.floor((mx - mn) / 5) + 1 }, (_, i) => mn + i * 5);
  return (
    <div className="h-[320px] px-2 pb-3 pt-3">
      <ResponsiveContainer>
        <ScatterChart margin={{ top: 8, right: 20, bottom: 18, left: 0 }}>
          <CartesianGrid {...GRID} vertical />
          <XAxis type="number" dataKey="actual" {...AX} domain={[mn, mx]} ticks={ticks} label={{ value: "Số bộ thực tế (KAS, 100 s)", position: "insideBottom", offset: -12, fill: "var(--muted)", fontSize: 11 }} />
          <YAxis type="number" dataKey="pred_cont" {...AX} domain={[mn, mx]} ticks={ticks} width={32} />
          <ZAxis range={[30, 30]} />
          <ReferenceLine segment={[{ x: mn, y: mn }, { x: mx, y: mx }]} stroke="var(--line-strong)" strokeDasharray="4 4" ifOverflow="hidden" />
          <Tooltip cursor={false} content={({ active, payload }) => { if (!active || !payload?.length) return null; const r = payload[0].payload as Row;
            return <TipBox title={<span className="mono">{r.set}</span>} rows={[{ label: "Thực tế", value: r.actual }, { label: "Dự báo", value: `${vd(r.pred_cont, 2)} → ${r.pred}`, color: r.pred === r.actual ? GOOD : ORANGE }, { label: "UB", value: r.ub }]} />; }} />
          <Scatter data={data.filter((d) => !d.ok)} fill={ORANGE} fillOpacity={0.75} isAnimationActive={anim} />
          <Scatter data={data.filter((d) => d.ok)} fill={GOOD} fillOpacity={0.55} isAnimationActive={anim} />
        </ScatterChart>
      </ResponsiveContainer>
    </div>
  );
}

function ErrHist({ rows, anim }: { rows: Row[]; anim: boolean }) {
  const bins = useMemo(() => { const m = new Map<number, number>(); rows.forEach((r) => m.set(r.pred - r.actual, (m.get(r.pred - r.actual) ?? 0) + 1));
    const lo = Math.min(-2, ...m.keys()), hi = Math.max(2, ...m.keys());
    return Array.from({ length: hi - lo + 1 }, (_, i) => { const d = lo + i, c = m.get(d) ?? 0; return { d: d > 0 ? `+${d}` : String(d), c, share: c / rows.length, z: d === 0 }; }); }, [rows]);
  return (
    <div className="h-[320px] px-2 pb-3 pt-3">
      <ResponsiveContainer>
        <BarChart data={bins} margin={{ top: 22, right: 12, bottom: 18, left: 0 }}>
          <CartesianGrid {...GRID} />
          <XAxis dataKey="d" {...AX} label={{ value: "bộ", position: "insideBottom", offset: -12, fill: "var(--muted)", fontSize: 11 }} />
          <YAxis {...AX} width={32} />
          <Tooltip cursor={{ fill: "var(--surface-2)" }} content={({ active, payload }) => active && payload?.length ? <TipBox title={`Lệch ${payload[0].payload.d} bộ`} rows={[{ label: "Số instance", value: payload[0].payload.c }, { label: "Tỉ lệ", value: vp(payload[0].payload.share, 1) }]} /> : null} />
          <Bar dataKey="c" radius={[4, 4, 0, 0]} isAnimationActive={anim} maxBarSize={56}>
            {bins.map((b) => <Cell key={b.d} fill={b.z ? GOOD : ORANGE} fillOpacity={b.z ? 0.9 : 0.7} />)}
            <LabelList dataKey="share" position="top" formatter={(v: number) => (v ? vp(v, 0) : "")} style={{ fill: "var(--muted)", fontSize: 11, fontFamily: "JetBrains Mono Variable" }} />
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

function GateCurve({ p, anim }: { p: Product; anim: boolean }) {
  const f = p.forecast, fr = f.fresh150.result!, cv = f.gating.rows;
  const fresh = [
    { c: 1, a: fr.two_stage.exact.v, lab: "tất cả", e: [fr.two_stage.exact.v - fr.two_stage.exact.lo, fr.two_stage.exact.hi - fr.two_stage.exact.v] },
    ...["0.85", "0.90"].map((k) => { const g = fr.gating[k]; return { c: g.coverage.v, a: g.accuracy_accepted.v, lab: `ngưỡng ${vp(+k, 0)}`, e: [g.accuracy_accepted.v - g.accuracy_accepted.lo, g.accuracy_accepted.hi - g.accuracy_accepted.v] }; }),
  ].map((d) => ({ ...d, c: d.c * 100, a: d.a * 100, e: d.e.map((x) => x * 100) }));
  const cvs = [{ c: 100, a: f.cv400.metrics.two_stage.exact * 100 }, ...["0.85", "0.9"].filter((k) => cv[k]).map((k) => ({ c: cv[k].coverage * 100, a: cv[k].acc * 100 }))];
  return (
    <div className="h-[290px] px-2 pb-3 pt-3">
      <ResponsiveContainer>
        <ComposedChart margin={{ top: 12, right: 24, bottom: 18, left: 0 }}>
          <CartesianGrid {...GRID} vertical />
          <XAxis type="number" dataKey="c" {...AX} domain={[45, 106]} ticks={[50, 60, 70, 80, 90, 100]} tickFormatter={(v) => `${v}%`} label={{ value: "Độ phủ: % đơn trả lời ở 5 s", position: "insideBottom", offset: -12, fill: "var(--muted)", fontSize: 11 }} allowDuplicatedCategory={false} />
          <YAxis type="number" dataKey="a" {...AX} domain={[72, 98]} ticks={[75, 80, 85, 90, 95]} tickFormatter={(v) => `${v}%`} width={40} />
          <Tooltip cursor={false} content={({ active, payload }) => { if (!active || !payload?.length) return null; const d = payload[0].payload; return <TipBox title={d.lab ?? "CV 400 bộ"} rows={[{ label: "Độ phủ", value: `${vd(d.c, 1)}%` }, { label: "Đúng số bộ", value: `${vd(d.a, 1)}%` }]} />; }} />
          <Line data={cvs} dataKey="a" stroke={GREY} strokeDasharray="5 4" strokeWidth={1.5} dot={{ r: 3, fill: GREY, strokeWidth: 0 }} isAnimationActive={anim} />
          <Line data={fresh} dataKey="a" stroke={GOOD} strokeWidth={2.5} dot={{ r: 5, fill: GOOD, stroke: "var(--surface)", strokeWidth: 2 }} isAnimationActive={anim}>
            <ErrorBar dataKey="e" width={5} stroke={GOOD} strokeOpacity={0.5} direction="y" />
            <LabelList dataKey="lab" position="top" offset={12} style={{ fill: "var(--good)", fontSize: 11, fontWeight: 500 }} />
          </Line>
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}

const LBL: Record<string, { dx: number; dy: number; a: "start" | "middle" | "end" }> = {
  point: { dx: 0, dy: 22, a: "middle" }, safe_alpha10: { dx: -12, dy: -10, a: "end" }, safe_alpha5: { dx: 12, dy: -10, a: "start" }, "n-1": { dx: 12, dy: 4, a: "start" },
};
function BuyTrade({ p, anim }: { p: Product; anim: boolean }) {
  const pq = p.forecast.fresh150.result!.purchase_Q1000;
  const meta: Record<string, [string, string]> = { point: ["Điểm (không đệm)", GREY], safe_alpha10: ["Conformal α = 10%", BLUE], safe_alpha5: ["Conformal α = 5%", "var(--kas-strong)"], "n-1": ["Quy tắc n−1", GREY] };
  const data = ["point", "safe_alpha10", "safe_alpha5", "n-1"].filter((k) => pq[k]).map((k) => ({ k, lab: meta[k][0], col: meta[k][1], x: pq[k].shortfall.v * 100, y: Math.max(0.03, pq[k].overbuy_pct.v), yv: pq[k].overbuy_pct.v }));
  return (
    <div className="h-[290px] px-2 pb-3 pt-3">
      <ResponsiveContainer>
        <ComposedChart margin={{ top: 12, right: 28, bottom: 18, left: 0 }}>
          <CartesianGrid {...GRID} vertical />
          <XAxis type="number" dataKey="x" {...AX} domain={[-0.5, 11]} ticks={[0, 2, 4, 6, 8, 10]} tickFormatter={(v) => `${v}%`} label={{ value: "Đơn thiếu vải", position: "insideBottom", offset: -12, fill: "var(--muted)", fontSize: 11 }} />
          <YAxis type="number" dataKey="y" {...AX} scale="log" domain={[0.03, 20]} ticks={[0.1, 1, 10]} tickFormatter={(v) => `+${String(v).replace(".", ",")}%`} width={48} allowDataOverflow />
          <Tooltip cursor={false} content={({ active, payload }) => { if (!active || !payload?.length) return null; const d = payload[0].payload; return <TipBox title={d.lab} rows={[{ label: "Đơn thiếu vải", value: `${vd(d.x, 1)}%`, color: "var(--bad)" }, { label: "Vải mua dư", value: `${d.yv >= 0 ? "+" : ""}${vd(d.yv, 2)}%` }]} foot="fresh150, Q = 1000 bộ" />; }} />
          <Line data={data} dataKey="y" stroke="var(--line-strong)" strokeWidth={1.5} dot={false} isAnimationActive={anim} legendType="none" />
          <Scatter data={data} isAnimationActive={anim} shape={(pr: any) => <g><circle cx={pr.cx} cy={pr.cy} r={7} fill={pr.payload.col} stroke="var(--surface)" strokeWidth={2} />
            <text x={pr.cx + LBL[pr.payload.k].dx} y={pr.cy + LBL[pr.payload.k].dy} textAnchor={LBL[pr.payload.k].a} fontSize={11} fill="var(--text)">{pr.payload.lab}</text></g>} />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}

function Learning({ p, anim }: { p: Product; anim: boolean }) {
  const c = p.forecast.learning_curve.curve;
  const data = c.two_stage.map((q, i) => ({ n: q.n, two: q.exact * 100, band: [q.exact_lo * 100, q.exact_hi * 100], feat: (c.feat_only[i]?.exact ?? NaN) * 100, mape: q.mape }));
  return (
    <div className="h-[280px] px-2 pb-3 pt-3">
      <ResponsiveContainer>
        <ComposedChart data={data} margin={{ top: 12, right: 24, bottom: 18, left: 0 }}>
          <CartesianGrid {...GRID} />
          <XAxis dataKey="n" {...AX} label={{ value: "Số bộ huấn luyện", position: "insideBottom", offset: -12, fill: "var(--muted)", fontSize: 11 }} />
          <YAxis {...AX} domain={[55, 90]} ticks={[60, 70, 80, 90]} tickFormatter={(v) => `${v}%`} width={40} />
          <Tooltip cursor={{ stroke: "var(--line-strong)" }} content={({ active, payload }) => { if (!active || !payload?.length) return null; const d = payload[0].payload;
            return <TipBox title={`${d.n} bộ huấn luyện`} rows={[{ color: ORANGE, label: "Hai bước", value: `${vd(d.two, 1)}%` }, { color: GREY, label: "Chỉ rập", value: `${vd(d.feat, 1)}%` }, { label: "MAPE vải (hai bước)", value: `${vd(d.mape, 2)}%` }]} />; }} />
          <Area dataKey="band" stroke="none" fill={ORANGE} fillOpacity={0.14} isAnimationActive={anim} />
          <Line dataKey="feat" stroke={GREY} strokeWidth={2} dot={{ r: 3, fill: GREY, strokeWidth: 0 }} isAnimationActive={anim} />
          <Line dataKey="two" stroke={ORANGE} strokeWidth={2.5} dot={{ r: 4, fill: ORANGE, strokeWidth: 0 }} isAnimationActive={anim} />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}

function CIBars({ rows }: { rows: { label: string; v: number; lo: number; hi: number; strong?: boolean }[] }) {
  const lo = 0.3, hi = 1;
  const X = (v: number) => `${((Math.max(lo, v) - lo) / (hi - lo)) * 100}%`;
  return (
    <div className="px-5 pb-5 pt-5">
      <ul className="space-y-4">
        {rows.map((r) => (
          <li key={r.label}>
            <div className="mb-1.5 flex items-baseline justify-between text-[12.5px]"><span className={r.strong ? "font-semibold" : "text-muted"}>{r.label}</span>
              <span className="num"><b className={r.strong ? "text-fg" : "text-muted"}>{vp(r.v, 1)}</b><span className="ml-1.5 text-[11px] text-subtle">[{vp(r.lo, 0)}; {vp(r.hi, 0)}]</span></span></div>
            <div className="relative h-3 rounded-full bg-surface2">
              <span className="absolute inset-y-0 left-0 rounded-full" style={{ width: X(r.v), background: r.strong ? "var(--rival)" : ORANGE, opacity: r.strong ? 1 : 0.45 }} />
              <span className="absolute top-1/2 h-px -translate-y-1/2" style={{ left: X(r.lo), width: `calc(${X(r.hi)} - ${X(r.lo)})`, background: "var(--text)", opacity: 0.6 }} />
              <span className="absolute top-0.5 h-2 w-px" style={{ left: X(r.lo), background: "var(--text)", opacity: 0.6 }} /><span className="absolute top-0.5 h-2 w-px" style={{ left: X(r.hi), background: "var(--text)", opacity: 0.6 }} />
            </div>
          </li>))}
      </ul>
      <div className="num mt-3 flex justify-between text-[10.5px] text-subtle"><span>30%</span><span>65%</span><span>100%</span></div>
    </div>
  );
}

function Tables({ p }: { p: Product }) {
  const f = p.forecast, fr = f.fresh150.result, ev = f.eval200, cv = f.cv400.metrics, pr = f.purchase.rows;
  const [q, setQ] = useState(""), [onlyMiss, setOnlyMiss] = useState(false);
  const rows = f.per_instance.rows.filter((r) => (!q || r.set.includes(q)) && (!onlyMiss || r.pred !== r.actual));
  const ci = (m: any, fm: (x: number) => string) => <>{fm(m.v)} <span className="text-[11px] text-muted">[{fm(m.lo)}; {fm(m.hi)}]</span></>;
  return (
    <div className="grid gap-6 lg:grid-cols-2">
      {fr && <div className="overflow-x-auto"><p className="label-xs mb-2">fresh150 (chính)</p><table className="tbl"><thead><tr><th>Mô hình</th><th className="text-right">Đúng số bộ</th><th className="text-right">MAPE vải</th><th className="text-right">MAE bộ</th></tr></thead>
        <tbody>{MODELS.filter(([k]) => fr[k]).map(([k, l]) => <tr key={k}><td>{l}</td><td className="num text-right">{ci(fr[k].exact, (x) => vp(x))}</td><td className="num text-right">{ci(fr[k].MAPE, (x) => `${vd(x, 2)}%`)}</td><td className="num text-right">{ci(fr[k].MAEn, (x) => vd(x, 2))}</td></tr>)}</tbody></table></div>}
      <div className="overflow-x-auto"><p className="label-xs mb-2">CV lồng 400 bộ</p><table className="tbl"><thead><tr><th>Mô hình</th><th className="text-right">Đúng số bộ</th><th className="text-right">MAPE vải</th><th className="text-right">MAE bộ</th></tr></thead>
        <tbody>{MODELS.filter(([k]) => cv[k]).map(([k, l]) => <tr key={k}><td>{l}</td><td className="num text-right">{vp(cv[k].exact)}</td><td className="num text-right">{vd(cv[k].mape, 2)}%</td><td className="num text-right">{vd(cv[k].mae_n, 2)}</td></tr>)}</tbody></table></div>
      <div className="overflow-x-auto"><p className="label-xs mb-2">eval-200 (thứ yếu)</p><table className="tbl"><thead><tr><th>Mô hình</th><th className="text-right">Đúng số bộ</th><th className="text-right">MAPE vải</th></tr></thead>
        <tbody>{([["const", "Hằng số", ev.const], ["feat_only", "Chỉ đặc trưng rập", ev.feat_only], ["two", "Hai bước (2 s)", ev.two_stage_2s]] as const).map(([k, l, m]) => <tr key={k}><td>{l}</td><td className="num text-right">{ci(m.exact, (x) => vp(x))}</td><td className="num text-right">{ci(m.mape, (x) => `${vd(x, 2)}%`)}</td></tr>)}</tbody></table></div>
      <div className="overflow-x-auto"><p className="label-xs mb-2">Mua vải (CV 400 bộ)</p><table className="tbl"><thead><tr><th>Quy tắc</th><th className="text-right">Đơn thiếu</th><th className="text-right">Vải dư</th><th className="text-right">Kế hoạch đúng</th></tr></thead>
        <tbody>{([["point", "Điểm"], ["conf10", "Conformal α=10%"], ["conf5", "Conformal α=5%"], ["n-1", "Quy tắc n−1"]] as const).filter(([k]) => pr[k]).map(([k, l]) => <tr key={k}><td>{l}</td><td className="num text-right">{vp(pr[k].short)}</td><td className="num text-right">+{vd(pr[k].overbuy_pct, 2)}%</td><td className="num text-right">{vp(pr[k].plan_exact)}</td></tr>)}</tbody></table></div>
      <div className="lg:col-span-2">
        <div className="mb-2 flex flex-wrap items-center gap-3"><p className="label-xs mr-auto">Từng instance (eval-200, chỉ đặc trưng rập)</p>
          <input className="sel h-8 w-44 text-[12.5px]" placeholder="Lọc set_…" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Lọc instance" />
          <label className="flex items-center gap-2 text-[12.5px]"><input type="checkbox" checked={onlyMiss} onChange={(e) => setOnlyMiss(e.target.checked)} />Chỉ dự báo sai</label><span className="num text-[11px] text-muted">{rows.length} dòng</span></div>
        <div className="scroll-thin max-h-72 overflow-auto"><table className="tbl"><thead><tr><th>Instance</th><th className="text-right">UB</th><th className="text-right">Thực tế</th><th className="text-right">Dự báo</th><th className="text-right">Lệch</th></tr></thead>
          <tbody>{rows.map((r) => <tr key={r.set}><td className="mono text-[12px]">{r.set}</td><td className="num text-right">{r.ub}</td><td className="num text-right">{r.actual}</td><td className="num text-right">{r.pred}</td><td className="num text-right" style={{ color: r.pred === r.actual ? "var(--good)" : "var(--rival)" }}>{r.pred - r.actual > 0 ? "+" : ""}{r.pred - r.actual}</td></tr>)}</tbody></table></div>
        <p className="mt-2 text-[11.5px] text-muted">{f.per_instance.model}. Tái dựng: đúng {vp(f.per_instance.check.exact_recomputed, 1)} (lưu {vp(f.per_instance.check.exact_stored, 1)}).</p>
      </div>
    </div>
  );
}
