import { useMemo, useState } from "react";
import { useProduct, vd, vp, type Product } from "../lib/product";
import { Callout, Skeleton } from "../components/ui/misc";
import { Kpi, PageHead, Src } from "../components/Kpi";
import { href } from "../route";

/* ---------- per-instance: actual vs predicted (scatter + error histogram) ---------- */
function Scatter({ rows }: { rows: Product["forecast"]["per_instance"]["rows"] }) {
  const W = 420, H = 360, m = { l: 44, r: 12, t: 12, b: 38 };
  const mx = Math.max(...rows.map((r) => Math.max(r.actual, r.pred_cont))) + 1;
  const X = (v: number) => m.l + (v / mx) * (W - m.l - m.r), Y = (v: number) => H - m.b - (v / mx) * (H - m.t - m.b);
  const ticks = Array.from({ length: Math.floor(mx / 10) + 1 }, (_, i) => i * 10);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label="Số bộ dự báo so với số bộ thực tế của kas, 200 instance eval">
      {ticks.map((t) => (<g key={t}><line x1={X(t)} x2={X(t)} y1={m.t} y2={H - m.b} stroke="var(--line)" /><line x1={m.l} x2={W - m.r} y1={Y(t)} y2={Y(t)} stroke="var(--line)" />
        <text x={X(t)} y={H - m.b + 14} textAnchor="middle" fontSize={10.5} fill="var(--muted)" className="tnum">{t}</text>
        <text x={m.l - 6} y={Y(t) + 3.5} textAnchor="end" fontSize={10.5} fill="var(--muted)" className="tnum">{t}</text></g>))}
      <line x1={X(0)} y1={Y(0)} x2={X(mx)} y2={Y(mx)} stroke="var(--good)" strokeDasharray="4 3" />
      {rows.map((r) => (<circle key={r.set} cx={X(r.actual)} cy={Y(r.pred_cont)} r={3.2} fill={r.pred === r.actual ? "var(--kas)" : "var(--rival-fill)"} opacity={0.6}><title>{`${r.set}: thực tế ${r.actual}, dự báo ${r.pred_cont} (làm tròn ${r.pred}), UB ${r.ub}`}</title></circle>))}
      <text x={(m.l + W - m.r) / 2} y={H - 6} textAnchor="middle" fontSize={11} fill="var(--muted)">Số bộ thực tế (kas, 100 s)</text>
      <text transform={`translate(11 ${(m.t + H - m.b) / 2}) rotate(-90)`} textAnchor="middle" fontSize={11} fill="var(--muted)">Số bộ dự báo</text>
    </svg>
  );
}
function ErrHist({ rows }: { rows: Product["forecast"]["per_instance"]["rows"] }) {
  const bins = useMemo(() => { const m = new Map<number, number>(); rows.forEach((r) => m.set(r.pred - r.actual, (m.get(r.pred - r.actual) ?? 0) + 1)); return [...m.entries()].sort((a, b) => a[0] - b[0]); }, [rows]);
  const mx = Math.max(...bins.map((b) => b[1]));
  return (
    <ul className="space-y-1.5" aria-label="Phân bố sai lệch số bộ (dự báo − thực tế)">
      {bins.map(([d, c]) => (
        <li key={d} className="grid grid-cols-[56px_1fr_auto] items-center gap-2 text-[13px]">
          <span className="tnum text-muted">{d > 0 ? `+${d}` : d} bộ</span>
          <span className="h-4 rounded bg-surface2"><span className="block h-4 rounded" style={{ width: `${(c / mx) * 100}%`, background: d === 0 ? "var(--kas)" : "var(--rival-fill)" }} /></span>
          <span className="tnum w-14 text-right">{c} <span className="text-muted">({vp(c / rows.length, 0)})</span></span>
        </li>))}
    </ul>
  );
}

