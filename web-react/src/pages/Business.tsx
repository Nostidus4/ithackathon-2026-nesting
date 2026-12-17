import { useMemo, useState } from "react";
import { Area, Bar, BarChart, CartesianGrid, Cell, ComposedChart, LabelList, Line, ReferenceDot, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { RotateCcw } from "lucide-react";
import { useApp } from "../lib/app";
import { roi, useProduct, vd, vtr, type Product } from "../lib/product";
import { AssumptionChip, Expander, Fig, Lede, NumRow, Page, PageError, PageLoading, Section } from "../components/ds";
import { RoiSentence } from "../components/edcharts";
import { AX, GRID, TipBox } from "../components/chart";

const tr = (d: number, k = 1) => vd(d / 1e6, k);

function Slider({ id, label, value, min, max, step, onChange, fmt, chip }: { id: string; label: string; value: number; min: number; max: number; step: number; onChange: (v: number) => void; fmt: (v: number) => string; chip?: React.ReactNode }) {
  const pct = ((Math.min(max, Math.max(min, value)) - min) / (max - min)) * 100;
  return (
    <div>
      <div className="flex items-center justify-between gap-2">
        <label htmlFor={id} className="text-[13px] font-medium">{label}</label>{chip ?? <AssumptionChip />}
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
    const r = roi(d, { V: val("V", d.V), P: val("P", d.P), s: val("s", d.s), r: val("r", d.realisation * 100) / 100, cost: val("cost", d.cost_month), up: val("up", d.upfront), cash: val("cash", d.cash_cost_month) });
    const horizon = Math.min(36, Math.max(12, Number.isFinite(r.payback) ? Math.ceil(r.payback / 30) + 2 : 12));
    const series = Array.from({ length: horizon + 1 }, (_, m) => ({ m, sav: r.sav * m, cost: r.up + r.cash * m }));
    return { ...r, horizon, series, cf12: r.sav * 12 - r.up - r.cash * 12, be: r.s * r.P * r.r > 0 ? r.cost / (r.s * r.P * r.r) : Infinity };
  }, [d, st]); // eslint-disable-line react-hooks/exhaustive-deps
  if (err) return <PageError msg={err} />;
  if (!p || !d || !c) return <PageLoading />;
  const b = p.business;
  const r0 = roi(d);
  const sp100 = b.headline?.saving ?? b.savings_table.find((r) => r.kas === "100 s" && r.vs === "sparrow cùng 100 s")?.saving ?? NaN;
  const sGrain = (b.s_options.find((o) => o.vs === "grain")?.value ?? NaN) * 100;
  const pbMonths = c.payback / 30;
  const pbText = Number.isFinite(c.payback) ? (c.payback < 100 ? `${vd(c.payback, 0)} ngày` : `${vd(pbMonths, 1)} tháng`) : "không hoàn vốn";
  const anim = !reduceMotion;
  return (
    <Page topic="biz">
      <Lede kicker="Doanh nghiệp · hiệu quả kinh tế"
        title={<>Chỉ cần tiết kiệm {vd(r0.s * 100, 0)} % vải, xưởng hoàn vốn sau <em>{vd(r0.payback, 0)} ngày</em>.</>}
        dek={<>Đó là giả định thận trọng. Mức đo được cao hơn nhiều: −{vd(sp100, 1)} % vải mỗi bộ so với sparrow cùng 100 giây (fresh150, hai seed, 147 bộ rập mà sparrow chạy được), −{vd(sGrain, 1)} % khi buộc canh sợi. Mọi đầu vào khác là giả định minh hoạ; hãy thay bằng số liệu của xưởng bạn.</>}
        actions={<button className="btn btn-sm" onClick={() => setSt({})}><RotateCcw className="h-3.5 w-3.5" />Về mặc định</button>} />

      <section className="mt-12 grid gap-x-14 gap-y-10 lg:grid-cols-[minmax(0,1.25fr)_minmax(0,1fr)]" aria-live="polite">
        <Fig title={<span className="kicker">Thử với xưởng của bạn</span>}>
          <RoiSentence b={b} value={{ V: c.V, P: c.P, s: c.s }} onChange={(v) => setSt((o) => ({ ...o, V: v.V, P: v.P, s: v.s }))} />
        </Fig>
        <div className="border-t-[3px] border-[var(--ink)] pt-3">
          <p className="text-[13px] font-semibold">Hoàn vốn</p>
          <p className="numeral mt-2 text-[clamp(88px,10vw,148px)] text-[var(--acc)]">{Number.isFinite(c.payback) ? (c.payback < 100 ? vd(c.payback, 0) : vd(pbMonths, 1)) : "—"}<span className="ml-2 text-[0.2em] font-medium tracking-normal text-muted">{Number.isFinite(c.payback) ? (c.payback < 100 ? "ngày" : "tháng") : "không hoàn vốn"}</span></p>
          <div className="mt-5 space-y-4">
            <Slider id="r" label="Hệ số hiện thực hoá" value={c.r * 100} min={10} max={100} step={5} onChange={set("r")} fmt={(v) => `${v}% của s`} />
            <Slider id="up" label="Vốn ban đầu" value={c.up} min={0} max={200000000} step={1000000} onChange={set("up")} fmt={(v) => `${tr(v, 0)} triệu`} />
            <Slider id="cash" label="Chi phí tiền mặt / tháng" value={c.cash} min={0} max={5000000} step={50000} onChange={set("cash")} fmt={(v) => `${tr(v, 2)} triệu`} />
            <Slider id="cost" label="Chi phí vận hành / tháng" value={c.cost} min={500000} max={10000000} step={50000} onChange={set("cost")} fmt={(v) => `${tr(v, 2)} triệu`} />
          </div>
        </div>
      </section>

      <NumRow className="mt-12" items={[
        { v: tr(c.sav, 1), unit: "triệu", c: "var(--c-green)", label: "Tiết kiệm / tháng", text: "= vải × tỉ lệ × giá × hệ số.", source: b.formula.saving },
        { v: tr(c.net, 1), unit: "triệu", label: "Lợi nhuận ròng / tháng", text: "sau chi phí vận hành.", source: b.formula.net },
        { v: Number.isFinite(c.payback) ? (c.payback < 100 ? vd(c.payback, 0) : vd(pbMonths, 1)) : "—", unit: Number.isFinite(c.payback) ? (c.payback < 100 ? "ngày" : "tháng") : "", acc: true, label: "Hoàn vốn", text: "tính theo dòng tiền mặt.", source: b.formula.payback },
        { v: tr(c.cf12, 0), unit: "triệu", c: "var(--c-green)", label: "Dòng tiền 12 tháng", text: "sau khi trừ vốn và chi phí tiền mặt." },
      ]} />

      <Section band title="Tiết kiệm cộng dồn vượt chi phí rất sớm" lead={Number.isFinite(c.payback) ? `Với các đầu vào ở trên, đường tiết kiệm cắt đường chi phí sau ${pbText}.` : "Với các đầu vào này, tiết kiệm chưa bù được chi phí tiền mặt."}>
        <Fig title="Luỹ kế theo tháng, triệu đồng" note="Xanh lá: tiết kiệm cộng dồn; vàng đất đứt nét: vốn ban đầu cộng chi phí tiền mặt." source={b.source}>
          <div className="h-[320px]">
            <ResponsiveContainer>
              <ComposedChart data={c.series} margin={{ top: 16, right: 24, bottom: 18, left: 4 }}>
                <CartesianGrid {...GRID} />
                <XAxis type="number" dataKey="m" {...AX} domain={[0, c.horizon]} ticks={Array.from({ length: c.horizon / (c.horizon > 12 ? 3 : 1) + 1 }, (_, i) => i * (c.horizon > 12 ? 3 : 1))} tickFormatter={(v) => `T${v}`} />
                <YAxis {...AX} tickFormatter={(v) => `${vd(v / 1e6, 0)}`} width={52} />
                <Tooltip cursor={{ stroke: "var(--line-strong)" }} content={({ active, payload }) => { if (!active || !payload?.length) return null; const x = payload[0].payload;
                  return <TipBox title={`Tháng ${x.m}`} rows={[{ color: "var(--c-green)", label: "Tiết kiệm luỹ kế", value: `${tr(x.sav)} tr` }, { color: "var(--c-ochre)", label: "Vốn + chi phí", value: `${tr(x.cost)} tr` }, { label: "Chênh lệch", value: `${tr(x.sav - x.cost)} tr` }]} />; }} />
                <Area dataKey="sav" type="linear" stroke="var(--c-green)" strokeWidth={3} fill="var(--c-green)" fillOpacity={0.12} isAnimationActive={anim} />
                <Line dataKey="cost" type="linear" stroke="var(--c-ochre)" strokeWidth={2.5} strokeDasharray="6 4" dot={false} isAnimationActive={anim} />
                {Number.isFinite(c.payback) && pbMonths <= c.horizon && <>
                  <ReferenceLine x={pbMonths} stroke="var(--text)" strokeDasharray="2 3" label={{ value: `hoà vốn · ${pbText}`, position: "insideTopLeft", fill: "var(--text)", fontSize: 14, fontStyle: "italic", fontFamily: "Newsreader Variable", offset: 8 }} />
                  <ReferenceDot x={pbMonths} y={c.up + c.cash * pbMonths} r={6} fill="var(--c-ochre)" stroke="var(--bg)" strokeWidth={2} /></>}
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </Fig>
      </Section>

      <Section title="Con số tiết kiệm đến từ đâu" lead="Tiết kiệm vải mỗi bộ đo trên mini-30; thông lượng và chi phí là của một máy 8 nhân, không GPU, không phí bản quyền.">
        <div className="grid gap-x-12 gap-y-12 lg:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)_minmax(0,0.8fr)]">
          <Fig title="Tiết kiệm vải mỗi bộ, đo được" note="Xám xanh: so với sparrow; nâu đất: so với cài đặt truyền thống." source={b.savings_source}><SavingsBars rows={b.savings_table} anim={anim} /></Fig>
          <Fig title="Thông lượng theo ngân sách" note="Cột vàng đất: sơ đồ mỗi giờ; đường cam: n/UB của KAS." source={b.source}><Throughput b={b} anim={anim} /></Fig>
          <Fig title={<>Chi phí vận hành / tháng <AssumptionChip /></>} note={`${tr(d.cost_month, 2)} triệu đồng`} source={b.note_source}><CostBreak parts={b.cost_parts} total={d.cost_month} /></Fig>
        </div>
      </Section>

      <div className="pt-16">
        <Expander title="Công thức, kịch bản tham chiếu và lưu ý">
          <div className="grid gap-6 lg:grid-cols-2">
            <ul className="space-y-1.5 text-muted">
              <li><b className="text-fg">Tiết kiệm</b> = {b.formula.saving}</li><li><b className="text-fg">Ròng</b> = {b.formula.net}</li>
              <li><b className="text-fg">Hoà vốn (sản lượng)</b> = {b.formula.breakeven} → <span className="num text-fg">{Number.isFinite(c.be) ? `${vd(c.be, 0)} m/tháng` : "—"}</span></li><li><b className="text-fg">Hoàn vốn</b> = {b.formula.payback}</li>
              <li className="pt-2">Mọi đầu vào trừ s là giả định minh hoạ; "truyền thống" là cài đặt nhóm tự viết, chưa so với CAD thương mại. Cần pilot 2–4 tuần với dữ liệu thật.</li>
              <li>Chi phí máy + điện ≈ <span className="num text-fg">{vd(b.marker_cost.s100, 0)} đ</span>/sơ đồ ở 100 s. Đám mây: {b.cloud.note}.</li>
            </ul>
            <div className="overflow-x-auto"><table className="tbl"><thead><tr><th>Kịch bản (cost_model_out.json)</th><th className="text-right">Tiết kiệm</th><th className="text-right">Ròng</th><th className="text-right">Hoàn vốn</th></tr></thead>
              <tbody>{b.scenarios.map((x) => <tr key={x.label}><td className="!whitespace-normal">{x.label}</td><td className="num text-right">{vtr(x.sav)}</td><td className="num text-right">{vtr(x.net)}</td><td className="num text-right">{vd(x.payback_days, 1)} ngày</td></tr>)}</tbody></table></div>
          </div>
        </Expander>
      </div>
    </Page>
  );
}

