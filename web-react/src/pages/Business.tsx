import { useMemo, useState } from "react";
import { Area, Bar, BarChart, CartesianGrid, Cell, ComposedChart, LabelList, Line, ReferenceDot, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Briefcase, RotateCcw } from "lucide-react";
import { useApp } from "../lib/app";
import { useProduct, vd, vtr, type Product } from "../lib/product";
import { AssumptionChip, Card, CardHead, Expander, Legend, MeasuredChip, Page, PageError, PageHeader, PageLoading, Stat, onArrowNav } from "../components/ds";
import { AX, GRID, TipBox } from "../components/chart";
import { Tip } from "../components/ui/tooltip";
import { cn } from "../lib/utils";

const tr = (d: number, k = 1) => vd(d / 1e6, k);

function Slider({ id, label, value, min, max, step, onChange, fmt, chip }: { id: string; label: string; value: number; min: number; max: number; step: number; onChange: (v: number) => void; fmt: (v: number) => string; chip?: React.ReactNode }) {
  const pct = ((Math.min(max, Math.max(min, value)) - min) / (max - min)) * 100;
  return (
    <div>
      <div className="flex items-center justify-between gap-2">
        <label htmlFor={id} className="text-[12.5px] font-medium">{label}</label>{chip ?? <AssumptionChip />}
      </div>
      <div className="mt-1 flex items-center gap-3">
        <input id={id} type="range" className="rng" min={min} max={max} step={step} value={value} onChange={(e) => onChange(+e.target.value)} style={{ ["--p" as string]: `${pct}%` }} aria-valuetext={fmt(value)} />
        <span className="num w-[92px] shrink-0 text-right text-[13px] font-semibold">{fmt(value)}</span>
      </div>
    </div>
  );
}