/* ---------- gating cascade ---------- */
function Cascade({ p }: { p: Product }) {
  const f = p.forecast, g = f.gating.rows;
  const keys = Object.keys(g).sort().reverse(); // "0.9", "0.85"
  const [k, setK] = useState(keys[0]);
  const r = g[k];
  return (
    <div className="card p-4 md:p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-[15px] font-semibold">Dự phòng theo độ tin cậy: trả lời ở {f.t_stop} s hay chờ {f.t_full} s (CV 400 bộ; fresh150 ở trên)</h3>
        <div className="seg" role="group" aria-label="Mức độ chính xác mục tiêu">
          {keys.map((x) => <button key={x} type="button" aria-pressed={x === k} onClick={() => setK(x)}>Mục tiêu {vp(+x, 0)}</button>)}
        </div>
      </div>
      <div className="mt-4 grid gap-3 md:grid-cols-[1fr_auto_1fr] md:items-stretch">
        <div className="rounded-xl border-2 p-3.5" style={{ borderColor: "var(--rival-fill)" }}>
          <p className="label-xs">t = {f.t_stop} s</p>
          <p className="mt-1 text-[14px] font-semibold">Dự báo hai bước: nghiệm tạm + đặc trưng rập</p>
          <p className="mt-1 text-[13px] text-muted">Mô hình đưa ra xác suất cho từng số bộ; nếu xác suất lớn nhất vượt ngưỡng thì trả lời ngay.</p>
        </div>
        <div className="hidden items-center text-muted md:flex" aria-hidden>→</div>
        <div className="grid gap-3 sm:grid-cols-2">
          <div className="rounded-xl border-2 p-3.5" style={{ borderColor: "var(--good)" }}>
            <p className="label-xs">Đủ chắc → trả lời ngay</p>
            <p className="tnum mt-1 text-[26px] font-semibold" style={{ color: "var(--good)" }}>{vp(r.coverage)}</p>
            <p className="text-[13px] text-muted">số đơn, đúng {vp(r.acc)} (CV 400 bộ). Kiểm tra chia đôi: {vp(r.splithalf_cov)} đơn, đúng {vp(r.splithalf_acc)}.</p>
          </div>
          <div className="rounded-xl border-2 p-3.5" style={{ borderColor: "var(--kas)" }}>
            <p className="label-xs">Chưa chắc → chờ KAS</p>
            <p className="tnum mt-1 text-[26px] font-semibold" style={{ color: "var(--kas)" }}>{vp(1 - r.coverage)}</p>
            <p className="text-[13px] text-muted">số đơn chờ kết quả đầy đủ ở {f.t_full} s; không mất độ chính xác của sơ đồ.</p>
          </div>
        </div>
      </div>
      <div className="mt-4 overflow-x-auto"><table className="tbl">
        <thead><tr><th>Mục tiêu chính xác</th><th className="text-right">Phủ (coverage)</th><th className="text-right">Độ chính xác</th><th className="text-right">Chia đôi: phủ</th><th className="text-right">Chia đôi: chính xác</th></tr></thead>
        <tbody>{keys.map((x) => <tr key={x}><td>≥ {vp(+x, 0)}</td><td className="tnum text-right">{vp(g[x].coverage)}</td><td className="tnum text-right">{vp(g[x].acc)}</td><td className="tnum text-right">{vp(g[x].splithalf_cov)}</td><td className="tnum text-right">{vp(g[x].splithalf_acc)}</td></tr>)}</tbody>
      </table></div>
      <Src>{f.gating.source} (gating bằng pmax)</Src>
    </div>
  );
}

