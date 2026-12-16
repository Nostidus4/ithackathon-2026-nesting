import { useMemo, useState } from "react";
import { useProduct, vd, vp, vtr } from "../lib/product";
import { Callout, Skeleton } from "../components/ui/misc";
import { PageHead, Src } from "../components/Kpi";

function Field({ id, label, unit, value, onChange, step = 1 }: { id: string; label: string; unit: string; value: number; onChange: (v: number) => void; step?: number }) {
  return (
    <label htmlFor={id} className="block">
      <span className="flex items-center justify-between text-[13px] font-medium">{label}<span className="chip chip-warn">giả định</span></span>
      <span className="mt-1.5 flex items-center gap-2">
        <input id={id} type="number" min={0} step={step} value={Number.isFinite(value) ? value : ""} onChange={(e) => onChange(e.target.value === "" ? NaN : +e.target.value)} className="sel tnum w-full" inputMode="decimal" />
        <span className="w-20 shrink-0 text-xs text-muted">{unit}</span>
      </span>
    </label>
  );
}

export default function Business() {
  const { p, err } = useProduct();
  const d = p?.business.defaults;
  const [st, setSt] = useState<Record<string, number>>({});
  const val = (k: string, def: number) => (k in st ? st[k] : def);
  const set = (k: string) => (v: number) => setSt((o) => ({ ...o, [k]: v }));
  const calc = useMemo(() => {
    if (!d) return null;
    const v = val("V", d.V), P = val("P", d.P), s = val("s", d.s), cost = val("cost", d.cost_month), up = val("up", d.upfront), r = val("r", d.realisation * 100) / 100, cash = val("cash", d.cash_cost_month);
    const sav = v * s * P * r, net = sav - cost, monthlyCash = sav - cash;
    return { sav, net, payback: monthlyCash > 0 ? up / (monthlyCash / 30) : Infinity, be: s * P * r > 0 ? cost / (s * P * r) : Infinity, roi: cost > 0 ? net / cost : NaN, sPct: s };
  }, [d, st]); // eslint-disable-line react-hooks/exhaustive-deps
  if (err) return <div className="mx-auto max-w-xl px-6 py-24"><Callout kind="warn">Không tải được product.json ({err}).</Callout></div>;
  if (!p || !d || !calc) return <div className="mx-auto max-w-6xl space-y-6 px-4 py-12"><Skeleton className="h-12 w-2/3" /><Skeleton className="h-64 w-full" /></div>;
  const b = p.business, cp = b.cost_parts;
  const vsName: Record<string, string> = { traditional: "so với truyền thống", sparrow: "so với sparrow cùng 100 s", grain: "có ràng buộc canh sợi", assumption: "giả định thận trọng" };
  const out = (x: number, f: (n: number) => string) => (Number.isFinite(x) ? f(x) : "không hoàn vốn");
  return (
    <div className="mx-auto max-w-6xl space-y-12 px-4 py-10 md:px-6 md:py-14">
      <PageHead eyebrow="Doanh nghiệp" title="Máy tính hiệu quả kinh tế (ROI)"
        lead="Tỉ lệ tiết kiệm vải s lấy từ các phép đo của nhóm; sản lượng, đơn giá vải, chi phí và vốn ban đầu là giả định minh hoạ, hãy thay bằng số của xưởng." />
      <Callout kind="warn">Mọi đầu vào ở đây là <b>giả định</b>, không phải thống kê ngành. "Truyền thống" là cài đặt nhóm tự viết, chưa so với CAD thương mại; s nhân cho toàn bộ lượng vải là lạc quan, nên có hệ số hiện thực hoá. Cần pilot 2 đến 4 tuần với dữ liệu thật.</Callout>

      <section className="grid gap-5 lg:grid-cols-[1fr_1fr]" aria-label="Máy tính ROI">
        <div className="card space-y-4 p-4 md:p-5">
          <h2 className="text-[15px] font-semibold">Đầu vào</h2>
          <Field id="V" label="Sản lượng vải V" unit="m / tháng" value={val("V", d.V)} onChange={set("V")} step={1000} />
          <Field id="P" label="Đơn giá vải P" unit="đ / m" value={val("P", d.P)} onChange={set("P")} step={1000} />
          <label htmlFor="s" className="block">
            <span className="flex items-center justify-between text-[13px] font-medium">Tỉ lệ tiết kiệm vải s<span className="chip">đo / giả định</span></span>
            <select id="s" className="sel mt-1.5 w-full" value={val("s", d.s)} onChange={(e) => set("s")(+e.target.value)}>
              {b.s_options.map((o) => <option key={o.value} value={o.value}>{vd(o.value * 100, 1)}% · {vsName[o.vs] ?? o.vs}</option>)}
            </select>
            <span className="mt-1 block text-xs text-muted">{b.s_options.find((o) => o.value === val("s", d.s))?.label}</span>
          </label>
          <Field id="r" label="Hệ số hiện thực hoá" unit="% của s" value={val("r", d.realisation * 100)} onChange={set("r")} step={5} />
          <Field id="cost" label="Chi phí vận hành mỗi tháng" unit="đ / tháng" value={val("cost", d.cost_month)} onChange={set("cost")} step={10000} />
          <Field id="up" label="Vốn ban đầu" unit="đ" value={val("up", d.upfront)} onChange={set("up")} step={1000000} />
          <details className="text-[13px]"><summary className="cursor-pointer text-muted">Nâng cao: chi phí tiền mặt dùng cho thời gian hoàn vốn</summary>
            <div className="mt-3"><Field id="cash" label="Chi phí tiền mặt (điện + nhân sự)" unit="đ / tháng" value={val("cash", d.cash_cost_month)} onChange={set("cash")} step={10000} /></div>
            <p className="mt-2 text-xs text-muted">Khấu hao máy và triển khai đã nằm trong vốn ban đầu nên không trừ hai lần (theo experiments/business/cost_model.py).</p></details>
          <button type="button" className="btn btn-sm" onClick={() => setSt({})}>Về giá trị mặc định</button>
        </div>

        <div className="space-y-3">
          <div className="grid gap-3 sm:grid-cols-2" aria-live="polite">
            {[["Tiết kiệm mỗi tháng", vtr(calc.sav) + " đ", "var(--good)"], ["Lợi nhuận ròng mỗi tháng", out(calc.net, (n) => vtr(n) + " đ"), calc.net >= 0 ? "var(--kas)" : "var(--bad)"],
              ["Thời gian hoàn vốn", out(calc.payback, (n) => (n < 100 ? `${vd(n, 1)} ngày` : `${vd(n / 30, 1)} tháng`)), "var(--kas)"], ["Điểm hoà vốn", out(calc.be, (n) => `${vd(n, 0)} m vải / tháng`), "var(--rival)"]].map(([l, v, c]) => (
              <div key={l} className="card p-4"><p className="label-xs">{l}</p><p className="tnum mt-2 text-[26px] font-semibold leading-tight" style={{ color: c }}>{v}</p></div>))}
          </div>
          <div className="card p-4 text-[13px] leading-relaxed">
            <p className="label-xs mb-2">Công thức</p>
            <ul className="space-y-1 text-muted">
              <li><b className="text-fg">Tiết kiệm</b> = {b.formula.saving}</li>
              <li><b className="text-fg">Ròng</b> = {b.formula.net}</li>
              <li><b className="text-fg">Hoà vốn</b> = {b.formula.breakeven}</li>
              <li><b className="text-fg">Hoàn vốn</b> = {b.formula.payback}</li>
            </ul>
            {Number.isFinite(calc.roi) && <p className="mt-2 text-muted">ROI tháng = ròng / chi phí = {vd(calc.roi, 1)} lần.</p>}
          </div>
          <div className="card overflow-x-auto p-4">
            <p className="label-xs mb-2">Hai kịch bản tham chiếu (cost_model_out.json)</p>
            <table className="tbl"><thead><tr><th>Kịch bản</th><th className="text-right">Tiết kiệm/tháng</th><th className="text-right">Ròng/tháng</th><th className="text-right">Hoàn vốn</th></tr></thead>
              <tbody>{b.scenarios.map((s) => <tr key={s.label}><td className="!whitespace-normal">{s.label}</td><td className="tnum text-right">{vtr(s.sav)}</td><td className="tnum text-right">{vtr(s.net)}</td><td className="tnum text-right">{vd(s.payback_days, 1)} ngày</td></tr>)}</tbody></table>
            <Src>{b.source}</Src>
          </div>
        </div>
      </section>

      <section className="grid gap-5 lg:grid-cols-2" aria-label="Chi phí và thông lượng">
        <div className="card overflow-x-auto p-4 md:p-5">
          <h2 className="mb-2 text-[15px] font-semibold">Chi phí vận hành mỗi tháng (giả định minh hoạ)</h2>
          <table className="tbl"><tbody>
            {[["Phần cứng (25 triệu, khấu hao 48 tháng)", cp.hw], ["Điện (cận trên)", cp.elec_hi], ["Nhân sự (10 giờ/tháng)", cp.staff], ["Triển khai quy đổi", cp.setup]].map(([l, v]) => <tr key={l as string}><td className="!whitespace-normal">{l}</td><td className="tnum text-right">{vtr(v as number, 2)}</td></tr>)}
            <tr className="font-semibold"><td>Tổng</td><td className="tnum text-right">{vtr(d.cost_month, 2)}</td></tr></tbody></table>
          <p className="mt-3 text-[13px] text-muted">KAS chạy trên CPU một máy 8 nhân, không GPU, không mạng, không phí bản quyền. Chi phí máy + điện ≈ {vd(b.marker_cost.s100, 0)} đ/marker ở 100 s ({vd(b.marker_cost.s10, 1)} đ ở 10 s). Đám mây tuỳ chọn: {b.cloud.note}, ≈ {vd(b.cloud.usd_176h, 0)} USD cho 176 giờ.</p>
          <Src>{b.note_source}</Src>
        </div>
        <div className="card overflow-x-auto p-4 md:p-5">
          <h2 className="mb-2 text-[15px] font-semibold">Thông lượng theo ngân sách thời gian (đo, tuần tự, 1 máy 8 nhân)</h2>
          <table className="tbl"><thead><tr><th>Ngân sách</th><th className="text-right">Marker / giờ</th><th className="text-right">n/UB (mini-30)</th></tr></thead>
            <tbody>{Object.keys(b.throughput).sort((a, c) => +a - +c).map((k) => <tr key={k}><td>{k} s</td><td className="tnum text-right">{vd(b.throughput[k].per_h, 0)}</td><td className="tnum text-right">{vd(b.throughput[k].nub, 4)}</td></tr>)}</tbody></table>
          <p className="mt-3 text-[13px] text-muted">Ngân sách 10 s cho {vd(b.throughput["10"].per_h, 0)} marker/giờ với chất lượng thấp hơn khoảng {vp(1 - b.throughput["10"].nub / b.throughput["100"].nub, 1)} số bộ/tấm so với 100 s.</p>
          <Src>{b.source}</Src>
        </div>
      </section>
    </div>
  );
}
