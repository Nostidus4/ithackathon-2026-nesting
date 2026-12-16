import { ArrowRight, ChevronRight } from "lucide-react";
import { useProduct, vd, vp } from "../lib/product";
import { href } from "../route";
import { Callout, Skeleton } from "../components/ui/misc";
import { Kpi, PageHead } from "../components/Kpi";
import { cn } from "../lib/utils";

function Step({ n, t, time, tone, children }: { n: string; t: string; time: string; tone: "grey" | "orange" | "blue" | "green"; children: React.ReactNode }) {
  const col = { grey: "var(--base-fill)", orange: "var(--rival-fill)", blue: "var(--kas)", green: "var(--good)" }[tone];
  return (
    <li className="relative flex flex-col rounded-2xl border-2 bg-surface p-3.5" style={{ borderColor: col }}>
      <span className="label-xs">{time}</span>
      <h3 className="mt-1 text-[15px] font-semibold"><span style={{ color: col }}>{n}</span> {t}</h3>
      <div className="mt-1.5 text-[13px] leading-snug text-muted">{children}</div>
    </li>
  );
}

export default function Overview() {
  const { p, err } = useProduct();
  if (err) return <div className="mx-auto max-w-xl px-6 py-24"><Callout kind="warn">Không tải được product.json ({err}). Chạy experiments/dashboard/build_data_v3.py rồi mở qua HTTP.</Callout></div>;
  if (!p) return <div className="mx-auto max-w-6xl space-y-6 px-4 py-12"><Skeleton className="h-12 w-2/3" /><Skeleton className="h-64 w-full" /></div>;
  const e = p.eval200, f = p.forecast, ev = f.eval200;
  const g90 = f.gating.rows["0.9"], g85 = f.gating.rows["0.85"];
  const st = p.business.savings_table;
  const k10 = st.filter((r) => r.kas === "10 s" && r.kind === "traditional").map((r) => r.saving);
  const t100s = st.filter((r) => r.kas === "100 s" && r.kind === "traditional").map((r) => r.saving);
  const sp100 = st.filter((r) => r.kas === "100 s" && r.kind === "sparrow").map((r) => r.saving);
  const rg = (a: number[]) => `${vd(Math.min(...a), 1)}–${vd(Math.max(...a), 1)}%`;
  const t100 = p.fair_T100, t10 = p.fair_T10;
  const purchase = f.purchase.rows;
  return (
    <div className="mx-auto max-w-6xl space-y-12 px-4 py-10 md:px-6 md:py-14">
      <PageHead eyebrow="KAS-AI" title="Hệ thống lập sơ đồ cắt thông minh cho doanh nghiệp may"
        lead="AI dự báo nhanh số bộ và lượng vải, KAS tối ưu sơ đồ cắt và xuất kết quả đã kiểm tra hợp lệ. Mọi tầng đều có dự phòng: bị ngắt lúc nào cũng có sơ đồ hợp lệ." />

      <section aria-labelledby="pipe">
        <h2 id="pipe" className="label-xs mb-3">Luồng xử lý</h2>
        <ol className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <Step n="1" t="Đầu vào" time="t = 0" tone="grey">Bộ rập (1 bộ × n), JSON theo đề. Vải {String(p.validity.dataset_facts.fabric)}.</Step>
          <Step n="2" t="AI dự báo nhanh" time="≈ 1 ms" tone="orange">21 đặc trưng rập. Đúng số bộ {vp(ev.feat_only.exact.v, 0)}, sai số vải {vd(ev.feat_only.mape.v, 2)}% (eval-200). Dùng để báo giá, chưa cần xếp sơ đồ.</Step>
          <Step n="3" t="KAS tối ưu" time={`dự phòng < 1 s → ${e.time_budget} s`} tone="blue">Khối k bộ (sparrow) ghép bằng DP, tốt dần theo thời gian (anytime). Có kết quả hợp lệ ở mọi thời điểm.</Step>
          <Step n="4" t="AI hai bước" time={`t = ${f.t_stop} s`} tone="orange">Nghiệm tạm + rập: đủ chắc thì trả lời ({vp(g90.coverage)} đơn, đúng {vp(g90.acc)}); chưa chắc thì chờ bước 5.</Step>
          <Step n="5" t="Sơ đồ cuối" time={`t ≤ ${e.time_budget} s`} tone="green">n/UB {vd(e.nub, 4)}, {e.invalid} lỗi hợp lệ / {e.n_instances}. Xuất JSON và DXF (round-trip sai số {(p.export.roundtrip_mm * 1e10).toFixed(0)}×10⁻¹⁰ mm); đọc DXF/CAD đầu vào là hướng mở rộng.</Step>
        </ol>
        <div className="mt-3 rounded-2xl border p-4 text-[13.5px] leading-relaxed" style={{ borderColor: "var(--bad)", background: "color-mix(in srgb, var(--bad) 8%, var(--surface))" }}>
          <p className="font-semibold">Nguyên tắc dự phòng nhiều tầng</p>
          <p className="mt-1 text-muted"><b className="text-fg">Tối ưu:</b> shelf &lt; 1 s → KAS tốt dần → validator chính xác ⇒ bị ngắt lúc nào cũng có sơ đồ hợp lệ.
            {" "}<b className="text-fg">Dự báo:</b> ≈ 1 ms (báo giá) → {f.t_stop} s nếu AI đủ chắc → không chắc thì chờ kết quả đầy đủ của KAS ({f.t_full} s).</p>
        </div>
      </section>

      <section aria-labelledby="kpi">
        <h2 id="kpi" className="label-xs mb-3">Số liệu đo được</h2>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <Kpi label="n/UB trên eval-200" value={vd(e.nub, 4)} source={`${e.source} + results/bench/ai_forecast/features_all.json`}
            sub={<>{e.n_instances} instance giữ lại, kas mặc định, {e.time_budget} s, seed 0. CI95 [{vd(e.nub_ci95[0], 3)}; {vd(e.nub_ci95[1], 3)}], Σn = {e.sum_n}.</>} />
          <Kpi label="Hợp lệ" value={`${e.invalid} lỗi`} tone="good" source={`${e.source}; logs/experiment_log.md (Python exact + node oracle)`}
            sub={<>/ {e.n_instances} instance eval-200 (rust_validate). Thời gian tối đa {vd(e.wall_max, 1)} s, RAM đỉnh {vd(e.ram_peak_kb / 1024, 0)} MB.</>} />
          {t100 && <Kpi label="So với sparrow, cùng ngân sách" tone="rival" value={`${vd(t100.kas_nub, 4)} vs ${vd(t100.sparrow_nub, 4)}`} source="results/bench/compare/runs.jsonl (qua summary.json: fair_compare)"
            sub={<>mini-30, cùng wall {t100.T} s: thắng/hoà/thua {t100.wins}/{t100.ties}/{t100.losses}.{t10 && <> Ở {t10.T} s: {vd(t10.kas_nub, 4)} vs {vd(t10.sparrow_nub, 4)} ({t10.wins}/{t10.ties}/{t10.losses}).</>}</>} />}
          <Kpi label="Tiết kiệm vải so với truyền thống" tone="good" value={rg(k10)} source={`${p.business.savings_source}; mini-30, một seed`}
            sub={<>KAS 10 s so với truyền thống tự cài (≤ 120 s). Ở 100 s: {rg(t100s)} so với truyền thống, {rg(sp100)} so với sparrow. "Truyền thống" là cài đặt nhóm tự viết, không phải CAD thương mại.</>} />
          <Kpi label="AI dự báo số bộ (eval-200)" value={vp(ev.feat_only.exact.v, 0)} tone="rival" source={ev.source}
            sub={<>Đúng số bộ chỉ từ đặc trưng rập, ≈ 1 ms (tính đặc trưng + mô hình). Sai số vải {vd(ev.feat_only.mape.v, 2)}% [{vd(ev.feat_only.mape.lo, 2)}; {vd(ev.feat_only.mape.hi, 2)}]. Sau 2 s chạy kas: {vd(ev.two_stage_2s.mape.v, 2)}%.</>} />
          <Kpi label="Trả lời sớm ở 5 s" value={`${vp(g90.coverage)} @ ${vp(g90.acc)}`} tone="rival" source={f.gating.source}
            sub={<>Tỉ lệ đơn AI tự tin trả lời đúng ≥ 90%. Ngưỡng nới: {vp(g85.coverage)} đơn @ {vp(g85.acc)}. CV 400 bộ.</>} />
        </div>
        <p className="mt-3 text-xs text-muted">Mua vải (CV 400 bộ): quy tắc n−1 thiếu {vp(purchase["n-1"].short, 0)} nhưng dư +{vd(purchase["n-1"].overbuy_pct, 1)}%; conformal α=5% thiếu {vp(purchase.conf5.short)}, dư +{vd(purchase.conf5.overbuy_pct, 2)}% (xem tab AI dự báo).</p>
      </section>

      <section aria-labelledby="go" className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <h2 id="go" className="sr-only">Đi tới</h2>
        {[["compare", "Tối ưu sơ đồ", "So sánh phương pháp, trình xem bố cục, replay."], ["forecast", "AI dự báo", "Dự báo từng instance, dự phòng theo độ tin cậy, mua vải."],
          ["business", "Doanh nghiệp", "Máy tính ROI với giả định có thể chỉnh."], ["verify", "Kiểm chứng", "Tính hợp lệ, tập dữ liệu, fresh150."]].map(([k, t, d]) => (
          <a key={k} href={href(k)} className={cn("card group flex items-start justify-between gap-2 p-4 transition-colors hover:bg-surface2")}>
            <span><span className="block text-[15px] font-semibold">{t}</span><span className="mt-1 block text-[13px] text-muted">{d}</span></span>
            <ChevronRight className="mt-1 h-4 w-4 shrink-0 text-muted group-hover:text-fg" aria-hidden />
          </a>))}
      </section>
      <p className="flex items-center gap-1 text-xs text-muted"><ArrowRight className="h-3 w-3" aria-hidden /> Dữ liệu sinh lúc {p.generated} bởi experiments/dashboard/build_data_v3.py.</p>
    </div>
  );
}