/* ---------- learning curve ---------- */
function Curve({ p }: { p: Product }) {
  const c = p.forecast.learning_curve.curve;
  const two = c.two_stage, feat = c.feat_only;
  const W = 520, H = 280, m = { l: 46, r: 14, t: 14, b: 36 };
  const all = [...two, ...feat];
  const xs = two.map((d) => d.n); const xmax = Math.max(...xs);
  const lo = Math.floor(Math.min(...all.map((d) => d.exact_lo)) * 20) / 20, hi = Math.min(1, Math.ceil(Math.max(...all.map((d) => d.exact_hi)) * 20) / 20);
  const X = (n: number) => m.l + (Math.log(n) - Math.log(xs[0])) / (Math.log(xmax) - Math.log(xs[0])) * (W - m.l - m.r), Y = (v: number) => H - m.b - ((v - lo) / (hi - lo)) * (H - m.t - m.b);
  const line = (d: typeof two) => d.map((q, i) => `${i ? "L" : "M"}${X(q.n)} ${Y(q.exact)}`).join("");
  const band = `${two.map((q, i) => `${i ? "L" : "M"}${X(q.n)} ${Y(q.exact_hi)}`).join("")}${[...two].reverse().map((q) => `L${X(q.n)} ${Y(q.exact_lo)}`).join("")}Z`;
  const yt: number[] = []; for (let v = Math.ceil(lo * 20) / 20; v <= hi + 1e-9; v += 0.05) yt.push(+v.toFixed(2));
  return (
    <div className="card p-4 md:p-5">
      <h3 className="text-[15px] font-semibold">Đường học: độ đúng số bộ theo số bộ huấn luyện</h3>
      <svg viewBox={`0 0 ${W} ${H}`} className="mx-auto mt-3 w-full max-w-2xl" role="img" aria-label="Đường học của mô hình dự báo">
        {yt.map((v) => <g key={v}><line x1={m.l} x2={W - m.r} y1={Y(v)} y2={Y(v)} stroke="var(--line)" /><text x={m.l - 6} y={Y(v) + 3.5} textAnchor="end" fontSize={10.5} fill="var(--muted)" className="tnum">{vp(v, 0)}</text></g>)}
        {xs.map((n) => <text key={n} x={X(n)} y={H - m.b + 14} textAnchor="middle" fontSize={10.5} fill="var(--muted)" className="tnum">{n}</text>)}
        <path d={band} fill="var(--rival-fill)" opacity={0.15} />
        <path d={line(feat)} fill="none" stroke="var(--base-fill)" strokeWidth={2} />
        <path d={line(two)} fill="none" stroke="var(--rival-fill)" strokeWidth={2.5} />
        {two.map((q) => <circle key={q.n} cx={X(q.n)} cy={Y(q.exact)} r={3.5} fill="var(--rival-fill)"><title>{`${q.n} bộ: ${vp(q.exact)} [${vp(q.exact_lo)}; ${vp(q.exact_hi)}]`}</title></circle>)}
        {feat.map((q) => <circle key={q.n} cx={X(q.n)} cy={Y(q.exact)} r={3} fill="var(--base-fill)"><title>{`${q.n} bộ: ${vp(q.exact)}`}</title></circle>)}
        <text x={(m.l + W - m.r) / 2} y={H - 4} textAnchor="middle" fontSize={11} fill="var(--muted)">Số bộ huấn luyện (thang log)</text>
      </svg>
      <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted">
        <span className="inline-flex items-center gap-1.5"><i className="inline-block h-2.5 w-2.5 rounded-full" style={{ background: "var(--rival-fill)" }} />Hai giai đoạn (dải = khoảng tin cậy)</span>
        <span className="inline-flex items-center gap-1.5"><i className="inline-block h-2.5 w-2.5 rounded-full" style={{ background: "var(--base-fill)" }} />Chỉ đặc trưng rập</span>
      </div>
      <p className="mt-2 text-[13px] text-muted">Hai giai đoạn {vp(two[0].exact, 0)} → {vp(two[two.length - 1].exact, 0)} khi tăng từ {two[0].n} lên {two[two.length - 1].n} bộ; sai số vải {vd(two[0].mape, 2)}% → {vd(two[two.length - 1].mape, 2)}%.</p>
      <Src>{p.forecast.learning_curve.source}</Src>
    </div>
  );
}