export default function Business() {
  const { reduceMotion } = useApp();
  const { p, err } = useProduct();
  const d = p?.business.defaults;
  const [st, setSt] = useState<Record<string, number>>({});
  const val = (k: string, def: number) => (k in st ? st[k] : def);
  const set = (k: string) => (v: number) => setSt((o) => ({ ...o, [k]: v }));
  const c = useMemo(() => {
    if (!d) return null;
    const V = val("V", d.V), P = val("P", d.P), s = val("s", d.s), cost = val("cost", d.cost_month), up = val("up", d.upfront), r = val("r", d.realisation * 100) / 100, cash = val("cash", d.cash_cost_month);
    const sav = V * s * P * r, net = sav - cost, mCash = sav - cash;
    const payback = mCash > 0 ? up / (mCash / 30) : Infinity; // days, formula of experiments/business/cost_model.py
    const horizon = Math.min(36, Math.max(12, Number.isFinite(payback) ? Math.ceil(payback / 30) + 2 : 12));
    const series = Array.from({ length: horizon + 1 }, (_, m) => ({ m, sav: sav * m, cost: up + cash * m }));
    return { V, P, s, cost, up, r, cash, sav, net, payback, horizon, series, cf12: sav * 12 - up - cash * 12, be: s * P * r > 0 ? cost / (s * P * r) : Infinity };
  }, [d, st]); // eslint-disable-line react-hooks/exhaustive-deps
  if (err) return <PageError msg={err} />;
  if (!p || !d || !c) return <PageLoading />;
  const b = p.business;
  const vsName: Record<string, string> = { traditional: "so với truyền thống", sparrow: "so với sparrow 100 s", grain: "canh sợi 0/180°", assumption: "giả định thận trọng" };
  const pbMonths = c.payback / 30;
  const anim = !reduceMotion;
  return (
    <Page>
      <PageHeader icon={Briefcase} title="Hiệu quả kinh tế" sub="Kéo các thanh trượt bằng số liệu của xưởng; tỉ lệ tiết kiệm s lấy từ phép đo của nhóm."
        actions={<button className="btn btn-sm" onClick={() => setSt({})}><RotateCcw className="h-3.5 w-3.5" />Mặc định</button>} />

      <div className="grid grid-cols-12 gap-4">
        <Card className="col-span-12 p-5 lg:col-span-4">
          <h2 className="text-[13.5px] font-semibold">Đầu vào</h2>
          <div className="mt-4 space-y-5">
            <Slider id="V" label="Sản lượng vải V" value={c.V} min={10000} max={500000} step={5000} onChange={set("V")} fmt={(v) => `${vd(v / 1000, 0)}k m/th`} />
            <Slider id="P" label="Đơn giá vải P" value={c.P} min={10000} max={150000} step={1000} onChange={set("P")} fmt={(v) => `${vd(v / 1000, 0)}k đ/m`} />
            <div>
              <div className="flex items-center justify-between"><span className="text-[12.5px] font-medium" id="s-lab">Tỉ lệ tiết kiệm vải s</span>
                {b.s_options.find((o) => o.value === c.s)?.vs === "assumption" ? <AssumptionChip /> : <MeasuredChip />}</div>
              <div className="mt-2 flex flex-wrap gap-1.5" role="group" aria-labelledby="s-lab" onKeyDown={onArrowNav}>
                {b.s_options.map((o) => (
                  <Tip key={o.value} content={<>{o.label}<span className="block text-[11px] text-muted">{vsName[o.vs] ?? o.vs}</span></>}>
                    <button type="button" aria-pressed={c.s === o.value} onClick={() => set("s")(o.value)}
                      className={cn("num h-7 rounded-md border px-2 text-[12px] font-medium transition-colors", c.s === o.value ? "border-kas bg-kas-soft text-kas" : "border-line text-muted hover:border-line-strong hover:text-fg", o.vs === "assumption" && c.s !== o.value && "border-dashed")}>
                      {vd(o.value * 100, 1)}%</button>
                  </Tip>))}
              </div>
              <p className="mt-1.5 text-[11.5px] text-muted">{vsName[b.s_options.find((o) => o.value === c.s)?.vs ?? ""] ?? ""}</p>
            </div>
            <Slider id="r" label="Hệ số hiện thực hoá" value={c.r * 100} min={10} max={100} step={5} onChange={set("r")} fmt={(v) => `${v}% của s`} />
            <Slider id="cost" label="Chi phí vận hành / tháng" value={c.cost} min={500000} max={10000000} step={50000} onChange={set("cost")} fmt={(v) => `${tr(v, 2)} tr`} />
            <Slider id="up" label="Vốn ban đầu" value={c.up} min={0} max={200000000} step={1000000} onChange={set("up")} fmt={(v) => `${tr(v, 0)} tr`} />
            <Slider id="cash" label="Chi phí tiền mặt / tháng" value={c.cash} min={0} max={5000000} step={50000} onChange={set("cash")} fmt={(v) => `${tr(v, 2)} tr`} />
          </div>
        </Card>

        <div className="col-span-12 flex flex-col gap-4 lg:col-span-8">
          <div className="grid grid-cols-2 gap-4 xl:grid-cols-4" aria-live="polite">
            <Stat label="Tiết kiệm / tháng" value={tr(c.sav, 1)} unit="triệu đ" tone="good" source={b.source} />
            <Stat label="Lợi nhuận ròng / tháng" value={tr(c.net, 1)} unit="triệu đ" tone={c.net >= 0 ? "kas" : "bad"} source={`${b.formula.net}`} />
            <Stat label="Hoàn vốn" value={Number.isFinite(c.payback) ? (c.payback < 100 ? vd(c.payback, 0) : vd(pbMonths, 1)) : "—"} unit={Number.isFinite(c.payback) ? (c.payback < 100 ? "ngày" : "tháng") : "không hoàn vốn"} tone="kas" source={b.formula.payback} />
            <Stat label="Dòng tiền 12 tháng" value={tr(c.cf12, 0)} unit="triệu đ" tone={c.cf12 >= 0 ? "good" : "bad"} source="12 × tiết kiệm − vốn ban đầu − 12 × chi phí tiền mặt" />
          </div>
          <Card className="flex-1">
            <CardHead title="Luỹ kế tiết kiệm và chi phí" hint={Number.isFinite(c.payback) ? `Hoà vốn sau ${c.payback < 100 ? `${vd(c.payback, 0)} ngày` : `${vd(pbMonths, 1)} tháng`}.` : "Với đầu vào này, tiết kiệm chưa bù được chi phí tiền mặt."}
              action={<Legend items={[{ color: "var(--good)", label: "tiết kiệm luỹ kế" }, { color: "var(--bad)", label: "vốn + chi phí tiền mặt", dashed: true }]} />} />
            <div className="h-[300px] px-2 pb-3 pt-3">
              <ResponsiveContainer>
                <ComposedChart data={c.series} margin={{ top: 16, right: 24, bottom: 18, left: 4 }}>
                  <defs><linearGradient id="g-sav" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="var(--good)" stopOpacity={0.28} /><stop offset="100%" stopColor="var(--good)" stopOpacity={0.02} /></linearGradient></defs>
                  <CartesianGrid {...GRID} />
                  <XAxis type="number" dataKey="m" {...AX} domain={[0, c.horizon]} ticks={Array.from({ length: c.horizon / (c.horizon > 12 ? 3 : 1) + 1 }, (_, i) => i * (c.horizon > 12 ? 3 : 1))} tickFormatter={(v) => `T${v}`} label={{ value: "tháng", position: "insideBottomRight", offset: -8, fill: "var(--muted)", fontSize: 11 }} />
                  <YAxis {...AX} tickFormatter={(v) => `${vd(v / 1e6, 0)}`} width={52} label={{ value: "triệu đ", angle: -90, position: "insideLeft", offset: 8, fill: "var(--muted)", fontSize: 11 }} />
                  <Tooltip cursor={{ stroke: "var(--line-strong)" }} content={({ active, payload }) => { if (!active || !payload?.length) return null; const x = payload[0].payload;
                    return <TipBox title={`Tháng ${x.m}`} rows={[{ color: "var(--good)", label: "Tiết kiệm luỹ kế", value: `${tr(x.sav)} tr` }, { color: "var(--bad)", label: "Vốn + chi phí", value: `${tr(x.cost)} tr` }, { label: "Chênh lệch", value: `${tr(x.sav - x.cost)} tr` }]} />; }} />
                  <Area dataKey="sav" type="linear" stroke="var(--good)" strokeWidth={2.5} fill="url(#g-sav)" isAnimationActive={anim} />
                  <Line dataKey="cost" type="linear" stroke="var(--bad)" strokeWidth={2} strokeDasharray="6 4" dot={false} isAnimationActive={anim} />
                  {Number.isFinite(c.payback) && pbMonths <= c.horizon && <>
                    <ReferenceLine x={pbMonths} stroke="var(--kas)" strokeDasharray="3 3" label={{ value: `hoà vốn · ${c.payback < 100 ? `${vd(c.payback, 0)} ngày` : `${vd(pbMonths, 1)} tháng`}`, position: "insideTopLeft", fill: "var(--kas)", fontSize: 11, fontWeight: 600, offset: 8 }} />
                    <ReferenceDot x={pbMonths} y={c.up + c.cash * pbMonths} r={6} fill="var(--kas)" stroke="var(--surface)" strokeWidth={2} /></>}
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          </Card>
        </div>

        <Card className="col-span-12 lg:col-span-5">
          <CardHead title="Tiết kiệm vải / bộ đo được" hint="mini-30, một seed; cam = so với sparrow, xám = cài đặt truyền thống." source={b.savings_source} />
          <SavingsBars rows={b.savings_table} anim={anim} />
        </Card>
        <Card className="col-span-12 md:col-span-6 lg:col-span-4">
          <CardHead title="Thông lượng theo ngân sách" hint="1 máy 8 nhân, chạy tuần tự." source={b.source} action={<Legend items={[{ color: "var(--kas)", label: "marker/giờ", square: true }, { color: "var(--rival-fill)", label: "n/UB" }]} />} />
          <Throughput b={b} anim={anim} />
        </Card>
        <Card className="col-span-12 md:col-span-6 lg:col-span-3">
          <CardHead title="Chi phí vận hành / tháng" hint={<>{tr(d.cost_month, 2)} triệu đ <AssumptionChip /></>} source={b.note_source} />
          <CostBreak parts={b.cost_parts} total={d.cost_month} />
        </Card>
      </div>

      <Expander className="mt-4" title="Công thức, kịch bản tham chiếu và lưu ý">
        <div className="grid gap-6 lg:grid-cols-2">
          <ul className="space-y-1.5 text-muted">
            <li><b className="text-fg">Tiết kiệm</b> = {b.formula.saving}</li><li><b className="text-fg">Ròng</b> = {b.formula.net}</li>
            <li><b className="text-fg">Hoà vốn (sản lượng)</b> = {b.formula.breakeven} → <span className="num text-fg">{Number.isFinite(c.be) ? `${vd(c.be, 0)} m/tháng` : "—"}</span></li><li><b className="text-fg">Hoàn vốn</b> = {b.formula.payback}</li>
            <li className="pt-2">Mọi đầu vào trừ s là giả định minh hoạ; "truyền thống" là cài đặt nhóm tự viết, chưa so với CAD thương mại. Cần pilot 2–4 tuần với dữ liệu thật.</li>
            <li>Chi phí máy + điện ≈ <span className="num text-fg">{vd(b.marker_cost.s100, 0)} đ</span>/marker ở 100 s. Đám mây: {b.cloud.note}.</li>
          </ul>
          <div className="overflow-x-auto"><table className="tbl"><thead><tr><th>Kịch bản (cost_model_out.json)</th><th className="text-right">Tiết kiệm</th><th className="text-right">Ròng</th><th className="text-right">Hoàn vốn</th></tr></thead>
            <tbody>{b.scenarios.map((x) => <tr key={x.label}><td className="!whitespace-normal">{x.label}</td><td className="num text-right">{vtr(x.sav)}</td><td className="num text-right">{vtr(x.net)}</td><td className="num text-right">{vd(x.payback_days, 1)} ngày</td></tr>)}</tbody></table></div>
        </div>
      </Expander>
    </Page>
  );
}