function SavingsBars({ rows, anim }: { rows: { kas: string; vs: string; vs_time: string; kind: string; saving: number }[]; anim: boolean }) {
  const short = (v: string) => v.replace(/\s*\(.*\)/, "").replace("sparrow cùng", "sparrow").replace("sparrow tốt nhất mọi ngân sách", "sparrow tốt nhất").replace(" + tìm kiếm cục bộ", " + LS");
  const data = rows.map((r) => ({ ...r, name: `${short(r.vs)} · KAS ${r.kas}` })).sort((a, b) => b.saving - a.saving);
  return (
    <div style={{ height: 40 + data.length * 30 }}>
      <ResponsiveContainer>
        <BarChart data={data} layout="vertical" margin={{ top: 4, right: 44, bottom: 4, left: 4 }}>
          <XAxis type="number" hide domain={[0, "dataMax"]} />
          <YAxis type="category" dataKey="name" {...AX} width={196} tick={{ fill: "var(--text)", fontSize: 12, fontFamily: "Archivo Variable, system-ui" }} />
          <Tooltip cursor={{ fill: "var(--surface-2)" }} content={({ active, payload }) => active && payload?.length ? <TipBox title={payload[0].payload.name} rows={[{ label: "Tiết kiệm vải/bộ", value: `${vd(payload[0].payload.saving, 1)}%` }, { label: "Đối thủ chạy", value: payload[0].payload.vs_time }]} /> : null} />
          <Bar dataKey="saving" barSize={14} isAnimationActive={anim}>
            {data.map((r, i) => <Cell key={i} fill={r.kind === "sparrow" ? "var(--rival-fill)" : "var(--c-clay)"} />)}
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
    <div className="h-[270px]">
      <ResponsiveContainer>
        <ComposedChart data={data} margin={{ top: 18, right: 4, bottom: 0, left: 0 }}>
          <CartesianGrid {...GRID} />
          <XAxis dataKey="T" {...AX} />
          <YAxis yAxisId="h" {...AX} width={36} />
          <YAxis yAxisId="n" orientation="right" {...AX} domain={[0.8, 0.86]} ticks={[0.8, 0.82, 0.84, 0.86]} tickFormatter={(v) => v.toFixed(2).replace(".", ",")} width={40} />
          <Tooltip cursor={{ fill: "var(--surface-2)" }} content={({ active, payload }) => active && payload?.length ? <TipBox title={`Ngân sách ${payload[0].payload.T}`} rows={[{ color: "var(--c-ochre)", label: "Sơ đồ / giờ", value: vd(payload[0].payload.h, 0) }, { color: "var(--kas)", label: "n/UB (mini-30)", value: vd(payload[0].payload.nub, 4) }]} /> : null} />
          <Bar yAxisId="h" dataKey="h" fill="var(--c-ochre)" maxBarSize={36} isAnimationActive={anim}>
            <LabelList dataKey="h" position="top" style={{ fill: "var(--muted)", fontSize: 11, fontFamily: "JetBrains Mono Variable" }} />
          </Bar>
          <Line yAxisId="n" dataKey="nub" stroke="var(--kas)" strokeWidth={3} dot={{ r: 4, fill: "var(--kas)", strokeWidth: 0 }} isAnimationActive={anim} />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}

function CostBreak({ parts, total }: { parts: Record<string, number>; total: number }) {
  const rows = [["Triển khai", parts.setup, "var(--c-ochre)"], ["Nhân sự", parts.staff, "var(--c-clay)"], ["Phần cứng", parts.hw, "var(--rival-fill)"], ["Điện", parts.elec_hi, "var(--c-sand)"]] as [string, number, string][];
  return (
    <div className="pt-2">
      <div className="flex h-4 overflow-hidden" aria-hidden>{rows.map(([l, v, col]) => <span key={l} style={{ width: `${(v / total) * 100}%`, background: col }} />)}</div>
      <ul className="mt-4 space-y-2.5">
        {rows.map(([l, v, col]) => (
          <li key={l} className="flex items-center gap-2 text-[12.5px]"><i className="h-2.5 w-2.5" style={{ background: col }} /><span className="flex-1 text-muted">{l}</span><span className="num font-medium">{tr(v, 2)} tr</span><span className="num w-10 text-right text-[11px] text-subtle">{vd((v / total) * 100, 0)}%</span></li>))}
      </ul>
      <p className="mt-4 text-[11.5px] text-muted">CPU một máy 8 nhân, không GPU, không phí bản quyền.</p>
    </div>
  );
}