function Fresh({ p }: { p: Product }) {
  const f = p.forecast, fr = f.fresh150.result, fk = p.fresh150_kas;
  if (f.fresh150.status !== "ready" || !fr) return <Callout>Kiểm chứng cuối trên 150 instance mới (fresh150): <b>đang chạy, sẽ cập nhật</b>. Xem tab <a className="underline" href={href("verify")}>Kiểm chứng</a>.</Callout>;
  const ci = (m: any, fm: (x: number) => string) => <>{fm(m.v)} <span className="text-[11px] text-muted">[{fm(m.lo)}; {fm(m.hi)}]</span></>;
  const rows: [string, string][] = [["two_stage", "Hai giai đoạn (đóng băng, t = 5 s)"], ["feat_only", "Chỉ đặc trưng rập"], ["const", "Hằng số"], ["raw_nt", "n(t) thô, không học"]];
  const buy: [string, string][] = [["point", "Điểm"], ["safe_alpha10", "Conformal α = 10%"], ["safe_alpha5", "Conformal α = 5%"], ["n-1", "Quy tắc n−1"]];
  const hn = fr.headline_no_shortfall;
  return (
    <div className="card space-y-5 p-4 md:p-5">
      <div className="grid gap-3 sm:grid-cols-3">
        <Kpi label="Đúng số bộ (fresh150)" value={vp(fr.two_stage.exact.v, 1)} tone="good" source={f.fresh150.source ?? ""} sub={<>Hai giai đoạn, {fr.meta.n} instance chưa từng dùng [{vp(fr.two_stage.exact.lo, 0)}; {vp(fr.two_stage.exact.hi, 0)}]. Sai số vải {vd(fr.two_stage.MAPE.v, 2)}%.</>} />
        <Kpi label="Trả lời sớm ở 5 s" tone="rival" value={`${vp(fr.gating["0.90"].coverage.v)} @ ${vp(fr.gating["0.90"].accuracy_accepted.v)}`} source={f.fresh150.source ?? ""} sub={<>Ngưỡng nới: {vp(fr.gating["0.85"].coverage.v)} đơn @ {vp(fr.gating["0.85"].accuracy_accepted.v)}.</>} />
        <Kpi label="Không thiếu vải (conformal α=5%)" tone="good" value={vp(hn.safe_alpha5.no_shortfall.v, 1)} source={f.fresh150.source ?? ""} sub={<>Dư +{vd(hn.safe_alpha5.overbuy_pct.v, 2)}% [{vd(hn.safe_alpha5.overbuy_pct.lo, 2)}; {vd(hn.safe_alpha5.overbuy_pct.hi, 2)}]. α=10%: {vp(hn.safe_alpha10.no_shortfall.v, 1)}, dư +{vd(hn.safe_alpha10.overbuy_pct.v, 2)}%.</>} />
      </div>
      <div className="overflow-x-auto"><table className="tbl"><thead><tr><th>Mô hình (fresh150)</th><th className="text-right">Đúng số bộ</th><th className="text-right">Sai số vải (MAPE)</th><th className="text-right">Sai số bộ (MAE)</th></tr></thead>
        <tbody>{rows.filter(([k]) => fr[k]).map(([k, l]) => <tr key={k} className={k === "two_stage" ? "font-semibold" : ""}><td>{l}</td><td className="tnum text-right">{ci(fr[k].exact, (x) => vp(x))}</td><td className="tnum text-right">{ci(fr[k].MAPE, (x) => `${vd(x, 2)}%`)}</td><td className="tnum text-right">{ci(fr[k].MAEn, (x) => vd(x, 2))}</td></tr>)}</tbody></table></div>
      <div className="overflow-x-auto"><table className="tbl"><thead><tr><th>Mua vải (fresh150, Q=1000)</th><th className="text-right">Đơn thiếu vải</th><th className="text-right">Vải dư</th></tr></thead>
        <tbody>{buy.filter(([k]) => fr.purchase_Q1000?.[k]).map(([k, l]) => <tr key={k}><td>{l}</td><td className="tnum text-right">{ci(fr.purchase_Q1000[k].shortfall, (x) => vp(x))}</td><td className="tnum text-right">{ci(fr.purchase_Q1000[k].overbuy_pct, (x) => `${x >= 0 ? "+" : ""}${vd(x, 2)}%`)}</td></tr>)}</tbody></table></div>
      {fk && <p className="text-[13px] text-muted">kas trên cùng 150 instance: n/UB {vd(fk.nub, 4)}, Σn = {fk.sum_n}, {fk.invalid} lỗi hợp lệ.</p>}
      <p className="text-[12.5px] text-muted">Mô hình đóng băng trước khi chạy (SHA-256 v2: <span className="mono">{String(fr.meta.sha256_v2).slice(0, 12)}…</span>), đánh giá một lần; các số CV 400 bộ và eval-200 bên dưới là thứ yếu.</p>
      <Src>{f.fresh150.source}</Src>
    </div>
  );
}

