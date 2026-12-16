import { lazy, Suspense, useEffect, useMemo, useState } from "react";
import { CartesianGrid, LabelList, Line, LineChart, ReferenceLine, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis } from "recharts";
import { Columns2, ExternalLink, Rows2, Scale } from "lucide-react";
import { useApp } from "../lib/app";
import { dataUrl, defsFromPieces, drawableFromDoc, loadLayout } from "../lib/data";
import { loadFairLayout, useProduct, vd, type FairInst, type FairLayoutDoc } from "../lib/product";
import type { LayoutDoc } from "../types";
import { href, setQuery } from "../route";
import { useViewStore } from "../viewer/viewStore";
import { Card, CardHead, Delta, Expander, Legend, Metric, Page, PageError, PageHeader, PageLoading, Pill, onArrowNav } from "../components/ds";
import { AX, GRID, TipBox } from "../components/chart";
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

  return (
    <Page>
      <PageHeader title="KAS so với sparrow" sub="Cùng máy, cùng ngân sách thời gian, 8 luồng mỗi bên · 30 instance mini-30."
        actions={<><Seg label="Ngân sách thời gian" value={String(T)} onChange={(v) => setT(+v)} options={LAYOUT_T.map((t) => ({ v: String(t), l: `${t} s` }))} />
          <button className="btn btn-sm" onClick={() => { const el = document.getElementById("cmp-methods") as HTMLDetailsElement | null; if (el) { el.open = true; el.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth" }); } }}><Scale className="h-4 w-4" />Mọi phương pháp</button></>} />

      <div className="grid grid-cols-12 gap-4">
        <Card className="col-span-12 overflow-hidden lg:col-span-9">
          <CardHead title={<span className="mono">{cur}</span>} hint={row ? <>UB {row.ub} kit · ngân sách {T} s</> : undefined}
            action={<>
              {row && <div className="mr-2 hidden items-center gap-5 sm:flex"><Metric label="KAS" value={`${row.k} kit`} tone="kas" /><Metric label="sparrow" value={`${row.s} kit`} tone="rival" /><Delta v={row.k - row.s} digits={0} suffix=" kit" /></div>}
              <div className="seg" role="group" aria-label="Kiểu so sánh" onKeyDown={onArrowNav}>
                <button type="button" aria-pressed={mode === "split"} onClick={() => setMode("split")} aria-label="Kéo thanh chia"><Columns2 className="h-3.5 w-3.5" /></button>
                <button type="button" aria-pressed={mode === "stack"} onClick={() => setMode("stack")} aria-label="Xếp chồng"><Rows2 className="h-3.5 w-3.5" /></button>
              </div></>} />
          <div className="mt-3">{cur && <FairView set={cur} T={T} mode={mode} kasN={row?.k} spN={row?.s} />}</div>
        </Card>

        <Card className="col-span-12 flex flex-col overflow-hidden lg:col-span-3">
          <CardHead title="Chọn instance" hint={<span className="inline-flex items-center gap-2">Sắp theo lợi thế · <i className="h-1.5 w-3 rounded-full bg-kas" />KAS <i className="h-1.5 w-3 rounded-full" style={{ background: "var(--rival-fill)" }} />sparrow</span>} />
          <ul className="scroll-thin mt-3 max-h-[300px] flex-1 overflow-y-auto border-t border-line lg:max-h-[372px]" role="listbox" aria-label="Instance mini-30"
            onKeyDown={(e) => { if (e.key !== "ArrowDown" && e.key !== "ArrowUp") return; e.preventDefault(); const i = ranked.findIndex((r) => r.set === cur); const j = Math.min(ranked.length - 1, Math.max(0, i + (e.key === "ArrowDown" ? 1 : -1))); setSel(ranked[j].set); (e.currentTarget.children[j] as HTMLElement)?.scrollIntoView({ block: "nearest" }); }} tabIndex={0}>
            {ranked.map((r) => {
              const on = r.set === cur, d = r.k - r.s;
              return (
                <li key={r.set} role="option" aria-selected={on} onClick={() => setSel(r.set)}
                  className={cn("flex cursor-pointer items-center gap-2.5 border-b border-line px-4 py-2 transition-colors hover:bg-surface2", on && "bg-kas-soft hover:bg-kas-soft")}>
                  <span className="w-[64px] shrink-0 space-y-[3px]" aria-hidden>
                    <span className="block h-[5px] rounded-full bg-surface3"><span className="block h-full rounded-full bg-kas" style={{ width: `${(r.k / r.ub) * 100}%` }} /></span>
                    <span className="block h-[5px] rounded-full bg-surface3"><span className="block h-full rounded-full" style={{ width: `${(r.s / r.ub) * 100}%`, background: "var(--rival-fill)" }} /></span>
                  </span>
                  <span className="min-w-0 flex-1"><span className="mono block truncate text-[12px] font-medium">{r.set.replace("set_", "")}</span><span className="num block whitespace-nowrap text-[10.5px] text-muted">UB {r.ub} · {r.k}/{r.s}</span></span>
                  <span className="num w-9 text-right text-[12px] font-semibold" style={{ color: d > 0 ? "var(--good)" : d < 0 ? "var(--bad)" : "var(--muted)" }}>{d > 0 ? `+${d}` : d}</span>
                </li>);
            })}
          </ul>
        </Card>

        <Card className="col-span-12 lg:col-span-7">
          <CardHead title="n/UB theo ngân sách thời gian" hint="Trung bình 30 instance; KAS dẫn ở mọi mức ngân sách." source={s.fair_compare?.source}
            action={<Legend items={[{ color: "var(--kas)", label: "KAS" }, { color: "var(--rival-fill)", label: "sparrow" }]} />} />
          <div className="h-[260px] px-2 pb-2 pt-4">
            <ResponsiveContainer>
              <LineChart data={byT.map((r) => ({ T: `${r.T} s`, kas: r.kas_nub, sp: r.sparrow_nub, w: r.wins, t: r.ties, l: r.losses }))} margin={{ top: 18, right: 28, bottom: 0, left: 0 }}>
                <CartesianGrid {...GRID} />
                <XAxis dataKey="T" {...AX} padding={{ left: 24, right: 24 }} />
                <YAxis {...AX} domain={[0.7, 0.88]} ticks={[0.7, 0.75, 0.8, 0.85]} tickFormatter={(v) => v.toFixed(2).replace(".", ",")} width={44} />
                <Tooltip cursor={{ stroke: "var(--line-strong)" }} content={({ active, payload, label }) => active && payload?.length ? <TipBox title={`Ngân sách ${label}`} rows={[{ color: "var(--kas)", label: "KAS", value: vd(payload[0].payload.kas, 4) }, { color: "var(--rival-fill)", label: "sparrow", value: vd(payload[0].payload.sp, 4) }]} foot={`KAS thắng ${payload[0].payload.w} · hoà ${payload[0].payload.t} · thua ${payload[0].payload.l}`} /> : null} />
                <Line dataKey="sp" stroke="var(--rival-fill)" strokeWidth={2.5} dot={{ r: 4, fill: "var(--surface)", strokeWidth: 2 }} isAnimationActive={!reduceMotion}>
                  <LabelList dataKey="sp" position="bottom" offset={10} formatter={(v: number) => vd(v, 3)} style={{ fill: "var(--rival)", fontSize: 11, fontFamily: "JetBrains Mono Variable" }} />
                </Line>
                <Line dataKey="kas" stroke="var(--kas)" strokeWidth={2.5} dot={{ r: 4, fill: "var(--kas)", strokeWidth: 0 }} isAnimationActive={!reduceMotion}>
                  <LabelList dataKey="kas" position="top" offset={10} formatter={(v: number) => vd(v, 3)} style={{ fill: "var(--kas)", fontSize: 11, fontWeight: 600, fontFamily: "JetBrains Mono Variable" }} />
                </Line>
              </LineChart>
            </ResponsiveContainer>
          </div>
          <div className="grid grid-cols-4 gap-2 border-t border-line px-5 py-3">
            {byT.map((r) => (
              <div key={r.T} className="text-center"><p className="num text-[11px] text-muted">{r.T} s</p>
                <p className="mt-1 flex h-1.5 overflow-hidden rounded-full" aria-label={`${r.wins} thắng, ${r.ties} hoà, ${r.losses} thua`}>
                  <span style={{ width: `${(r.wins / r.paired) * 100}%`, background: "var(--good)" }} /><span style={{ width: `${(r.ties / r.paired) * 100}%`, background: "var(--base-fill)" }} /><span style={{ width: `${(r.losses / r.paired) * 100}%`, background: "var(--bad)" }} /></p>
                <p className="num mt-1 text-[11px]"><b className="text-good">{r.wins}</b><span className="text-subtle"> / {r.ties} / {r.losses}</span></p></div>))}
          </div>
        </Card>

        <Card className="col-span-12 lg:col-span-5">
          <CardHead title={`Lợi thế theo từng instance · ${T} s`} hint="Δ n/UB (điểm %) theo UB · bấm một điểm để xem sơ đồ." source={p.fair_rows?.source}
            action={fT && <Pill tone="good">{fT.wins} thắng · {fT.losses} thua</Pill>} />
          <GainScatter rows={rows} cur={cur} onPick={setSel} reduceMotion={reduceMotion} />
        </Card>
      </div>

      <Expander id="cmp-methods" className="mt-4" title="Mọi phương pháp và bộ dữ liệu: xếp hạng, so sánh cặp, bảng từng instance">
        <Suspense fallback={<Skeleton className="h-64" />}><CompareMethods q={q} /></Suspense>
      </Expander>
    </Page>
  );
}

function GainScatter({ rows, cur, onPick, reduceMotion }: { rows: FairInst[]; cur?: string; onPick: (s: string) => void; reduceMotion: boolean }) {
  const { s } = useApp();
  const data = rows.map((r) => ({ set: r.set, ub: r.ub, g: ((r.k - r.s) / r.ub) * 100, k: r.k, s: r.s, d: r.k - r.s }));
  const col = (d: number) => (d > 0 ? "var(--good)" : d < 0 ? "var(--bad)" : "var(--base-fill)");
  const ymax = Math.max(10, Math.ceil(Math.max(...data.map((x) => x.g)) / 10) * 10);
  return (
    <div className="h-[300px] px-2 pb-3 pt-3">
      <ResponsiveContainer>
        <ScatterChart margin={{ top: 8, right: 20, bottom: 18, left: 0 }}>
          <CartesianGrid {...GRID} />
          <XAxis type="number" dataKey="ub" {...AX} domain={[0, "dataMax + 4"]} label={{ value: "UB (số bộ tối đa theo diện tích)", position: "insideBottom", offset: -12, fill: "var(--muted)", fontSize: 11 }} />
          <YAxis type="number" dataKey="g" {...AX} domain={[-3, ymax]} ticks={Array.from({ length: ymax / 10 + 1 }, (_, i) => i * 10)} tickFormatter={(v) => (v > 0 ? `+${v}` : `${v}`)} width={36} />
          <ZAxis range={[70, 70]} />
          <ReferenceLine y={0} stroke="var(--line-strong)" />
          <Tooltip cursor={false} content={({ active, payload }) => {
            if (!active || !payload?.length) return null; const x = payload[0].payload; const th = s.instances[x.set]?.thumb;
            return <div className="w-[220px] rounded-lg border border-line bg-surface p-2 text-[12px] shadow-lg">
              {th && <img src={dataUrl(th)} alt="" className="mb-1.5 w-full rounded border border-line bg-[var(--sheet)]" />}
              <p className="mono font-medium">{x.set}</p>
              <p className="num text-muted">UB {x.ub} · KAS <b className="text-kas">{x.k}</b> · sparrow <b style={{ color: "var(--rival)" }}>{x.s}</b></p></div>;
          }} />
          <Scatter data={data} isAnimationActive={!reduceMotion} onClick={(d: any) => onPick(d.set ?? d.payload?.set)} style={{ cursor: "pointer" }}
            shape={(props: any) => { const on = props.payload.set === cur; return <circle cx={props.cx} cy={props.cy} r={on ? 7 : 5} fill={col(props.payload.d)} fillOpacity={on ? 1 : 0.75} stroke={on ? "var(--text)" : "var(--surface)"} strokeWidth={on ? 2 : 1.5} />; }} />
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
  if (err) return <p className="p-5 text-[13px] text-muted">Không có sơ đồ cùng ngân sách cho {set} ({err}).</p>;
  if (!da || !db || doc?.set !== set) return <Skeleton className="mx-5 mb-5 h-[300px]" />;
  return (
    <>
      <SplitCompare a={da} b={db} store={store} la={`KAS · ${ka!.n ?? kasN} kit`} lb={`sparrow · ${sp!.n ?? spN} kit`} mode={mode} height={318} />
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line px-5 py-2.5 text-[11.5px] text-muted">
        <span className="num">đuôi vải thừa: KAS {Math.max(0, Math.round(doc.L - da.xmax))} mm · sparrow {Math.max(0, Math.round(doc.L - db.xmax))} mm</span>
        <a className="inline-flex items-center gap-1 font-medium text-kas hover:underline" href={href("viewer", { ds: "mini_30", set })}>Mở trong trình xem bố cục <ExternalLink className="h-3 w-3" /></a>
      </div>
    </>
  );
}
