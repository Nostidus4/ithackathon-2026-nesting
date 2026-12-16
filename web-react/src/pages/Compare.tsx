import { lazy, Suspense, useEffect, useMemo, useState } from "react";
import { CartesianGrid, ReferenceLine, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis } from "recharts";
import { Columns2, ExternalLink, Rows2, Scale } from "lucide-react";
import { useApp } from "../lib/app";
import { dataUrl, defsFromPieces, drawableFromDoc, loadLayout } from "../lib/data";
import { loadFairLayout, tailMM, useProduct, vd, type FairInst, type FairLayoutDoc } from "../lib/product";
import type { LayoutDoc } from "../types";
import { href, setQuery } from "../route";
import { useViewStore } from "../viewer/viewStore";
import { BigNum, Delta, Expander, Fig, Lede, NumRow, Page, PageError, PageLoading, Section, onArrowNav } from "../components/ds";
import { FairLine } from "../components/edcharts";
import { AX, GRID } from "../components/chart";
import { SplitCompare } from "../components/SplitCompare";
import { Seg, Skeleton } from "../components/ui/misc";
import { cn } from "../lib/utils";

const CompareMethods = lazy(() => import("./CompareMethods"));
const LAYOUT_T = [10, 100];

export default function Compare({ q }: { q: URLSearchParams }) {
  const { s, reduceMotion } = useApp();
  const { p, err } = useProduct();
  const [T, setT] = useState(() => (q.get("T") === "10" ? 10 : 100));
  const [sel, setSel] = useState<string | null>(q.get("set"));
  const [mode, setMode] = useState<"split" | "stack">("split");
  const rows = useMemo(() => (p?.fair_rows?.rows ?? []).filter((r) => r.mini && r.T === T), [p, T]);
  const ranked = useMemo(() => [...rows].sort((x, y) => (y.k - y.s) / y.ub - (x.k - x.s) / x.ub || x.set.localeCompare(y.set)), [rows]);
  const cur = sel && rows.some((r) => r.set === sel) ? sel : (rows.find((r) => r.set === s.story.hero_instance)?.set ?? ranked[0]?.set);
  useEffect(() => { if (cur) setQuery("compare", { set: cur, T: String(T) }); }, [cur, T]);
  if (err) return <PageError msg={err} />;
  if (!p) return <PageLoading />;
  const byT = s.fair_compare?.by_T ?? [];
  const fT = byT.find((r) => r.T === T);
  const row = rows.find((r) => r.set === cur);
  const openAll = () => { const el = document.getElementById("cmp-methods") as HTMLDetailsElement | null; if (el) { el.open = true; el.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth" }); } };

  return (
    <Page wide topic="opt">
      <Lede kicker="Tối ưu sơ đồ · KAS và sparrow, cùng ngân sách"
        title={fT ? <>Cùng {T} giây, KAS thắng <em>{fT.wins} trên {fT.paired}</em> bộ rập{fT.losses ? `, thua ${fT.losses}` : ", không thua bộ nào"}.</> : <>KAS so với sparrow</>}
        dek={fT ? <>n/UB trung bình {vd(fT.kas_nub, 3)} so với {vd(fT.sparrow_nub, 3)}. Mỗi bên 8 luồng, chạy lần lượt trên cùng một máy; {fT.ties} bộ rập hoà.</> : undefined}
        actions={<><Seg label="Ngân sách thời gian" value={String(T)} onChange={(v) => setT(+v)} options={LAYOUT_T.map((t) => ({ v: String(t), l: `${t} giây` }))} />
          <button className="btn btn-sm" onClick={openAll}><Scale className="h-4 w-4" />Mọi phương pháp</button></>}
        aside={fT && <BigNum value={`+${vd(fT.mean_dn, 1)}`} unit="bộ" tone="kas" size={104}>quần mỗi tấm vải, trung bình trên {fT.paired} bộ rập, ở ngân sách {T} giây.</BigNum>} />

      <section className="mt-10 grid gap-x-8 gap-y-6 lg:grid-cols-[minmax(0,1fr)_260px]" aria-label="Hai sơ đồ của cùng một bộ rập">
        <div className="min-w-0 border-t-2 border-[var(--ink)] pt-3">
          <div className="mb-3 flex flex-wrap items-end justify-between gap-x-6 gap-y-3">
            <div>
              <p className="mono text-[13px] text-muted">{cur} · trần {row?.ub} bộ · {T} giây</p>
              {row && <p className="mt-1 flex flex-wrap items-baseline gap-x-5 gap-y-1">
                <span className="flex items-baseline gap-2"><span className="numeral text-[52px] text-[var(--kas)]">{row.k}</span><span className="text-[14px] font-semibold text-kas">KAS</span></span>
                <span className="flex items-baseline gap-2"><span className="numeral text-[52px]" style={{ color: "var(--rival-fill)" }}>{row.s}</span><span className="text-[14px] font-semibold" style={{ color: "var(--rival)" }}>sparrow</span></span>
                <Delta v={row.k - row.s} digits={0} suffix=" bộ" /></p>}
            </div>
            <div className="seg" role="group" aria-label="Kiểu so sánh" onKeyDown={onArrowNav}>
              <button type="button" aria-pressed={mode === "split"} onClick={() => setMode("split")} aria-label="Kéo thanh chia"><Columns2 className="h-3.5 w-3.5" /></button>
              <button type="button" aria-pressed={mode === "stack"} onClick={() => setMode("stack")} aria-label="Xếp chồng"><Rows2 className="h-3.5 w-3.5" /></button>
            </div>
          </div>
          {cur && <FairView set={cur} T={T} mode={mode} kasN={row?.k} spN={row?.s} />}
        </div>

        <div className="flex min-w-0 flex-col border-t-2 border-[var(--ink)] pt-3">
          <p className="text-[15px] font-bold">Chọn bộ rập</p>
          <p className="ann text-[15px] text-muted">sắp theo lợi thế của KAS</p>
          <ul className="scroll-thin mt-3 max-h-[300px] flex-1 overflow-y-auto border-t border-line lg:max-h-[430px]" role="listbox" aria-label="Bộ rập mini-30"
            onKeyDown={(e) => { if (e.key !== "ArrowDown" && e.key !== "ArrowUp") return; e.preventDefault(); const i = ranked.findIndex((r) => r.set === cur); const j = Math.min(ranked.length - 1, Math.max(0, i + (e.key === "ArrowDown" ? 1 : -1))); setSel(ranked[j].set); (e.currentTarget.children[j] as HTMLElement)?.scrollIntoView({ block: "nearest" }); }} tabIndex={0}>
            {ranked.map((r) => {
              const on = r.set === cur, d = r.k - r.s;
              return (
                <li key={r.set} role="option" aria-selected={on} onClick={() => setSel(r.set)}
                  className={cn("flex cursor-pointer items-center gap-2.5 border-b border-line py-1.5 pl-2 pr-1 transition-colors hover:bg-surface2", on && "bg-surface2 shadow-[inset_3px_0_0_var(--kas)]")}>
                  <span className="w-[56px] shrink-0 space-y-[3px]" aria-hidden>
                    <span className="block h-[4px] bg-surface3"><span className="block h-full bg-[var(--kas)]" style={{ width: `${(r.k / r.ub) * 100}%` }} /></span>
                    <span className="block h-[4px] bg-surface3"><span className="block h-full bg-[var(--rival-fill)]" style={{ width: `${(r.s / r.ub) * 100}%` }} /></span>
                  </span>
                  <span className="min-w-0 flex-1"><span className="mono block truncate text-[12px] font-medium">{r.set.replace("set_", "")}</span><span className="num block whitespace-nowrap text-[10.5px] text-muted">trần {r.ub} · {r.k}/{r.s}</span></span>
                  <span className={cn("num w-8 text-right text-[12.5px] font-semibold", d > 0 ? "text-kas" : d < 0 ? "text-bad" : "text-muted")}>{d > 0 ? `+${d}` : d}</span>
                </li>);
            })}
          </ul>
        </div>
      </section>

      <Section title="KAS dẫn ở mọi mức thời gian" lead="Trung bình 30 bộ rập ở mỗi ngân sách; bên phải là từng bộ rập một.">
        <div className="grid gap-x-14 gap-y-12 lg:grid-cols-2">
          <Fig title="n/UB theo ngân sách thời gian" note="Khoảng cam là phần KAS hơn sparrow." source={s.fair_compare?.source}><FairLine rows={byT} compact /></Fig>
          <Fig title={`Lợi thế theo từng bộ rập · ${T} giây`} note="Trục dọc: KAS hơn sparrow bao nhiêu điểm % n/UB. Chấm cam là KAS thắng; bấm để xem sơ đồ." source={p.fair_rows?.source}>
            <GainScatter rows={rows} cur={cur} onPick={setSel} reduceMotion={reduceMotion} />
          </Fig>
        </div>
        {fT && <NumRow className="mt-12" items={[
          { v: vd(fT.kas_nub, 3), sig: true, label: "n/UB của KAS", text: `ở ${T} giây, ${fT.paired} bộ rập.` },
          { v: vd(fT.sparrow_nub, 3), c: "var(--rival-fill)", label: "n/UB của sparrow", text: "cùng máy, cùng thời gian, 8 luồng." },
          { v: <>{fT.wins}<span className="text-muted">/{fT.ties}/{fT.losses}</span></>, acc: true, label: "Thắng / hoà / thua", text: "tính theo số bộ xếp được trên mỗi bộ rập." },
          { v: `+${vd(fT.mean_dn, 2)}`, unit: "bộ", sig: true, label: "Chênh trung bình", text: "số bộ quần thêm được trên mỗi tấm vải." },
        ]} />}
      </Section>

      <div className="pt-16">
        <Expander id="cmp-methods" title="Mọi phương pháp và bộ dữ liệu: xếp hạng, so sánh cặp, bảng từng bộ rập">
          <Suspense fallback={<Skeleton className="h-64" />}><CompareMethods q={q} /></Suspense>
        </Expander>
      </div>
    </Page>
  );
}

function GainScatter({ rows, cur, onPick, reduceMotion }: { rows: FairInst[]; cur?: string; onPick: (s: string) => void; reduceMotion: boolean }) {
  const { s } = useApp();
  const data = rows.map((r) => ({ set: r.set, ub: r.ub, g: ((r.k - r.s) / r.ub) * 100, k: r.k, s: r.s, d: r.k - r.s }));
  const col = (d: number) => (d > 0 ? "var(--kas)" : d < 0 ? "var(--bad)" : "var(--rival-fill)");
  const ymax = Math.max(10, Math.ceil(Math.max(...data.map((x) => x.g)) / 10) * 10);
  return (
    <div className="h-[300px]">
      <ResponsiveContainer>
        <ScatterChart margin={{ top: 8, right: 20, bottom: 18, left: 0 }}>
          <CartesianGrid {...GRID} />
          <XAxis type="number" dataKey="ub" {...AX} domain={[0, "dataMax + 4"]} label={{ value: "trần lý thuyết UB (bộ)", position: "insideBottom", offset: -12, fill: "var(--muted)", fontSize: 11 }} />
          <YAxis type="number" dataKey="g" {...AX} domain={[-3, ymax]} ticks={Array.from({ length: ymax / 10 + 1 }, (_, i) => i * 10)} tickFormatter={(v) => (v > 0 ? `+${v}` : `${v}`)} width={36} />
          <ZAxis range={[70, 70]} />
          <ReferenceLine y={0} stroke="var(--line-strong)" />
          <Tooltip cursor={false} content={({ active, payload }) => {
            if (!active || !payload?.length) return null; const x = payload[0].payload; const th = s.instances[x.set]?.thumb;
            return <div className="w-[220px] border border-[var(--ink)] bg-[var(--bg)] p-2 text-[12px]" style={{ boxShadow: "var(--shadow-md)" }}>
              {th && <img src={dataUrl(th)} alt="" className="mb-1.5 w-full border border-line bg-[var(--sheet)]" />}
              <p className="mono font-medium">{x.set}</p>
              <p className="num text-muted">trần {x.ub} · KAS <b className="text-kas">{x.k}</b> · sparrow <b style={{ color: "var(--rival)" }}>{x.s}</b></p></div>;
          }} />
          <Scatter data={data} isAnimationActive={!reduceMotion} onClick={(d: any) => onPick(d.set ?? d.payload?.set)} style={{ cursor: "pointer" }}
            shape={(props: any) => { const on = props.payload.set === cur; return <circle cx={props.cx} cy={props.cy} r={on ? 7 : 5} fill={col(props.payload.d)} fillOpacity={on ? 1 : 0.75} stroke={on ? "var(--text)" : "var(--bg)"} strokeWidth={on ? 2 : 1.5} />; }} />
        </ScatterChart>
      </ResponsiveContainer>
    </div>
  );
}

function FairView({ set, T, mode, kasN, spN }: { set: string; T: number; mode: "split" | "stack"; kasN?: number; spN?: number }) {
  const { s } = useApp();
  const [doc, setDoc] = useState<LayoutDoc | null>(null), [fair, setFair] = useState<FairLayoutDoc | null>(null), [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    let ok = true; setErr(null);
    Promise.all([loadLayout(set), loadFairLayout(set)]).then(([d, f]) => { if (ok) { setDoc(d); setFair(f); } }).catch((e) => ok && setErr(String(e)));
    return () => { ok = false; };
  }, [set]);
  const store = useViewStore(s.fabric.L, s.fabric.W);
  useEffect(() => { store.home(); }, [set, store]);
  const defs = useMemo(() => (doc ? defsFromPieces(doc.pieces) : null), [doc]);
  const ka = fair?.runs[`kas_T${T}`], sp = fair?.runs[`sparrow_T${T}`];
  const da = useMemo(() => (doc && defs && ka && fair?.set === set ? drawableFromDoc(doc, ka.pl, undefined, defs) : null), [doc, defs, ka, fair, set]);
  const db = useMemo(() => (doc && defs && sp && fair?.set === set ? drawableFromDoc(doc, sp.pl, undefined, defs) : null), [doc, defs, sp, fair, set]);
  if (err) return <p className="py-5 text-[13px] text-muted">Không có sơ đồ cùng ngân sách cho {set} ({err}).</p>;
  if (!da || !db || doc?.set !== set) return <Skeleton className="h-[300px]" />;
  return (
    <>
      <SplitCompare a={da} b={db} store={store} la={`KAS · ${ka!.n ?? kasN} bộ`} lb={`sparrow · ${sp!.n ?? spN} bộ`} mode={mode} height={318} />
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line pt-2.5 text-[12.5px] text-muted">
        <span className="num">đuôi vải thừa: KAS {tailMM(doc.L, da.xmax)} mm · sparrow {tailMM(doc.L, db.xmax)} mm · kéo thanh giữa để so sánh</span>
        <a className="link inline-flex items-center gap-1" href={href("viewer", { ds: "mini_30", set })}>Mở trong trình xem bố cục <ExternalLink className="h-3 w-3" /></a>
      </div>
    </>
  );
}
