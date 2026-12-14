import { useEffect, useMemo, useRef, useState } from "react";
import { useInView } from "framer-motion";
import { ArrowRight, FileSearch, PlayCircle, ShieldCheck } from "lucide-react";
import { useApp } from "../lib/app";
import { go, href } from "../route";
import { fmt, kitColors, mean, roleVar, stats } from "../lib/data";
import { BarList, CountUp, Dumbbell, Legend, type BarRow } from "../components/charts";
import { FairChip } from "../components/FairChip";
import { Callout, SectionHead } from "../components/ui/misc";
import { LayoutCanvas } from "../viewer/LayoutCanvas";
import { useViewStore } from "../viewer/viewStore";
import { CommitCurve } from "../viewer/ReplayBar";
import { ReplayPlayer, axisFor, kitRanks, useClock } from "../viewer/replay";
import { DemoBar, DemoCtx, SCENES, useDemo, useDemoController } from "../story/demo";
import { useHero } from "../story/useHero";
import type { Drawable } from "../types";
import { cn } from "../lib/utils";

/* ------------------------------------------------------------------ hero figure */
function HeroFigure({ restart }: { restart: number }) {
  const { s, theme, reduceMotion } = useApp();
  const { hero, defs, kas, replay } = useHero();
  const store = useViewStore(s.fabric.L, s.fabric.W);
  const real = !!replay;
  const player = useMemo(() => {
    if (!replay || !defs) return null;
    const ax = axisFor(replay.snapshots.map((x) => x.t), replay.time_budget);
    return new ReplayPlayer(replay, defs, ax);
  }, [replay, defs]);
  const clock = useClock(9, reduceMotion);
  const [p, setP] = useState(reduceMotion ? 1 : 0);
  const ranks = useMemo(() => (kas ? kitRanks(kas) : null), [kas]);
  const nKits = ranks?.size ?? 0;

  useEffect(() => {
    if (reduceMotion) { setP(1); clock.setU(1); return; }
    if (real) { clock.setU(0); setTimeout(() => clock.play(), 350); return; }
    let id = 0; const t0 = performance.now() + 350; const D = 5500;
    setP(0);
    const tick = (n: number) => { const u = Math.min(1, Math.max(0, (n - t0) / D)); setP(1 - Math.pow(1 - u, 2.2)); if (u < 1) id = requestAnimationFrame(tick); };
    id = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(id);
  }, [restart, real, reduceMotion, kas]); // eslint-disable-line react-hooks/exhaustive-deps

  const scene = player ? player.sceneAt(clock.u) : null;
  const dr: Drawable | null = real ? (scene?.drawable ?? null) : kas;
  const kitAlpha = useMemo(() => (real || !ranks ? undefined : (k: number) => Math.max(0, Math.min(1, p * (nKits + 1) - (ranks.get(k) ?? 0)))), [real, ranks, p, nKits]);
  const shown = real ? (scene?.n ?? 0) : Math.min(nKits, Math.floor(p * (nKits + 1)));
  return (
    <div className="relative overflow-hidden rounded-2xl border border-line bg-surface">
      <div className="grid-bg aspect-[3.4/1] w-full">
        <LayoutCanvas drawable={dr} store={store} theme={theme} colorBy="kit" kitAlpha={kitAlpha} interactive={false} ruler={false} reduceMotion={reduceMotion}
          label={`Bố cục thật ${hero ?? ""} do KAS tìm ra: ${nKits} kit trên vải 6000 × 1500 mm`} />
      </div>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 border-t border-line px-4 py-2.5 text-xs text-muted">
        <span className="font-medium text-fg"><span className="mono">{hero}</span> · <span className="tnum" data-testid="hero-n">{shown}</span> / <span className="tnum">{s.story.hero_ub}</span> kit</span>
        <span>{real ? "Replay thật của solver" : "Hoạt cảnh dựng lại từ bố cục cuối (không phải quỹ đạo của solver)"}</span>
        <a className="ml-auto inline-flex items-center gap-1 font-medium text-kas hover:underline" href={href("viewer", { ds: "mini_30", set: hero ?? "", a: s.story.headline.kas_key, b: s.story.headline.rival_key })}>Mở trong Bố cục <ArrowRight className="h-3.5 w-3.5" /></a>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ problem figure */
function PieceGallery() {
  const { s } = useApp();
  const { defs, doc } = useHero();
  if (!defs || !doc) return <div className="skeleton h-40" />;
  return (
    <ul className="grid grid-cols-4 gap-2 sm:grid-cols-5" aria-label={`${defs.length} loại mảnh của một kit`}>
      {defs.map((d, i) => {
        let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
        if (d.r !== undefined) { x0 = y0 = -d.r; x1 = y1 = d.r; } else for (let k = 0; k < d.pts.length; k += 2) { x0 = Math.min(x0, d.pts[k]); x1 = Math.max(x1, d.pts[k]); y0 = Math.min(y0, d.pts[k + 1]); y1 = Math.max(y1, d.pts[k + 1]); }
        const w = x1 - x0, h = y1 - y0, m = Math.max(w, h) * 1.1;
        const path = d.r !== undefined ? "" : "M" + Array.from({ length: d.pts.length / 2 }, (_, k) => `${d.pts[2 * k].toFixed(0)} ${(-d.pts[2 * k + 1]).toFixed(0)}`).join("L") + "Z";
        return (
          <li key={i} className="grid aspect-square place-items-center rounded-xl bg-surface2 p-1.5" title={`${d.id} · ${Math.round(d.area).toLocaleString("vi-VN")} mm² · x${doc.pieces[i].q}`}>
            <svg viewBox={`${(x0 + x1) / 2 - m / 2} ${-(y0 + y1) / 2 - m / 2} ${m} ${m}`} className="h-full w-full" aria-hidden>
              {d.r !== undefined ? <circle cx={0} cy={0} r={d.r} fill="var(--kas)" opacity={0.75} /> : <path d={path} fill="var(--kas)" opacity={0.75} stroke="var(--kas)" strokeWidth={m / 60} strokeLinejoin="round" />}
            </svg>
          </li>
        );
      })}
      <li className="col-span-full text-xs text-muted">{s.instances[doc.set]?.n_types} loại mảnh, {s.instances[doc.set]?.per_kit} mảnh/kit (ví dụ <span className="mono">{doc.set}</span>). Mọi mảnh trong một kit phải có đủ mặt.</li>
    </ul>
  );
}

function ProblemSection() {
  const { s, theme, reduceMotion } = useApp();
  const demo = useDemo();
  const { hero, kas } = useHero();
  const store = useViewStore(s.fabric.L, s.fabric.W);
  const ranks = useMemo(() => (kas ? kitRanks(kas) : null), [kas]);
  const nMax = ranks?.size ?? 0, ub = s.story.hero_ub ?? 0;
  const [nSel, setN] = useState<number | null>(null);
  const n = demo.active && demo.scene === 0 && demo.t >= 5.5 ? Math.round(Math.min(1, (demo.t - 5.5) / 6.5) * nMax) : (nSel ?? nMax);
  const kitAlpha = useMemo(() => (ranks ? (k: number) => ((ranks.get(k) ?? 0) < n ? 1 : 0) : undefined), [ranks, n]);
  const info = hero ? s.instances[hero] : null;
  return (
    <section id="bai-toan" className="scroll-mt-16 border-t border-line">
      <div className="mx-auto max-w-6xl px-4 py-20 md:px-6 md:py-28">
        <SectionHead eyebrow="1 · Bài toán" title="Xếp thật nhiều bộ mảnh rập lên một tấm vải"
          lead={<>Mỗi <b className="text-fg">kit</b> là một bộ mảnh rập (đa giác lõm hoặc hình tròn). Cần xếp <b className="text-fg">n</b> kit giống hệt nhau lên vải 6000 × 1500 mm, các mảnh cách nhau ≥ 1 mm, n càng lớn càng tốt. Điểm chất lượng là <b className="text-fg">n / UB</b>, trong đó UB = ⌊diện tích vải / diện tích một kit⌋ là cận trên theo diện tích.</>} />
        <div className="mt-10 grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.6fr)]">
          <div className="card p-5"><p className="label-xs mb-3">Một kit</p><PieceGallery /></div>
          <div className="card overflow-hidden">
            <div className="grid-bg aspect-[3.4/1]"><LayoutCanvas drawable={kas} store={store} theme={theme} colorBy="kit" kitAlpha={kitAlpha} interactive={false} ruler={false} reduceMotion={reduceMotion} label={`Bố cục ${hero} với ${n} kit`} /></div>
            <div className="flex flex-wrap items-center gap-x-5 gap-y-2 border-t border-line px-4 py-3">
              <div><p className="tnum text-3xl font-semibold leading-none tracking-tight" data-testid="problem-n">{n}<span className="text-base font-normal text-muted"> / UB = {ub}</span></p><p className="mt-1 text-xs text-muted">n/UB = <span className="tnum">{ub ? (n / ub).toFixed(3) : "–"}</span></p></div>
              <label className="flex min-w-[180px] flex-1 items-center gap-3 text-xs text-muted">Số kit hiển thị
                <input type="range" min={0} max={nMax} value={n} onChange={(e) => setN(+e.target.value)} aria-label="Số kit hiển thị" className="h-5 flex-1 accent-[var(--kas)]" /></label>
            </div>
          </div>
        </div>
        {info && <p className="mt-4 text-sm text-muted">Diện tích một kit {Math.round(info.A_set).toLocaleString("vi-VN")} mm² → UB = ⌊9 000 000 / {Math.round(info.A_set).toLocaleString("vi-VN")}⌋ = {info.UB}. Đây là cận lý thuyết; bỏ trống giữa các mảnh nên không bao giờ đạt đủ.</p>}
      </div>
    </section>
  );
}

/* ------------------------------------------------------------------ idea section */
function IdeaSection() {
  const { s, theme, reduceMotion } = useApp();
  const demo = useDemo();
  const { hero, acc, kas, doc } = useHero();
  const store = useViewStore(s.fabric.L, s.fabric.W);
  const [step, setStep] = useState(0);
  const refs = useRef<(HTMLLIElement | null)[]>([]);
  const dr = acc ?? kas;
  const blocks = acc?.blocks ?? [];
  const forced = demo.active && demo.scene === 1 ? Math.min(3, Math.floor(demo.t / 4.5)) : null;
  const cur = forced ?? step;
  useEffect(() => {
    if (forced != null) return;
    const io = new IntersectionObserver((es) => { for (const e of es) if (e.isIntersecting) setStep(+((e.target as HTMLElement).dataset.i ?? 0)); }, { rootMargin: "-40% 0px -45% 0px" });
    refs.current.forEach((r) => r && io.observe(r));
    return () => io.disconnect();
  }, [forced]);
  const kitsInBlock0 = useMemo(() => {
    const set = new Set<number>(); if (!dr || !blocks.length) return set;
    for (const it of dr.items) if (it.x >= blocks[0][0] - 1 && it.x <= blocks[0][1] + 1) set.add(it.kit); return set;
  }, [dr, blocks]);
  const kitAlpha = useMemo(() => (cur === 0 && kitsInBlock0.size ? (k: number) => (kitsInBlock0.has(k) ? 1 : 0.14) : undefined), [cur, kitsInBlock0]);
  const kasRun = doc?.runs[s.story.headline.kas_key];
  const commits = s.methods.find((m) => m.key === s.story.headline.kas_key)?.results[hero ?? ""]?.commits ?? [];
  const nBlocks = blocks.length, ks = blocks.map((b) => b[2]);
  const steps = [
    { t: "Khai thác tính lặp", d: <>n kit giống hệt nhau, nên một bố cục tốt gần như là chuỗi các <b>khối nhỏ</b> ({ks.length ? `ở ví dụ này mỗi khối có ${Math.min(...ks)}–${Math.max(...ks)} kit` : "1–4 kit"}) ghép nối tiếp theo chiều dài vải. Chỉ cần tối ưu từng khối, không cần tối ưu cả tấm.</> },
    { t: "Nén từng khối", d: <>Mỗi khối được nén bằng sparrow (giảm chồng lấn, GLS) với vài độ rộng khác nhau. {nBlocks ? <>Ví dụ có <b className="tnum">{nBlocks}</b> khối, các dải nền xen kẽ trong hình.</> : null}</> },
    { t: "Ghép bằng quy hoạch động", d: <>Quy hoạch động theo chiều dài 6000 mm chọn dãy khối cho n lớn nhất; phần đuôi chưa dùng (<span className="tnum">{dr ? Math.round(dr.L - dr.xmax) : "–"}</span> mm) quyết định có thêm được một kit hay không.</> },
    { t: "Anytime, một tiến trình Rust", d: <>Nghiệm hợp lệ có ngay trong chưa đầy 1 s, rồi tốt dần; nghiệm tốt nhất được ghi nguyên tử và validator chạy trước khi xuất. Đồ thị là các commit thật của solver trên instance này.</> },
  ];
  const axis = useMemo(() => axisFor(commits.length ? commits.map((c) => c[0]) : [0.01, 100], kasRun?.wall ?? 100), [commits, kasRun]);
  return (
    <section id="y-tuong" className="scroll-mt-16 border-t border-line bg-surface2/50">
      <div className="mx-auto max-w-6xl px-4 py-20 md:px-6 md:py-28">
        <SectionHead eyebrow="2 · Ý tưởng" title="KAS: khối nhỏ lặp lại, ghép bằng quy hoạch động" lead="Thay vì xếp từng mảnh, KAS xếp từng khối vài kit rồi ghép các khối theo chiều dài vải." />
        <div className="mt-10 grid gap-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.5fr)]">
          <ol className="space-y-3 lg:space-y-0">
            {steps.map((x, i) => (
              <li key={i} ref={(el) => { refs.current[i] = el; }} data-i={i} className="lg:flex lg:min-h-[26vh] lg:items-center">
                <button type="button" onClick={() => setStep(i)} aria-current={cur === i ? "step" : undefined}
                  className={cn("w-full rounded-2xl border p-5 text-left transition-colors", cur === i ? "border-kas bg-surface" : "border-line bg-surface hover:border-muted")}>
                  <p className="label-xs mb-1.5 !text-kas">Bước {i + 1}</p><h3 className="text-lg font-semibold tracking-tight">{x.t}</h3>
                  <p className="mt-1.5 text-[14.5px] leading-relaxed text-muted">{x.d}</p>
                </button>
              </li>))}
          </ol>
          <div className="lg:sticky lg:top-20 lg:self-start">
            <div className="card overflow-hidden">
              {cur < 3 ? (
                <div className="grid-bg aspect-[3.4/1]"><LayoutCanvas drawable={dr} store={store} theme={theme} colorBy="kit" showBlocks={cur >= 1} kitAlpha={kitAlpha} interactive={false} ruler={false} reduceMotion={reduceMotion}
                  label={`Bố cục ${hero} chia thành khối`} /></div>
              ) : (
                <div className="p-5"><p className="label-xs mb-2">Số kit n theo thời gian · {hero}</p>
                  {commits.length ? <CommitCurve commits={commits as [number, number][]} axis={axis} ub={s.story.hero_ub ?? 0} label="Số kit theo thời gian" height={200} /> : <p className="text-sm text-muted">Chưa có log commit.</p>}</div>)}
              <p className="border-t border-line px-4 py-2.5 text-xs text-muted">
                {cur < 3 ? (acc ? <>Run ACC-2 của <span className="mono">{hero}</span> (có dữ liệu khối). Hình minh họa ý tưởng, bố cục thật của solver.</> : <>Bố cục KAS của <span className="mono">{hero}</span>.</>) : <>Đường bậc thang: mỗi điểm là một dòng <code className="mono">commit</code> trong log của kas.</>}
              </p>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------------ result section */
function ResultSection({ reveal }: { reveal: boolean }) {
  const { s } = useApp();
  const st = s.story, M = Object.fromEntries(s.methods.map((m) => [m.key, m]));
  const mini = s.datasets.find((d) => d.key === st.headline.set)!.instances;
  const rows: BarRow[] = ["kas_new_s0", "kas_new_s1", "kas_base_s0", "sparrow_a120", "base_B", "base_A", "base_C"].filter((k) => M[k]).map((k) => {
    const sts = stats(M[k], mini);
    return { key: k, label: M[k].short_label, value: sts.meanNUB, role: M[k].role, strong: M[k].emphasis === "primary", count: sts.count };
  }).sort((a, b) => b.value - a.value);
  const floor = M.shelf ? [{ key: "shelf", label: M.shelf.short_label, value: stats(M.shelf, mini).meanNUB, role: "base" }] : [];
  const A = M[st.headline.kas_key], B = M[st.headline.rival_key];
  const common = mini.filter((i) => A.results[i] && B.results[i]);
  const dumb = common.map((i) => ({ id: i, a: A.results[i].n / A.results[i].ub, b: B.results[i].n / B.results[i].ub, ub: A.results[i].ub, na: A.results[i].n, nb: B.results[i].n, label: i.replace("set_000", "#") + " · UB " + A.results[i].ub }))
    .sort((a, b) => b.a - b.b - (a.a - a.b));
  const hr = st.hero_runs;
  return (
    <section id="ket-qua" className="scroll-mt-16 border-t border-line">
      <div className="mx-auto max-w-6xl px-4 py-20 md:px-6 md:py-28">
        <SectionHead eyebrow="3 · Kết quả" title={<>KAS thắng sparrow ở <span className="tnum text-kas">{st.vs_rival.wins}</span> trên <span className="tnum">{st.vs_rival.n}</span> instance, thua <span className="tnum">{st.vs_rival.losses}</span></>}
          lead={<>n/UB trung bình trên {st.headline.n_instances} instance mini_30. Chênh lệch trung bình <b className="tnum text-fg">{(st.vs_rival.mean_dn ?? 0) >= 0 ? "+" : ""}{fmt(st.vs_rival.mean_dn, 2)}</b> kit mỗi instance. <FairChip className="ml-1 align-middle" /></>} />
        <div className="mt-10 grid gap-6 lg:grid-cols-2">
          <div className="card p-5 md:p-6"><p className="label-xs mb-4">n/UB trung bình · mini_30</p><BarList rows={rows} floorRows={floor} reveal={reveal} onPick={() => go("compare")} /></div>
          <div className="card p-5 md:p-6">
            <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2"><p className="label-xs">Từng instance: KAS so với sparrow</p>
              <Legend items={[{ color: "var(--kas)", label: A.short_label }, { color: "var(--rival-fill)", label: B.short_label }]} /></div>
            <div className="max-h-[420px] overflow-y-auto scroll-thin pr-1"><Dumbbell rows={dumb} A={A} B={B} s={s} height={20} onRow={(id) => go("viewer", { ds: "mini_30", set: id, a: A.key, b: B.key })} /></div>
            <p className="mt-2 text-xs text-muted">Bấm một hàng để mở bố cục A/B. Sắp xếp theo mức KAS hơn sparrow.</p>
          </div>
        </div>
        {st.hero_instance && hr.kas_new_s0 && (
          <div className="card mt-6 flex flex-col gap-4 p-5 md:flex-row md:items-center md:p-6">
            <div className="flex-1"><p className="label-xs mb-1">Ví dụ · <span className="mono normal-case">{st.hero_instance}</span> (UB = {st.hero_ub})</p>
              <p className="text-[15px] leading-relaxed">KAS xếp <b className="tnum text-kas">{hr.kas_new_s0.n}</b> kit, sparrow <b className="tnum" style={{ color: "var(--rival)" }}>{hr.sparrow_a120?.n}</b>, Module tiling <b className="tnum">{hr.base_B?.n}</b>.</p></div>
            <a className="btn btn-primary" href={href("viewer", { ds: "mini_30", set: st.hero_instance, a: "kas_new_s0", b: "sparrow_a120", mode: "ab" })}>Xem cạnh nhau <ArrowRight className="h-4 w-4" /></a>
          </div>)}
      </div>
    </section>
  );
}

/* ------------------------------------------------------------------ proof section */
function ProofSection({ reveal }: { reveal: boolean }) {
  const { s, openEvidence } = useApp();
  const st = s.story, c = s.analysis.composition, A = s.analysis.loss.anatomy_pts ?? {};
  const rows = s.analysis.circles;
  const circ = { kas: mean(rows.map((r) => r.n / r.ub_area)), shelf: mean(rows.filter((r) => r.shelf_n != null).map((r) => r.shelf_n! / r.ub_area)), hex: mean(rows.filter((r) => r.hex_n != null).map((r) => r.hex_n! / r.ub_area)) };
  const seg = c ? [
    { k: "P", v: c.P, c: "var(--kas)", l: "mảnh rập" }, { k: "c", v: c.clear, c: "var(--rival-fill)", l: "khe" }, { k: "f", v: c.free, c: "var(--base-fill)", l: "trống" }] : [];
  return (
    <section id="bang-chung" className="scroll-mt-16 border-t border-line bg-surface2/50">
      <div className="mx-auto max-w-6xl px-4 py-20 md:px-6 md:py-28">
        <SectionHead eyebrow="4 · Bằng chứng" title="Nghiệm hợp lệ, và biết rõ phần còn lại bị mất ở đâu"
          lead={<>Validator của solver kiểm tra mọi lần chạy; phân rã tổn thất chỉ ra n/UB còn thiếu nằm ở khoảng trống giữa các hull, không phải ở khe cắt.</>} />
        <div className="mt-10 grid gap-6 lg:grid-cols-3">
          <div className="card flex flex-col justify-between p-6">
            <div><ShieldCheck className="mb-3 h-6 w-6 text-good" aria-hidden /><p className="tnum text-5xl font-semibold tracking-tight" data-testid="invalid"><CountUp value={st.invalid_total} digits={0} /> <span className="text-2xl font-normal text-muted">/ {st.runs_total}</span></p>
              <p className="mt-2 text-sm text-muted">nghiệm KAS không hợp lệ theo validator của solver (số lượt chạy · instance). Kiểm tra chính thức thuộc checker của ban tổ chức.</p></div>
            <button className="btn mt-4 self-start" onClick={() => openEvidence("validity")}><FileSearch className="h-4 w-4" />Xem nguồn</button>
          </div>
          <div className="card p-6 lg:col-span-2">
            <p className="label-xs mb-3">Diện tích dải · ACC-2 trên mini_30</p>
            {c && (<>
              <div className="flex h-9 w-full overflow-hidden rounded-lg" role="img" aria-label={`Mảnh ${(c.P * 100).toFixed(1)} phần trăm, khe ${(c.clear * 100).toFixed(2)}, trống ${(c.free * 100).toFixed(1)}`}>
                {seg.map((x, i) => <div key={x.k} style={{ width: reveal ? `${x.v * 100}%` : "0%", background: x.c, transition: `width .9s cubic-bezier(.16,1,.3,1) ${i * 120}ms`, minWidth: reveal ? 2 : 0 }} />)}
              </div>
              <div className="mt-3 grid grid-cols-3 gap-3 text-sm">
                {seg.map((x) => <div key={x.k}><p className="flex items-center gap-1.5 text-xs text-muted"><i className="h-2.5 w-2.5 rounded-sm" style={{ background: x.c }} />{x.l}</p><p className="tnum text-xl font-semibold">{(x.v * 100).toFixed(x.k === "c" ? 2 : 1)}%</p></div>)}
              </div>
              {A["hull:between_hulls"] != null && <p className="mt-4 text-sm leading-relaxed text-muted">Phần trống tương ứng <b className="tnum text-fg">{A["free total"]?.toFixed(2)}</b> điểm n/UB: <b className="tnum text-fg">{A["hull:between_hulls"].toFixed(2)}</b> nằm giữa các hull, <b className="tnum text-fg">{A["hull:in_hull"].toFixed(2)}</b> nằm trong hull.</p>}
            </>)}
          </div>
          <div className="card p-6 lg:col-span-3">
            <p className="label-xs mb-3">Hình tròn tổng hợp · n/UB trung bình ({rows.length} instance)</p>
            <div className="grid gap-4 sm:grid-cols-3">
              {[{ l: "KAS", v: circ.kas, c: "var(--kas)" }, { l: "Hex packing (cận)", v: circ.hex, c: "var(--base-fill)" }, { l: "Shelf (mốc sàn)", v: circ.shelf, c: "var(--base-fill)" }].map((x) => (
                <div key={x.l}><p className="flex items-center gap-1.5 text-xs text-muted"><i className="h-2.5 w-2.5 rounded-full" style={{ background: x.c }} />{x.l}</p><p className="tnum text-3xl font-semibold tracking-tight">{fmt(x.v)}</p></div>))}
            </div>
          </div>
        </div>
        <div className="mt-8 flex flex-wrap gap-3">
          <a className="btn btn-primary h-11" href={href("viewer", { ds: "mini_30", set: st.hero_instance ?? "", a: st.headline.kas_key, b: st.headline.rival_key, mode: "ab" })}>Mở bố cục tốt nhất <ArrowRight className="h-4 w-4" /></a>
          <a className="btn h-11" href={href("try", { sample: "1" })}>Tự kiểm tra bằng upload</a>
          <a className="btn h-11" href={href("insights")}>Phân tích chi tiết</a>
        </div>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------------ page */
export default function Story({ q }: { q: URLSearchParams }) {
  const { s, reduceMotion, openEvidence } = useApp();
  const st = s.story;
  const ctl = useDemoController(reduceMotion);
  const demo = ctl.st;
  const resultRef = useRef<HTMLDivElement>(null), proofRef = useRef<HTMLDivElement>(null);
  const rIn = useInView(resultRef, { once: true, margin: "-20% 0px" }), pIn = useInView(proofRef, { once: true, margin: "-20% 0px" });

  useEffect(() => { if (q.get("demo") === "1") { history.replaceState(null, "", "#/"); setTimeout(ctl.start, 400); } }, [q]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement;
      if (/^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName) || e.metaKey || e.ctrlKey || e.altKey) return;
      if (!demo.active) { if (e.key.toLowerCase() === "d") { e.preventDefault(); ctl.start(); } return; }
      if (e.key === " ") { e.preventDefault(); if (e.type === "keydown") ctl.toggle(); }
      else if (e.key === "ArrowRight") { e.preventDefault(); ctl.go(1); }
      else if (e.key === "ArrowLeft") { e.preventDefault(); ctl.go(-1); }
      else if (e.key === "Escape") ctl.stop();
      else if (e.key.toLowerCase() === "d") ctl.stop();
      else if (["ArrowDown", "ArrowUp", "PageDown", "PageUp", "Home", "End"].includes(e.key)) ctl.pause();
    };
    const onKeyUp = (e: KeyboardEvent) => { if (demo.active && e.key === " " && !/^(INPUT|TEXTAREA|SELECT)$/.test((e.target as HTMLElement).tagName)) e.preventDefault(); };
    const onUser = (e: Event) => { if (demo.active && !(e.target as HTMLElement).closest?.('[aria-label="Điều khiển demo"]')) ctl.pause(); };
    window.addEventListener("keydown", onKey); window.addEventListener("keyup", onKeyUp);
    window.addEventListener("wheel", onUser, { passive: true }); window.addEventListener("touchstart", onUser, { passive: true }); window.addEventListener("pointerdown", onUser, { passive: true });
    return () => { window.removeEventListener("keydown", onKey); window.removeEventListener("keyup", onKeyUp); window.removeEventListener("wheel", onUser); window.removeEventListener("touchstart", onUser); window.removeEventListener("pointerdown", onUser); };
  }, [demo.active, ctl]);

  const caption = useMemo(() => {
    const { scene, t } = demo; const h = st.headline, v = st.vs_rival;
    if (scene === 0) return t < 5.5 ? "Cho một bộ mảnh rập (kit), xếp càng nhiều kit càng tốt lên tấm vải 6000 × 1500 mm, các mảnh cách nhau ít nhất 1 mm." : `Với bộ này vải chỉ đủ cho tối đa UB = ${st.hero_ub} kit theo diện tích; KAS xếp được ${st.hero_runs[h.kas_key]?.n}.`;
    if (scene === 1) return ["Một bố cục tốt gần như là chuỗi các khối nhỏ gồm vài kit giống nhau.", "Mỗi khối được nén riêng bằng sparrow.", "Quy hoạch động theo chiều dài vải chọn dãy khối cho nhiều kit nhất.", "Anytime: có nghiệm hợp lệ ngay, rồi tốt dần theo thời gian."][Math.min(3, Math.floor(t / 4.5))];
    if (scene === 2) return t < 8 ? `Trên ${h.n_instances} instance: KAS n/UB = ${fmt(h.kas_nub)}, sparrow ${fmt(h.rival_nub)}, baseline tốt nhất ${fmt(h.base_nub)}.` : `KAS thắng ${v.wins}, hòa ${v.ties}, thua ${v.losses}. Lưu ý: sparrow chạy 2 luồng/120 s, KAS 8 luồng/100 s, chưa cùng ngân sách.`;
    const c = s.analysis.composition;
    return `${st.invalid_total}/${st.runs_total} nghiệm không hợp lệ theo validator.${c ? ` Mảnh chiếm ${(c.P * 100).toFixed(1)}% diện tích, trống ${(c.free * 100).toFixed(1)}%.` : ""} Mọi số mở được nguồn ở "Bằng chứng".`;
  }, [demo, st, s]);

  const h = st.headline, delta = h.kas_nub - h.rival_nub;
  const dev = useMemo(() => {
    const insts = s.datasets.find((d) => d.key === "dev_200")?.instances ?? [];
    const a = s.methods.find((m) => m.key === "kas_dev200_new"), b = s.methods.find((m) => m.key === "kas_dev200_base");
    if (!a || !insts.length) return null;
    const sa = stats(a, insts), sb = b ? stats(b, insts) : null;
    return { nub: sa.meanNUB, inst: sa.count, invalid: sa.invalid + (sb?.invalid ?? 0), runs: sa.count + (sb?.count ?? 0) };
  }, [s]);
  return (
    <DemoCtx.Provider value={demo}>
      <div id="top">
        <section className="mx-auto grid max-w-6xl gap-10 px-4 pb-16 pt-10 md:px-6 md:pb-24 md:pt-16 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.25fr)] lg:items-center lg:gap-14">
          <div>
            <p className="label-xs mb-4">KAS · Kit-Aware Sparrow</p>
            <h1 className="text-hero font-semibold">Xếp nhiều bộ rập hơn trên mỗi tấm vải</h1>
            <div className="mt-8 flex flex-wrap items-end gap-x-8 gap-y-4">
              <div>
                <p className="tnum text-[56px] font-semibold leading-none tracking-tight text-kas sm:text-[72px]" data-testid="hero-kas"><CountUp value={h.kas_nub} /></p>
                <p className="mt-2 text-sm text-muted">n/UB của KAS, trung bình {h.n_instances} instance</p>
              </div>
              <div>
                <p className="tnum text-3xl font-semibold leading-none tracking-tight sm:text-4xl" style={{ color: "var(--rival)" }} data-testid="hero-rival"><CountUp value={h.rival_nub} /></p>
                <p className="mt-2 text-sm text-muted">sparrow 120 s · KAS hơn <b className="tnum text-fg">+{delta.toFixed(3)}</b></p>
              </div>
            </div>
            <p className="mt-6 flex items-center gap-2 text-[15px]"><ShieldCheck className="h-5 w-5 shrink-0 text-good" aria-hidden /><span><b className="tnum" data-testid="hero-invalid">{st.invalid_total} / {st.runs_total}</b> nghiệm không hợp lệ theo validator của solver</span></p>
            <div className="mt-6 flex flex-wrap gap-3">
              <button className="btn btn-primary h-11 px-5" onClick={ctl.start}><PlayCircle className="h-[18px] w-[18px]" />Demo 60 s <span className="kbd ml-1 !border-white/30 !bg-white/15 !text-inherit">D</span></button>
              <a className="btn h-11 px-5" href={href("viewer", { ds: "mini_30", set: st.hero_instance ?? "", a: h.kas_key, b: h.rival_key })}>Mở bố cục</a>
            </div>
            {dev && <p className="mt-3 flex items-center gap-2 text-[15px]" data-testid="hero-dev200"><ShieldCheck className="h-5 w-5 shrink-0 text-good" aria-hidden /><span><b className="tnum">{fmt(dev.nub)}</b> n/UB trên <b className="tnum">{dev.inst}</b> instance (dev-200), <b className="tnum">{dev.invalid}</b> nghiệm lỗi / <b className="tnum">{dev.runs}</b> lượt</span></p>}
            <FairChip className="mt-5" />
          </div>
          <HeroFigure restart={demo.runId} />
        </section>
        <ProblemSection />
        <IdeaSection />
        <div ref={resultRef}><ResultSection reveal={rIn || (demo.active && demo.scene >= 2)} /></div>
        <div ref={proofRef}><ProofSection reveal={pIn || (demo.active && demo.scene >= 3)} /></div>
        <footer className="border-t border-line px-4 py-8 text-center text-xs text-muted md:px-6">
          Số liệu sinh lúc <span className="tnum">{s.generated}</span> từ <code className="mono">results/bench</code>. <button className="underline underline-offset-2" onClick={() => openEvidence()}>Nguồn và cách đọc</button>
        </footer>
      </div>
      {demo.active && <DemoBar ctl={ctl} caption={caption} />}
      {demo.active && <span className="sr-only">Chế độ demo, {SCENES[demo.scene].title}</span>}
    </DemoCtx.Provider>
  );
}
