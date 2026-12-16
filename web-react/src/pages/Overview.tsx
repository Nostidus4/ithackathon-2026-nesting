import { ArrowUpRight, BrainCircuit, Briefcase, Cpu, FileCheck2, FileJson2, GitBranch, ShieldCheck, Workflow, Zap } from "lucide-react";
import { motion } from "framer-motion";
import { useApp } from "../lib/app";
import { useProduct, vd, vp } from "../lib/product";
import { href } from "../route";
import { Card, CardHead, DotMatrix, Legend, MiniBars, MiniHist, Page, PageError, PageHeader, PageLoading, Pill, Spark, Stat, onArrowNav } from "../components/ds";
import { HeroReplay } from "../components/HeroReplay";
import { Tip } from "../components/ui/tooltip";

export default function Overview() {
  const { s, reduceMotion } = useApp();
  const { p, err } = useProduct();
  if (err) return <PageError msg={err} />;
  if (!p) return <PageLoading />;
  const e = p.eval200, f = p.forecast, fk = p.fresh150_kas;
  const fr = f.fresh150.status === "ready" ? f.fresh150.result ?? null : null;
  const head = fk ?? e;
  const st = p.business.savings_table;
  const sp100 = st.find((r) => r.kas === "100 s" && r.vs === "sparrow cùng 100 s")?.saving ?? NaN;
  const sGrain = (p.business.s_options.find((o) => o.vs === "grain")?.value ?? NaN) * 100;
  const byT = s.fair_compare?.by_T ?? [];
  const exact = fr ? fr.two_stage.exact : f.eval200.two_stage_2s.exact;
  const g90 = fr ? { c: fr.gating["0.90"].coverage.v as number, a: fr.gating["0.90"].accuracy_accepted.v as number } : { c: f.gating.rows["0.9"].coverage, a: f.gating.rows["0.9"].acc };
  const runs = e.n_instances + (fk?.n_instances ?? 0), invalid = e.invalid + (fk?.invalid ?? 0);
  const wallMax = Math.max(e.wall_max, fk?.wall_max ?? 0);
  const hero = s.story.hero_instance ?? "set_000278", heroKey = s.story.headline.kas_key;

  const steps = [
    { icon: FileJson2, t: "Đầu vào", time: "t = 0", c: "var(--base-fill)", tip: <>Bộ rập JSON theo đề, vải {String(p.validity.dataset_facts.fabric)}.</> },
    { icon: Zap, t: "Dự báo nhanh", time: "≈ 1 ms", c: "var(--rival-fill)", tip: <>21 đặc trưng rập → số bộ, lượng vải. Đúng {vp(fr ? fr.feat_only.exact.v : f.eval200.feat_only.exact.v, 0)} số bộ. Dùng để báo giá.</> },
    { icon: Cpu, t: "KAS tối ưu", time: `< 1 s → ${e.time_budget} s`, c: "var(--kas)", tip: <>Khối k bộ ghép bằng quy hoạch động, tốt dần theo thời gian; luôn có nghiệm hợp lệ.</> },
    { icon: GitBranch, t: "Dự báo hai bước", time: `t = ${f.t_stop} s`, c: "var(--rival-fill)", tip: <>Đủ chắc thì trả lời sớm ({vp(g90.c)} đơn, đúng {vp(g90.a)}); chưa chắc thì chờ sơ đồ cuối.</> },
    { icon: FileCheck2, t: "Sơ đồ cuối", time: `≤ ${e.time_budget} s`, c: "var(--good)", tip: <>Validator chính xác, xuất JSON + DXF (round-trip {(p.export.roundtrip_mm * 1e10).toFixed(0)}×10⁻¹⁰ mm).</> },
  ];

  return (
    <Page>
      <PageHeader title="Tổng quan" sub="Xếp rập lên tấm vải 6000 × 1500 mm và dự báo lượng vải cần mua — kiểm chứng trên dữ liệu mới."
        actions={<><Pill tone="good">{invalid} nghiệm lỗi / {runs} lượt</Pill><span className="num text-[11.5px] text-subtle">dữ liệu {p.generated.slice(0, 10)}</span></>} />

      <Card className="overflow-hidden">
        <HeroReplay set={hero} runKey={heroKey} height={340} />
      </Card>

      <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {[
          <Stat key="a" label={fk ? `n/UB · ${fk.n_instances} instance mới` : `n/UB · eval-200`} value={vd(head.nub, 3)} tone="kas"
            source={`${(fk ?? e).source}; UB = ⌊diện tích tấm / diện tích bộ⌋`}
            sub={<>CI95 [{vd(head.nub_ci95[0], 3)}; {vd(head.nub_ci95[1], 3)}]{fk && <> · eval-200 {vd(e.nub, 3)}</>}</>}
            visual={<><MiniHist values={head.nubs} lo={0.7} hi={0.95} bins={25} mark={head.nub} /><div className="num mt-1 flex justify-between text-[10px] text-subtle"><span>0,70</span><span>phân bố từng instance</span><span>0,95</span></div></>} />,
          <Stat key="b" label="Vải / bộ so với sparrow" value={`−${vd(sp100, 1)}%`} tone="good" source={`${p.business.savings_source}; ${s.fair_compare?.source ?? ""}`}
            sub={<>cùng 100 s, 8 luồng · canh sợi 0/180°: −{vd(sGrain, 1)}%</>}
            visual={byT.length > 1 ? <><Spark height={42} series={[{ v: byT.map((r) => r.sparrow_nub), color: "var(--rival-fill)", dashed: true }, { v: byT.map((r) => r.kas_nub), color: "var(--kas)", area: true }]} />
              <div className="mt-1 flex items-center justify-between"><Legend items={[{ color: "var(--kas)", label: "KAS" }, { color: "var(--rival-fill)", label: "sparrow", dashed: true }]} className="!text-[10.5px]" /><span className="num text-[10px] text-subtle">n/UB · {byT[0].T}→{byT[byT.length - 1].T} s</span></div></> : null} />,
          <Stat key="c" label={`Dự báo đúng số bộ${fr ? " · fresh150" : ""}`} value={vp(exact.v, 0)} tone="rival" source={fr ? f.fresh150.source ?? "" : f.eval200.source}
            sub={<>CI95 [{vp(exact.lo, 0)}; {vp(exact.hi, 0)}] · sai số vải {vd(fr ? fr.two_stage.MAPE.v : f.eval200.two_stage_2s.mape.v, 2)}%</>}
            visual={fr ? <MiniBars max={1} format={(v) => vp(v, 0)} rows={[{ label: "Hằng số", v: fr.const.exact.v, color: "var(--base-fill)" }, { label: "Chỉ rập", v: fr.feat_only.exact.v, color: "var(--rival-fill)" }, { label: "Hai bước", v: fr.two_stage.exact.v, color: "var(--rival)", strong: true }]} /> : null} />,
          <Stat key="d" label="Nghiệm không hợp lệ" value={String(invalid)} unit={`/ ${runs} lượt`} tone="good" source={`${e.source}${fk ? "; " + fk.source : ""} (rust_validate)`}
            sub={<>eval-200 + fresh150 · wall tối đa {vd(wallMax, 1)} s / {e.time_budget} s</>}
            visual={<DotMatrix total={runs} bad={invalid} cols={50} />} />,
        ].map((el, i) => (
          <motion.div key={i} className="flex" initial={reduceMotion ? false : { opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.06 * i, duration: 0.35, ease: [0.16, 1, 0.3, 1] }}>
            <div className="flex w-full [&>*]:w-full">{el}</div>
          </motion.div>))}
      </div>

      <Card className="mt-4">
        <CardHead title="Luồng xử lý" hint="Mỗi tầng có dự phòng: bị ngắt lúc nào cũng có sơ đồ hợp lệ." action={<Pill tone="kas">anytime</Pill>} />
        <ol className="relative grid grid-cols-2 gap-y-5 px-5 pb-5 pt-5 sm:grid-cols-5" aria-label="Năm bước xử lý">
          <span className="absolute left-[10%] right-[10%] top-[42px] hidden h-px sm:block" style={{ background: "linear-gradient(90deg, var(--base-fill), var(--rival-fill), var(--kas), var(--rival-fill), var(--good))" }} aria-hidden />
          {steps.map((x, i) => (
            <Tip key={x.t} content={x.tip}>
              <li tabIndex={0} className="relative flex cursor-default flex-col items-center gap-2 rounded-lg px-1 text-center outline-none">
                <span className="grid h-11 w-11 place-items-center rounded-full border-2 bg-surface" style={{ borderColor: x.c, color: x.c }}><x.icon className="h-5 w-5" aria-hidden /></span>
                <span className="text-[13px] font-semibold leading-tight"><span className="num mr-1 text-subtle">{i + 1}</span>{x.t}</span>
                <span className="num rounded-md bg-surface2 px-1.5 py-0.5 text-[11px] text-muted">{x.time}</span>
              </li>
            </Tip>))}
        </ol>
      </Card>

      <nav aria-label="Đi tới" className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4" onKeyDown={onArrowNav}>
        {[
          { k: "compare", t: "Tối ưu sơ đồ", d: "KAS vs sparrow, cùng ngân sách", icon: Workflow, c: "var(--kas)" },
          { k: "forecast", t: "Dự báo tiêu hao", d: "Số bộ, lượng vải, mua an toàn", icon: BrainCircuit, c: "var(--rival-fill)" },
          { k: "business", t: "Doanh nghiệp", d: "ROI theo số liệu của xưởng", icon: Briefcase, c: "var(--good)" },
          { k: "verify", t: "Kiểm chứng", d: "Hợp lệ, thời gian, dữ liệu", icon: ShieldCheck, c: "var(--base)" },
        ].map((x) => (
          <a key={x.k} href={href(x.k)} className="card card-hover group flex items-center gap-3 p-4">
            <span className="grid h-9 w-9 shrink-0 place-items-center rounded-lg" style={{ background: `color-mix(in srgb, ${x.c} 12%, transparent)`, color: x.c }}><x.icon className="h-[18px] w-[18px]" aria-hidden /></span>
            <span className="min-w-0 flex-1"><span className="block text-[13.5px] font-semibold">{x.t}</span><span className="block truncate text-[12px] text-muted">{x.d}</span></span>
            <ArrowUpRight className="h-4 w-4 shrink-0 text-subtle transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5 group-hover:text-fg" aria-hidden />
          </a>))}
      </nav>
    </Page>
  );
}