function SavingsBars({ rows, anim }: { rows: { kas: string; vs: string; vs_time: string; kind: string; saving: number }[]; anim: boolean }) {
  const short = (v: string) => v.replace(/\s*\(.*\)/, "").replace("sparrow cùng", "sparrow").replace("sparrow tốt nhất mọi ngân sách", "sparrow tốt nhất").replace(" + tìm kiếm cục bộ", " + LS");
  const data = rows.map((r) => ({ ...r, name: `${short(r.vs)} · KAS ${r.kas}` })).sort((a, b) => b.saving - a.saving);
  return (
    <div className="px-2 pb-3 pt-2" style={{ height: 40 + data.length * 30 }}>
      <ResponsiveContainer>
        <BarChart data={data} layout="vertical" margin={{ top: 4, right: 44, bottom: 4, left: 4 }}>
          <XAxis type="number" hide domain={[0, "dataMax"]} />
          <YAxis type="category" dataKey="name" {...AX} width={170} tick={{ fill: "var(--muted)", fontSize: 11.5, fontFamily: "Inter Variable, system-ui" }} />
          <Tooltip cursor={{ fill: "var(--surface-2)" }} content={({ active, payload }) => active && payload?.length ? <TipBox title={payload[0].payload.name} rows={[{ label: "Tiết kiệm vải/bộ", value: `${vd(payload[0].payload.saving, 1)}%` }, { label: "Đối thủ chạy", value: payload[0].payload.vs_time }]} /> : null} />
          <Bar dataKey="saving" radius={[0, 4, 4, 0]} barSize={14} isAnimationActive={anim}>
            {data.map((r, i) => <Cell key={i} fill={r.kind === "sparrow" ? "var(--rival-fill)" : "var(--base-fill)"} />)}
            <LabelList dataKey="saving" position="right" formatter={(v: number) => `${vd(v, 1)}%`} style={{ fill: "var(--text)", fontSize: 11, fontFamily: "JetBrains Mono Variable", fontWeight: 600 }} />
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

function Throughput({ b, anim }: { b: Product["business"]; anim: boolean }) {
  const data = Object.keys(b.throughput).sort((x, y) => +x - +y).map((k) => ({ T: `${k} s`, h: b.throughput[k].per_h, nub: b.throughput[k].nub }));
  return (
    <div className="h-[270px] px-2 pb-3 pt-3">
      <ResponsiveContainer>
        <ComposedChart data={data} margin={{ top: 18, right: 4, bottom: 0, left: 0 }}>
          <CartesianGrid {...GRID} />
          <XAxis dataKey="T" {...AX} />
          <YAxis yAxisId="h" {...AX} width={36} />
          <YAxis yAxisId="n" orientation="right" {...AX} domain={[0.8, 0.86]} ticks={[0.8, 0.82, 0.84, 0.86]} tickFormatter={(v) => v.toFixed(2).replace(".", ",")} width={40} />
          <Tooltip cursor={{ fill: "var(--surface-2)" }} content={({ active, payload }) => active && payload?.length ? <TipBox title={`Ngân sách ${payload[0].payload.T}`} rows={[{ color: "var(--kas)", label: "Marker / giờ", value: vd(payload[0].payload.h, 0) }, { color: "var(--rival-fill)", label: "n/UB (mini-30)", value: vd(payload[0].payload.nub, 4) }]} /> : null} />
          <Bar yAxisId="h" dataKey="h" fill="var(--kas)" fillOpacity={0.85} radius={[4, 4, 0, 0]} maxBarSize={36} isAnimationActive={anim}>
            <LabelList dataKey="h" position="top" style={{ fill: "var(--muted)", fontSize: 11, fontFamily: "JetBrains Mono Variable" }} />
          </Bar>
          <Line yAxisId="n" dataKey="nub" stroke="var(--rival-fill)" strokeWidth={2.5} dot={{ r: 4, fill: "var(--rival-fill)", strokeWidth: 0 }} isAnimationActive={anim} />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}

function CostBreak({ parts, total }: { parts: Record<string, number>; total: number }) {
  const rows = [["Triển khai", parts.setup, "var(--kas)"], ["Nhân sự", parts.staff, "var(--rival-fill)"], ["Phần cứng", parts.hw, "var(--good)"], ["Điện", parts.elec_hi, "var(--base-fill)"]] as [string, number, string][];
  return (
    <div className="px-5 pb-5 pt-4">
      <div className="flex h-3 overflow-hidden rounded-full" aria-hidden>{rows.map(([l, v, col]) => <span key={l} style={{ width: `${(v / total) * 100}%`, background: col }} />)}</div>
      <ul className="mt-4 space-y-2.5">
        {rows.map(([l, v, col]) => (
          <li key={l} className="flex items-center gap-2 text-[12.5px]"><i className="h-2.5 w-2.5 rounded-[3px]" style={{ background: col }} /><span className="flex-1 text-muted">{l}</span><span className="num font-medium">{tr(v, 2)} tr</span><span className="num w-10 text-right text-[11px] text-subtle">{vd((v / total) * 100, 0)}%</span></li>))}
      </ul>
      <p className="mt-4 text-[11.5px] text-muted">CPU một máy 8 nhân, không GPU, không phí bản quyền.</p>
    </div>
  );
}
