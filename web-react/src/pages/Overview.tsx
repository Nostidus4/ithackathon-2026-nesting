import { useApp } from "../lib/app";
import { roi, useProduct, vd, vp } from "../lib/product";
import { href } from "../route";
import { BigNum, Fig, Lede, NumRow, Page, PageError, PageLoading, ReadNext, Section } from "../components/ds";
import { FairLine, RoiSentence } from "../components/edcharts";
import { HeroReplay } from "../components/HeroReplay";
import { MethodStrips } from "../components/MethodStrips";

export default function Overview() {
  const { s } = useApp();
  const { p, err } = useProduct();
  if (err) return <PageError msg={err} />;
  if (!p) return <PageLoading />;
  const e = p.eval200, f = p.forecast, fk = p.fresh150_kas;
  const fr = f.fresh150.status === "ready" ? f.fresh150.result ?? null : null;
  const head = fk ?? e;
  const st = p.business.savings_table;
  const hl = p.business.headline;
  const sp100 = hl?.saving ?? st.find((r) => r.kas === "100 s" && r.vs === "sparrow cùng 100 s")?.saving ?? NaN;
  const sGrain = (p.business.s_options.find((o) => o.vs === "grain")?.value ?? NaN) * 100;
  const byT = s.fair_compare?.by_T ?? [];
  const exact = fr ? fr.two_stage.exact : f.eval200.two_stage_2s.exact;
  const mape = fr ? fr.two_stage.MAPE.v : f.eval200.two_stage_2s.mape.v;
  const g90 = fr ? { c: fr.gating["0.90"].coverage.v as number, a: fr.gating["0.90"].accuracy_accepted.v as number } : { c: f.gating.rows["0.9"].coverage, a: f.gating.rows["0.9"].acc };
  const runs = e.n_instances + (hl?.kas_runs ?? fk?.n_instances ?? 0), invalid = e.invalid + (hl?.kas_invalid ?? fk?.invalid ?? 0);
  const wallMax = Math.max(e.wall_max, fk?.wall_max ?? 0);
  const hero = s.story.hero_instance ?? "set_000278", kasKey = s.story.headline.kas_key, rivalKey = s.story.headline.rival_key;
  const nOf = (k: string) => s.methods.find((m) => m.key === k)?.results[hero]?.n;
  const nK = nOf(kasKey) ?? 0, nS = nOf(rivalKey) ?? 0;
  const inst = s.instances[hero];
  const r0 = roi(p.business.defaults);
  const strips = ["shelf", "base_C", "base_A", rivalKey, kasKey];

  const steps = [
    { c: "var(--ink)", t: "Đầu vào", time: "t = 0", d: <>Bộ rập JSON theo đề, vải {String(p.validity.dataset_facts.fabric)}.</> },
    { c: "var(--c-teal)", t: "Dự báo nhanh", time: "≈ 1 ms", d: <>21 đặc trưng rập cho ra số bộ và lượng vải; đúng {vp(fr ? fr.feat_only.exact.v : f.eval200.feat_only.exact.v, 0)} số bộ. Dùng để báo giá.</> },
    { c: "var(--kas)", t: "KAS tối ưu", time: `< 1 s → ${e.time_budget} s`, d: <>Khối k bộ ghép bằng quy hoạch động, tốt dần theo thời gian; bị ngắt lúc nào cũng có nghiệm hợp lệ.</>, kas: true },
    { c: "var(--c-teal)", t: "Dự báo hai bước", time: `t = ${f.t_stop} s`, d: <>Đủ chắc thì trả lời sớm ({vp(g90.c, 0)} đơn, đúng {vp(g90.a, 0)}); chưa chắc thì chờ sơ đồ cuối.</> },
    { c: "var(--c-plum)", t: "Sơ đồ cuối", time: `≤ ${e.time_budget} s`, d: <>Validator chính xác, xuất JSON và DXF (sai số round-trip {(p.export.roundtrip_mm * 1e10).toFixed(0)}×10⁻¹⁰ mm).</> },
  ];

  return (
    <Page>
      <Lede kicker={<>Sơ đồ cắt · quần tây, khổ vải {vd(s.fabric.W, 0)} mm</>}
        title={<>Trên cùng một tấm vải, KAS xếp được <em>{nK} bộ quần</em>. Kết quả tốt nhất của sparrow: {nS}.</>}
        dek={<>Trên {head === fk ? `${fk!.n_instances} bộ rập mới` : `${e.n_instances} bộ rập eval-200`}, KAS đạt trung bình {vd(head.nub * 100, 1)} % số bộ tối đa theo lý thuyết, và trong {runs} lượt chạy chưa lần nào cho ra một sơ đồ sai.</>}
        aside={<BigNum value={`−${vd(sp100, 1)}`} unit="%" tone="kas" size={104}>vải cho mỗi bộ quần so với sparrow, cùng 100 giây, trung bình hai seed trên {hl?.n_instances ?? 147} bộ rập mới (bỏ {hl?.n_excluded ?? 3} bộ sparrow thất bại). Buộc canh sợi 0/180°: <b>−{vd(sGrain, 1)} %</b>.</BigNum>} />

      <div className="relative left-1/2 mt-8 w-[100vw] max-w-[1440px] -translate-x-1/2 px-1 sm:px-4 md:px-8">
        <HeroReplay set={hero} runKey={kasKey} height={380} />
        <p className="mx-[18px] mt-3 max-w-[70em] text-[13px] leading-relaxed text-muted">
          <b className="font-semibold text-fg">Sơ đồ thật, bộ rập {hero}, tấm {vd(s.fabric.L, 0)} × {vd(s.fabric.W, 0)} mm.</b> Mỗi đường viền là một chi tiết rập: {inst?.per_kit} chi tiết cho một bộ, {(inst?.per_kit ?? 0) * nK} chi tiết cho cả tấm. Tô cam là một bộ trọn vẹn, đúng bằng phần chênh với sparrow. Bấm ▶ để xem số bộ tăng dần theo thời gian giải.
        </p>
      </div>

      <Section title="Năm cách xếp cùng một bộ rập" lead={<>Cùng {inst?.n_types} loại chi tiết, cùng tấm vải {vd(s.fabric.L, 0)} × {vd(s.fabric.W, 0)} mm. Khác nhau chỉ ở cách đặt. Trần lý thuyết của bộ rập này là {inst?.UB} bộ.</>}>
        <div className="grid gap-10 lg:grid-cols-[300px_minmax(0,1fr)]">
          <div className="prose-ed max-w-[34em]">
            <p className="dropcap">Xếp theo kệ, cách đơn giản nhất, chỉ được {nOf("shelf")} bộ: các chi tiết dài nằm thẳng hàng và để lại những khoảng trống không dùng tới.</p>
            <p>Các thuật toán truyền thống, xếp đa giác không chồng lấn rồi tìm kiếm cục bộ, lên được {nOf("base_C")} đến {nOf("base_A")} bộ sau khoảng hai phút. Sparrow, một bộ giải mã nguồn mở hiện đại, đạt {nS}.</p>
            <p>KAS đặt được bộ thứ {nK} trong chưa tới 100 giây.</p>
          </div>
          <MethodStrips set={hero} keys={strips} kasKey={kasKey} />
        </div>
      </Section>

      <Section band title="Không phải một ví dụ may mắn" lead="Các con số dưới đây đo trên những bộ rập không dùng trong quá trình phát triển thuật toán.">
        <NumRow items={[
          { v: vd(head.nub, 3), c: "var(--c-indigo)", label: "n/UB trung bình", text: <>trên {fk ? `${fk.n_instances} bộ rập mới` : "eval-200"}. CI95 {vd(head.nub_ci95[0], 3)} đến {vd(head.nub_ci95[1], 3)}.</>, source: (fk ?? e).source },
          { v: `−${vd(sp100, 1)}`, unit: "%", sig: true, label: "Vải cho mỗi bộ", text: <>so với sparrow, cùng 100 giây, trung bình hai seed trên {hl?.n_instances ?? 150} bộ rập mới (bỏ {hl?.n_excluded ?? 3} bộ sparrow thất bại). Buộc canh sợi 0/180°: −{vd(sGrain, 1)} %.</>, source: hl?.source ?? p.business.savings_source },
          { v: vd(exact.v * 100, 0), unit: "%", c: "var(--c-teal)", label: "Dự báo đúng số bộ", text: <>chỉ sau {f.t_stop} giây, trước khi chạy xong. Sai số vải {vd(mape, 2)} %.</>, source: f.fresh150.source ?? f.eval200.source },
          { v: invalid, unit: `/ ${runs}`, c: "var(--c-plum)", label: "Sơ đồ không hợp lệ.", text: <>Mọi lượt chạy đều được kiểm lại chồng lấn và biên vải; chậm nhất {vd(wallMax, 1)} s.</>, source: `${e.source}${fk ? "; " + fk.source : ""}` },
          { v: Number.isFinite(r0.payback) ? vd(r0.payback, 0) : "—", unit: "ngày", c: "var(--c-ochre)", label: "Hoàn vốn", text: <>ở giả định thận trọng: chỉ tiết kiệm {vd(r0.s * 100, 0)} % vải.</>, source: p.business.formula.payback },
        ]} />
      </Section>

      <Section title="Cho thêm thời gian, sparrow vẫn không đuổi kịp" lead={<>Hai bộ giải chạy lần lượt trên cùng máy, cùng tổng thời gian, 8 luồng mỗi bên, trên {byT[0]?.paired ?? 30} bộ rập.</>}>
        <div className="grid gap-x-16 gap-y-12 lg:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)]">
          <Fig source={`${s.fair_compare?.source ?? ""}. n/UB = số bộ xếp được ÷ trần lý thuyết.`}><FairLine rows={byT} /></Fig>
          <Fig title={<span className="kicker">Thử với xưởng của bạn</span>}>
            <RoiSentence b={p.business} />
            <a className="link mt-4 inline-block text-[13.5px]" href={href("business")}>Mở máy tính hoàn vốn đầy đủ →</a>
          </Fig>
        </div>
      </Section>

      <Section title="Năm bước, lúc nào cũng có sơ đồ hợp lệ" lead="Mỗi tầng có dự phòng: bị ngắt ở bất kỳ thời điểm nào, hệ thống vẫn trả về một sơ đồ dùng được.">
        <ol className="grid gap-x-6 gap-y-8 sm:grid-cols-2 lg:grid-cols-5">
          {steps.map((x, i) => (
            <li key={x.t} className="border-t-[4px] pt-3" style={{ borderColor: x.c }}>
              <p className="flex items-baseline justify-between gap-2"><span className="num text-[12px] text-muted">0{i + 1}</span><span className="num text-[12px] text-muted">{x.time}</span></p>
              <p className="serif mt-1 text-[22px] font-medium leading-tight">{x.t}</p>
              <p className="mt-2 text-[13.5px] leading-snug text-muted">{x.d}</p>
            </li>))}
        </ol>
      </Section>

      <div className="pt-16 md:pt-20">
        <ReadNext items={[
          { href: href("compare"), t: "Tối ưu sơ đồ", d: "KAS và sparrow, cùng ngân sách, từng bộ rập", c: "var(--c-indigo)" },
          { href: href("forecast"), t: "Dự báo tiêu hao", d: "Số bộ, lượng vải, mua an toàn", c: "var(--c-teal)" },
          { href: href("business"), t: "Doanh nghiệp", d: "Hoàn vốn theo số liệu của xưởng", c: "var(--c-ochre)" },
          { href: href("verify"), t: "Kiểm chứng", d: "Hợp lệ, thời gian, dữ liệu", c: "var(--c-plum)" },
        ]} />
      </div>
    </Page>
  );
}