export default function Forecast() {
  const { p, err } = useProduct();
  const [q, setQ] = useState("");
  const [onlyMiss, setOnlyMiss] = useState(false);
  if (err) return <div className="mx-auto max-w-xl px-6 py-24"><Callout kind="warn">Không tải được product.json ({err}).</Callout></div>;
  if (!p) return <div className="mx-auto max-w-6xl space-y-6 px-4 py-12"><Skeleton className="h-12 w-2/3" /><Skeleton className="h-64 w-full" /></div>;
  const f = p.forecast, ev = f.eval200, cv = f.cv400.metrics, pr = f.purchase.rows;
  const rows = f.per_instance.rows.filter((r) => (!q || r.set.includes(q)) && (!onlyMiss || r.pred !== r.actual));
  const purchaseRows: [string, string, string][] = [["point", "Điểm (làm tròn dự báo)", "Không đệm"], ["conf10", "Conformal α = 10%", "Đệm nhỏ"], ["conf5", "Conformal α = 5%", "Đệm vừa"], ["n-1", "Quy tắc n−1", "Luôn đủ vải"]];
  return (
    <div className="mx-auto max-w-6xl space-y-12 px-4 py-10 md:px-6 md:py-14">
      <PageHead eyebrow="Mô hình dự báo tiêu hao vải" title="Dự báo số bộ và lượng vải trước khi xếp sơ đồ"
        lead={<>Mô hình ridge nhỏ trên 21 đặc trưng rập dự báo n/UB trong ≈ 1 ms (tính đặc trưng + mô hình); bước hai dùng nghiệm tạm của KAS sau {f.t_stop} s. Số chính là kiểm chứng một lần trên fresh150; eval-200 và CV lồng là số phụ. Không số nào là số huấn luyện.</>} />

      <section aria-labelledby="f-fresh" className="space-y-3"><h2 id="f-fresh" className="label-xs">Kiểm chứng trên 150 instance mới (fresh150)</h2><Fresh p={p} /></section>

      <section aria-labelledby="f-kpi" className="space-y-3">
        <h2 id="f-kpi" className="label-xs">Độ chính xác trên eval-200 (thứ yếu, bootstrap 95%)</h2>
        <div className="grid gap-3 sm:grid-cols-3">
          <Kpi label="Hằng số (không dùng AI)" tone="rival" value={vp(ev.const.exact.v, 1)} source={ev.source} sub={<>Đúng số bộ. Sai số vải {vd(ev.const.mape.v, 2)}% [{vd(ev.const.mape.lo, 2)}; {vd(ev.const.mape.hi, 2)}].</>} />
          <Kpi label="Chỉ đặc trưng rập (~1 ms)" value={vp(ev.feat_only.exact.v, 1)} source={ev.source} sub={<>Đúng số bộ [{vp(ev.feat_only.exact.lo, 1)}; {vp(ev.feat_only.exact.hi, 1)}]. Sai số vải {vd(ev.feat_only.mape.v, 2)}%.</>} />
          <Kpi label="Hai giai đoạn (rập + 2 s kas)" tone="good" value={vp(ev.two_stage_2s.exact.v, 1)} source={ev.source} sub={<>Đúng số bộ [{vp(ev.two_stage_2s.exact.lo, 1)}; {vp(ev.two_stage_2s.exact.hi, 1)}]. Sai số vải {vd(ev.two_stage_2s.mape.v, 2)}%.</>} />
        </div>
        <div className="card overflow-x-auto p-4 md:p-5">
          <h3 className="mb-2 text-[15px] font-semibold">CV lồng trên 400 bộ (mô hình đóng băng hai giai đoạn, t = {f.t_stop} s)</h3>
          <table className="tbl"><thead><tr><th>Mô hình</th><th className="text-right">Đúng số bộ</th><th className="text-right">Sai số vải (MAPE)</th><th className="text-right">Sai số bộ (MAE)</th></tr></thead>
            <tbody>{([["const", "Hằng số"], ["raw_nt", "n(t) thô, không học"], ["feat_only", "Chỉ đặc trưng rập"], ["two_stage", "Hai giai đoạn"]] as const).filter(([k]) => cv[k]).map(([k, l]) => (
              <tr key={k} className={k === "two_stage" ? "font-semibold" : ""}><td>{l}</td><td className="tnum text-right">{vp(cv[k].exact)}</td><td className="tnum text-right">{vd(cv[k].mape, 2)}%</td><td className="tnum text-right">{vd(cv[k].mae_n, 2)}</td></tr>))}</tbody></table>
          <Src>{f.cv400.source}</Src>
        </div>
      </section>

      <section aria-labelledby="f-inst" className="space-y-3">
        <h2 id="f-inst" className="label-xs">Dự báo so với thực tế, từng instance</h2>
        <div className="grid gap-4 lg:grid-cols-[1.1fr_1fr]">
          <div className="card p-4"><Scatter rows={f.per_instance.rows} />
            <p className="mt-1 text-xs text-muted"><i className="mr-1 inline-block h-2 w-2 rounded-full" style={{ background: "var(--kas)" }} />đúng số bộ <i className="ml-3 mr-1 inline-block h-2 w-2 rounded-full" style={{ background: "var(--rival-fill)" }} />sai; đường nét đứt: dự báo = thực tế.</p></div>
          <div className="card p-4">
            <h3 className="mb-3 text-[15px] font-semibold">Sai lệch (dự báo − thực tế), {f.per_instance.rows.length} instance</h3>
            <ErrHist rows={f.per_instance.rows} />
            <p className="mt-4 text-[12.5px] leading-snug text-muted">Mô hình: {f.per_instance.model}. Tái dựng và đối chiếu với kết quả đã lưu: đúng số bộ {vp(f.per_instance.check.exact_recomputed, 1)} (lưu {vp(f.per_instance.check.exact_stored, 1)}), MAE {vd(f.per_instance.check.mae_n_recomputed, 2)} bộ (lưu {vd(f.per_instance.check.mae_n_stored, 2)}).</p>
          </div>
        </div>
        <div className="card p-4">
          <div className="mb-2 flex flex-wrap items-center gap-3">
            <input className="sel w-48" placeholder="Lọc theo set_…" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Lọc instance" />
            <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={onlyMiss} onChange={(e) => setOnlyMiss(e.target.checked)} />Chỉ hiện dự báo sai</label>
            <span className="text-xs text-muted">{rows.length} dòng</span>
          </div>
          <div className="scroll-thin max-h-72 overflow-auto"><table className="tbl">
            <thead><tr><th>Instance</th><th className="text-right">UB</th><th className="text-right">Thực tế</th><th className="text-right">Dự báo</th><th className="text-right">Sai lệch</th></tr></thead>
            <tbody>{rows.slice(0, 200).map((r) => <tr key={r.set}><td className="mono">{r.set}</td><td className="tnum text-right">{r.ub}</td><td className="tnum text-right">{r.actual}</td><td className="tnum text-right">{r.pred}</td><td className="tnum text-right" style={{ color: r.pred === r.actual ? "var(--good)" : "var(--rival)" }}>{r.pred - r.actual > 0 ? "+" : ""}{r.pred - r.actual}</td></tr>)}</tbody></table></div>
          <Src>{f.per_instance.source}</Src>
        </div>
      </section>

      <section aria-labelledby="f-gate" className="space-y-3"><h2 id="f-gate" className="label-xs">Dự phòng nhiều tầng cho dự báo</h2><Cascade p={p} /></section>

      <section aria-labelledby="f-buy" className="space-y-3">
        <h2 id="f-buy" className="label-xs">Mua vải: đánh đổi thiếu và dư (conformal)</h2>
        <div className="card overflow-x-auto p-4 md:p-5">
          <table className="tbl"><thead><tr><th>Quy tắc</th><th className="text-right">Đơn thiếu vải</th><th className="text-right">Vải dư trung bình</th><th className="text-right">Kế hoạch mua đúng số bộ</th></tr></thead>
            <tbody>{purchaseRows.filter(([k]) => pr[k]).map(([k, l]) => <tr key={k}><td>{l}</td><td className="tnum text-right">{vp(pr[k].short)}</td><td className="tnum text-right">+{vd(pr[k].overbuy_pct, 2)}%</td><td className="tnum text-right">{vp(pr[k].plan_exact)}</td></tr>)}</tbody></table>
          <p className="mt-3 text-[13px] text-muted">Càng ít đơn thiếu vải thì càng phải mua dư: conformal α cho phép chọn điểm trên đường đánh đổi này; quy tắc n−1 an toàn tuyệt đối nhưng dư nhiều nhất.</p>
          <Src>{f.purchase.source}</Src>
        </div>
      </section>

      <section aria-labelledby="f-lc" className="space-y-3"><h2 id="f-lc" className="label-xs">Cần bao nhiêu dữ liệu</h2><Curve p={p} /></section>

    </div>
  );
}
