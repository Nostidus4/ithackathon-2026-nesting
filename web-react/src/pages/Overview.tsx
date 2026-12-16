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
  const e = p.eval200, f = p.forecast, ev = f.eval200, fk = p.fresh150_kas;
  const fr = f.fresh150.status === "ready" ? f.fresh150.result ?? null : null; // fresh150 = primary evidence when present
  const cvg = f.gating.rows;
  const g90 = fr ? { coverage: fr.gating["0.90"].coverage.v as number, acc: fr.gating["0.90"].accuracy_accepted.v as number } : cvg["0.9"];
  const g85 = fr ? { coverage: fr.gating["0.85"].coverage.v as number, acc: fr.gating["0.85"].accuracy_accepted.v as number } : cvg["0.85"];
  const gSrc = fr ? `${f.fresh150.source} (fresh150); CV: ${f.gating.source}` : f.gating.source;
  const st = p.business.savings_table;
  const k10 = st.filter((r) => r.kas === "10 s" && r.kind === "traditional").map((r) => r.saving);
  const t100s = st.filter((r) => r.kas === "100 s" && r.kind === "traditional").map((r) => r.saving);
  const sp100free = (st.find((r) => r.kas === "100 s" && r.vs === "sparrow cùng 100 s")?.saving ?? NaN) / 100;
  const sGrain = p.business.s_options.find((o) => o.vs === "grain")?.value ?? 0.029;
  const rg = (a: number[]) => `${vd(Math.min(...a), 1)}–${vd(Math.max(...a), 1)}%`;
  const t100 = p.fair_T100, t10 = p.fair_T10;
  const exactFeat = fr ? fr.feat_only.exact.v : ev.feat_only.exact.v, mapeFeat = fr ? fr.feat_only.MAPE.v : ev.feat_only.mape.v;
  const buy = fr?.headline_no_shortfall?.safe_alpha5;
  const cvPurchase = f.purchase.rows;
  return (
    <div className="mx-auto max-w-6xl space-y-12 px-4 py-10 md:px-6 md:py-14">
      <PageHead eyebrow="KAS-AI" title="Hệ thống lập sơ đồ cắt thông minh cho doanh nghiệp may"
        lead="Mô hình dự báo tiêu hao vải ước tính nhanh số bộ và lượng vải, KAS tối ưu sơ đồ cắt và xuất kết quả đã kiểm tra hợp lệ. Mọi tầng đều có dự phòng: bị ngắt lúc nào cũng có sơ đồ hợp lệ." />

      <section aria-labelledby="pipe">
        <h2 id="pipe" className="label-xs mb-3">Luồng xử lý</h2>
        <ol className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <Step n="1" t="Đầu vào" time="t = 0" tone="grey">Bộ rập (1 bộ × n), JSON theo đề. Vải {String(p.validity.dataset_facts.fabric)}.</Step>
          <Step n="2" t="Dự báo nhanh" time="≈ 1 ms" tone="orange">21 đặc trưng rập. Đúng số bộ {vp(exactFeat, 0)}, sai số vải {vd(mapeFeat, 2)}% ({fr ? "fresh150" : "eval-200"}). Dùng để báo giá, chưa cần xếp sơ đồ.</Step>
          <Step n="3" t="KAS tối ưu" time={`dự phòng < 1 s → ${e.time_budget} s`} tone="blue">Khối k bộ (sparrow) ghép bằng DP, tốt dần theo thời gian (anytime). Có kết quả hợp lệ ở mọi thời điểm.</Step>
          <Step n="4" t="Dự báo hai bước" time={`t = ${f.t_stop} s`} tone="orange">Nghiệm tạm + rập: đủ chắc thì trả lời ({vp(g90.coverage)} đơn, đúng {vp(g90.acc)}); chưa chắc thì chờ bước 5.</Step>
          <Step n="5" t="Sơ đồ cuối" time={`t ≤ ${e.time_budget} s`} tone="green">n/UB {vd((fk ?? e).nub, 4)}, {(fk ?? e).invalid} lỗi hợp lệ / {(fk ?? e).n_instances}{fk ? " (fresh150)" : ""}. Xuất JSON và DXF (round-trip sai số {(p.export.roundtrip_mm * 1e10).toFixed(0)}×10⁻¹⁰ mm); đọc DXF/CAD đầu vào là hướng mở rộng.</Step>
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
          {fk ? <Kpi label="n/UB trên fresh150 (kiểm chứng mới)" value={vd(fk.nub, 4)} source={`${fk.source}; UB tính từ results/dataset_analysis/pieces.csv`}
            sub={<>{fk.n_instances} instance chưa từng dùng, kas mặc định, {fk.time_budget} s, Σn = {fk.sum_n}, CI95 [{vd(fk.nub_ci95[0], 3)}; {vd(fk.nub_ci95[1], 3)}]. eval-200: {vd(e.nub, 4)}.</>} />
            : <Kpi label="n/UB trên eval-200" value={vd(e.nub, 4)} source={`${e.source} + results/bench/ai_forecast/features_all.json`} sub={<>{e.n_instances} instance giữ lại, {e.time_budget} s. CI95 [{vd(e.nub_ci95[0], 3)}; {vd(e.nub_ci95[1], 3)}].</>} />}
          <Kpi label="Hợp lệ" value={`${e.invalid + (fk?.invalid ?? 0)} lỗi`} tone="good" source={`${e.source}${fk ? "; " + fk.source : ""}; logs/experiment_log.md`}
            sub={<>/ {e.n_instances + (fk?.n_instances ?? 0)} lượt ({e.n_instances} eval-200{fk ? ` + ${fk.n_instances} fresh150` : ""}, rust_validate). Thời gian tối đa {vd(Math.max(e.wall_max, fk?.wall_max ?? 0), 1)} s, RAM đỉnh {vd(e.ram_peak_kb / 1024, 0)} MB.</>} />
          {t100 && <Kpi label="So với sparrow, cùng ngân sách" tone="rival" value={`${vd(t100.kas_nub, 4)} vs ${vd(t100.sparrow_nub, 4)}`} source="results/bench/compare/runs.jsonl (qua summary.json: fair_compare)"
            sub={<>mini-30, cùng wall {t100.T} s: thắng/hoà/thua {t100.wins}/{t100.ties}/{t100.losses}.{t10 && <> Ở {t10.T} s: {vd(t10.kas_nub, 4)} vs {vd(t10.sparrow_nub, 4)} ({t10.wins}/{t10.ties}/{t10.losses}).</>}</>} />}
          <Kpi label="Tiết kiệm vải so với sparrow" tone="good" value={`−${vd(sp100free * 100, 1)}%`} source={`${p.business.savings_source}; ${p.business.source}`}
            sub={<>Vải/bộ, xoay tự do, cùng 100 s (mini-30). Khi canh sợi 0°/180°: −{vd(sGrain * 100, 1)}%. Thứ yếu, so với truyền thống tự cài (không phải CAD thương mại): {rg(t100s)} ở 100 s, {rg(k10)} cho KAS 10 s so với truyền thống ≤ 120 s.</>} />
          <Kpi label={fr ? "Dự báo số bộ (fresh150)" : "Dự báo số bộ (eval-200)"} value={vp(fr ? fr.two_stage.exact.v : ev.two_stage_2s.exact.v, 1)} tone="rival" source={fr ? `${f.fresh150.source}; CV: ${f.cv400.source}` : ev.source}
            sub={fr ? <>Đúng số bộ, mô hình hai giai đoạn đóng băng [{vp(fr.two_stage.exact.lo, 0)}; {vp(fr.two_stage.exact.hi, 0)}], sai số vải {vd(fr.two_stage.MAPE.v, 2)}%. Chỉ đặc trưng rập (≈ 1 ms): {vp(fr.feat_only.exact.v, 1)}. CV 400 bộ: {vp(f.cv400.metrics.two_stage.exact, 1)}.</>
              : <>Chỉ đặc trưng rập (≈ 1 ms, tính đặc trưng + mô hình): {vp(ev.feat_only.exact.v, 0)}; sau 2 s kas: {vp(ev.two_stage_2s.exact.v, 0)}.</>} />
          <Kpi label="Trả lời sớm ở 5 s" value={`${vp(g90.coverage)} @ ${vp(g90.acc)}`} tone="rival" source={gSrc}
            sub={<>Tỉ lệ đơn AI tự tin, độ đúng của phần được trả lời. Ngưỡng nới: {vp(g85.coverage)} đơn @ {vp(g85.acc)}.{fr && <> CV 400 bộ: {vp(cvg["0.9"].coverage)} @ {vp(cvg["0.9"].acc)} và {vp(cvg["0.85"].coverage)} @ {vp(cvg["0.85"].acc)}.</>}</>} />
        </div>
        <p className="mt-3 text-xs text-muted">Mua vải: {buy ? <>fresh150, conformal α=5%: {vp(buy.no_shortfall.v, 1)} đơn không thiếu vải, dư +{vd(buy.overbuy_pct.v, 2)}%; </> : null}CV 400 bộ: quy tắc n−1 thiếu {vp(cvPurchase["n-1"].short, 0)} nhưng dư +{vd(cvPurchase["n-1"].overbuy_pct, 1)}%, conformal α=5% thiếu {vp(cvPurchase.conf5.short)}, dư +{vd(cvPurchase.conf5.overbuy_pct, 2)}% (xem tab Dự báo tiêu hao).</p>
      </section>

      <section aria-labelledby="go" className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <h2 id="go" className="sr-only">Đi tới</h2>
        {[["compare", "Tối ưu sơ đồ", "So sánh phương pháp, trình xem bố cục, replay."], ["forecast", "Dự báo tiêu hao", "Dự báo từng instance, dự phòng theo độ tin cậy, mua vải."],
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
