import { useMemo, useRef, useState } from "react";
import { Area, CartesianGrid, ComposedChart, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useInView } from "framer-motion";
import { FileSearch } from "lucide-react";
import { useApp } from "../lib/app";
import { fmt, mean } from "../lib/data";
import { href } from "../route";
import { Seg } from "../components/ui/misc";
import { cn } from "../lib/utils";

const NAMES: Record<string, string> = { in_hull: "trong hull", between_hulls: "giữa các hull", sliver: "sliver mảnh", pocket8: "pocket ≥ 8 mm", hole20: "lỗ ≥ 20 mm",
  edge_y: "mép trên/dưới", left: "mép trái", seam: "đường ghép khối", interior: "vùng trong" };
const FACETS = [{ v: "hull", l: "Theo hull", pre: "hull:" }, { v: "size", l: "Theo cỡ lỗ", pre: "size:" }, { v: "loc", l: "Theo vị trí", pre: "loc:" }];
const TT = { contentStyle: { background: "var(--surface)", border: "1px solid var(--line)", borderRadius: 10, fontSize: 13 }, cursor: { stroke: "var(--line)" } };

function Block({ id, n, eyebrow, title, lead, source, children, table }: { id: string; n: number; eyebrow: string; title: React.ReactNode; lead?: React.ReactNode; source: string; children: React.ReactNode; table?: React.ReactNode }) {
  const { openEvidence } = useApp();
  return (
    <section id={id} className="scroll-mt-20 border-t border-line py-14 first:border-t-0 md:py-20">
      <p className="label-xs mb-3">{n} · {eyebrow}</p>
      <h2 className="max-w-3xl text-[26px] font-semibold leading-tight tracking-tight sm:text-[32px]">{title}</h2>
      {lead && <p className="mt-3 max-w-2xl text-[15px] leading-relaxed text-muted">{lead}</p>}
      <div className="mt-8">{children}</div>
      <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-2 text-xs text-muted">
        <button className="inline-flex items-center gap-1.5 font-medium text-kas hover:underline" onClick={() => openEvidence("provenance")}><FileSearch className="h-3.5 w-3.5" />Xem nguồn</button>
        <code className="mono">{source}</code>
      </div>
      {table && <details className="mt-3 rounded-xl border border-line px-4 py-2"><summary className="cursor-pointer text-sm font-medium">Xem số liệu</summary><div className="mt-3 overflow-x-auto">{table}</div></details>}
    </section>
  );
}

export default function Insights() {
  const { s } = useApp();
  const A = s.analysis, L = A.loss, comp = A.composition;
  return (
    <div className="mx-auto max-w-6xl px-4 py-8 md:px-6 md:py-12">
      <p className="label-xs mb-2">Phân tích</p>
      <h1 className="text-[28px] font-semibold tracking-tight sm:text-[34px]">Điểm n/UB còn thiếu nằm ở đâu</h1>
      <p className="mt-2 max-w-2xl text-muted">Bốn kết luận, mỗi kết luận một hình và số liệu gốc.</p>
      <div className="mt-6">
        {comp && <Loss s={s} />}
        <Elasticity />
        <Anytime />
        <Circles />
      </div>
    </div>
  );
}

function Loss({ s }: { s: ReturnType<typeof useApp>["s"] }) {
  const comp = s.analysis.composition!, pts = s.analysis.loss.anatomy_pts ?? {};
  const ref = useRef<HTMLDivElement>(null); const inV = useInView(ref, { once: true, margin: "-15% 0px" });
  const [facet, setFacet] = useState("hull");
  const f = FACETS.find((x) => x.v === facet)!;
  const ents = Object.entries(pts).filter(([k]) => k.startsWith(f.pre) && !k.includes("*")).sort((a, b) => b[1] - a[1]);
  const maxv = Math.max(...ents.map((e) => e[1]));
  const seg = [{ k: "P", v: comp.P, c: "var(--kas)", l: "mảnh rập" }, { k: "c", v: comp.clear, c: "var(--rival-fill)", l: "khe" }, { k: "f", v: comp.free, c: "var(--base-fill)", l: "trống" }];
  const hull = [pts["hull:between_hulls"], pts["hull:in_hull"]];
  return (
    <Block id="mat-mat" n={1} eyebrow="Tổn thất" title={<><span className="tnum">{(comp.P * 100).toFixed(1)}%</span> vải là mảnh, <span className="tnum">{(comp.free * 100).toFixed(1)}%</span> trống, chỉ <span className="tnum">{(comp.clear * 100).toFixed(2)}%</span> là khe</>}
      lead="Loss anatomy trên 30 nghiệm ACC-2 của mini_30. Khe cắt không phải vấn đề; khoảng trống giữa và trong các hull mới là chỗ còn lại để lấy thêm kit." source="results/bench/loss_anatomy/tables.{json,txt}"
      table={<table className="tbl"><thead><tr><th>Mục</th><th className="text-right">điểm n/UB</th></tr></thead><tbody>{Object.entries(pts).filter(([k]) => !k.includes("*")).map(([k, v]) => <tr key={k} className="tnum"><td className="mono text-xs">{k}</td><td className="text-right">{v.toFixed(2)}</td></tr>)}</tbody></table>}>
      <div ref={ref} className="card p-5 md:p-6">
        <div className="flex h-11 w-full overflow-hidden rounded-xl" role="img" aria-label={`Mảnh ${(comp.P * 100).toFixed(1)}%, khe ${(comp.clear * 100).toFixed(2)}%, trống ${(comp.free * 100).toFixed(1)}%`}>
          {seg.map((x, i) => <div key={x.k} style={{ width: inV ? `${x.v * 100}%` : "0%", background: x.c, minWidth: inV ? 3 : 0, transition: `width 1s cubic-bezier(.16,1,.3,1) ${i * 120}ms` }} />)}
        </div>
        <div className="mt-3 flex flex-wrap gap-x-6 gap-y-1 text-sm">{seg.map((x) => <span key={x.k} className="inline-flex items-center gap-2"><i className="h-2.5 w-2.5 rounded-sm" style={{ background: x.c }} />{x.l} <b className="tnum">{(x.v * 100).toFixed(x.k === "c" ? 2 : 1)}%</b></span>)}</div>
        <div className="mt-8 grid gap-8 md:grid-cols-2">
          <div><p className="label-xs mb-2">Phần trống = <span className="tnum">{pts["free total"]?.toFixed(2)}</span> điểm n/UB</p>
            <div className="space-y-2.5">{hull.every((x) => x != null) && [["giữa các hull", hull[0]], ["trong hull", hull[1]]].map(([l, v]) => (
              <div key={l as string} className="grid grid-cols-[110px_1fr_48px] items-center gap-3 text-sm"><span className="text-muted">{l}</span><span className="h-4 rounded bg-surface2"><span className="block h-full rounded bg-base" style={{ width: inV ? `${((v as number) / (pts["free total"] || 1)) * 100}%` : 0, transition: "width 1s .5s cubic-bezier(.16,1,.3,1)", background: "var(--base-fill)" }} /></span><b className="tnum">{(v as number).toFixed(2)}</b></div>))}</div></div>
          <div><div className="mb-2 flex items-center justify-between gap-2"><p className="label-xs">Phân rã khác</p><Seg label="Chiều phân rã" value={facet} onChange={setFacet} options={FACETS.map((x) => ({ v: x.v, l: x.l }))} /></div>
            <div className="space-y-2">{ents.map(([k, v]) => (
              <div key={k} className="grid grid-cols-[110px_1fr_48px] items-center gap-3 text-sm"><span className="truncate text-muted">{k.split(":")[1].split("/").map((x) => NAMES[x] ?? x).join(" · ")}</span><span className="h-3.5 rounded bg-surface2"><span className="block h-full rounded" style={{ width: `${(v / maxv) * 100}%`, background: "var(--base-fill)" }} /></span><b className="tnum">{v.toFixed(2)}</b></div>))}</div></div>
        </div>
      </div>
    </Block>
  );
}

function Elasticity() {
  const { s } = useApp(); const E = s.analysis.elasticity; if (!E.length) return null;
  const last = E[E.length - 1];
  return (
    <Block id="do-nhay" n={2} eyebrow="Độ nhạy" title={<>Nén <span className="tnum">{last.delta}%</span> độ rộng khối cộng thêm <span className="tnum text-kas">+{last.pts.toFixed(2)}</span> điểm n/UB ({fmt(E[0].mean_nub, 4)} → {fmt(last.mean_nub, 4)})</>}
      lead="Giả sử mọi khối được nén hẹp lại δ% (quy hoạch động trên độ rộng khối H3e): mật độ khối càng cao thì càng ghép thêm được kit. Đây là mô hình độ nhạy, không phải một lần chạy thật." source="results/bench/loss_anatomy/elasticity.txt"
      table={<table className="tbl"><thead><tr><th>δ %</th><th className="text-right">Σ n</th><th className="text-right">n/UB TB</th><th className="text-right">so với gốc</th></tr></thead><tbody>{E.map((e) => <tr key={e.delta} className="tnum"><td>{e.delta}</td><td className="text-right">{e.sum_n}</td><td className="text-right">{e.mean_nub.toFixed(4)}</td><td className="text-right">+{e.pts.toFixed(2)} đ</td></tr>)}</tbody></table>}>
      <div className="card p-4 md:p-6"><div role="img" aria-label="n/UB trung bình theo mức giảm độ rộng khối" style={{ height: 280 }}>
        <ResponsiveContainer><LineChart data={E} margin={{ top: 10, right: 16, bottom: 16, left: 0 }}>
          <CartesianGrid stroke="var(--line)" vertical={false} />
          <XAxis dataKey="delta" stroke="var(--muted)" unit="%" tick={{ fontSize: 12 }} label={{ value: "giảm độ rộng khối δ", position: "insideBottom", offset: -8, fill: "var(--muted)", fontSize: 12 }} />
          <YAxis domain={["auto", "auto"]} stroke="var(--muted)" tick={{ fontSize: 12 }} tickFormatter={(v) => v.toFixed(3)} width={52} />
          <Tooltip {...TT} formatter={(v: number) => [v.toFixed(4), "n/UB"]} labelFormatter={(l) => `δ = ${l}%`} />
          <Line isAnimationActive={false} dataKey="mean_nub" stroke="var(--kas)" strokeWidth={2.5} dot={{ r: 4, fill: "var(--kas)" }} activeDot={{ r: 6 }} />
        </LineChart></ResponsiveContainer></div></div>
    </Block>
  );
}

const GRID = [0.1, 0.2, 0.5, 1, 2, 3, 5, 8, 12, 20, 30, 45, 60, 80, 100];
function Anytime() {
  const { s } = useApp();
  const mini = s.datasets.find((d) => d.key === "mini_30")!.instances;
  const [key] = useState(s.story.headline.kas_key);
  const M = Object.fromEntries(s.methods.map((m) => [m.key, m]));
  const data = useMemo(() => {
    const at = (m: string, i: string, t: number) => {
      const r = M[m]?.results[i]; if (!r?.commits?.length) return null; const pts = r.commits; let n = pts[0][1];
      for (const [tt, nn] of pts) if (tt <= t) n = Math.max(n, nn); return n / r.ub;
    };
    const insts = mini.filter((i) => M[key]?.results[i]?.commits?.length && M.kas_base_s0?.results[i]?.commits?.length);
    return { insts, rows: GRID.map((t) => {
      const v = insts.map((i) => at(key, i, t)!), b = insts.map((i) => at("kas_base_s0", i, t)!);
      return { t, mean: mean(v), base: mean(b), band: [Math.min(...v), Math.max(...v)] as [number, number] };
    }) };
  }, [mini, key]); // eslint-disable-line react-hooks/exhaustive-deps
  const at2 = data.rows.find((r) => r.t === 2), at100 = data.rows[data.rows.length - 1];
  if (!data.insts.length) return null;
  return (
    <Block id="anytime" n={3} eyebrow="Theo thời gian" title={<>Chỉ sau <span className="tnum">2 s</span>, KAS đã đạt <span className="tnum">{fmt(at2?.mean)}</span> n/UB; phần còn lại đến <span className="tnum">{fmt(at100.mean)}</span> là tinh chỉnh</>}
      lead={`Đường đậm là trung bình trên ${data.insts.length} instance (mỗi instance dùng log commit của chính nó); dải mờ là nhỏ nhất đến lớn nhất giữa các instance. Nét đứt: KAS cơ sở.`} source={`results/bench/kas_m9/mini_new_s0/*.log · "commit n=…"`}
      table={<table className="tbl"><thead><tr><th>t (s)</th><th className="text-right">KAS mới</th><th className="text-right">min</th><th className="text-right">max</th><th className="text-right">KAS cơ sở</th></tr></thead><tbody>{data.rows.map((r) => <tr key={r.t} className="tnum"><td>{r.t}</td><td className="text-right">{r.mean.toFixed(4)}</td><td className="text-right">{r.band[0].toFixed(3)}</td><td className="text-right">{r.band[1].toFixed(3)}</td><td className="text-right">{r.base.toFixed(4)}</td></tr>)}</tbody></table>}>
      <div className="card p-4 md:p-6"><div role="img" aria-label="n/UB trung bình theo thời gian, thang log" style={{ height: 320 }}>
        <ResponsiveContainer><ComposedChart data={data.rows} margin={{ top: 10, right: 16, bottom: 16, left: 0 }}>
          <CartesianGrid stroke="var(--line)" vertical={false} />
          <XAxis dataKey="t" type="number" scale="log" domain={[0.1, 100]} ticks={[0.1, 1, 10, 100]} stroke="var(--muted)" unit=" s" tick={{ fontSize: 12 }} allowDataOverflow />
          <YAxis domain={[0.4, 1]} stroke="var(--muted)" tick={{ fontSize: 12 }} tickFormatter={(v) => v.toFixed(1)} width={40} />
          <Tooltip {...TT} formatter={(v: any, n: string) => (Array.isArray(v) ? [`${v[0].toFixed(3)} – ${v[1].toFixed(3)}`, "min–max"] : [v.toFixed(4), n === "base" ? "KAS cơ sở" : "KAS mới"])} labelFormatter={(t) => `t = ${t} s`} />
          <Area isAnimationActive={false} dataKey="band" stroke="none" fill="var(--kas)" fillOpacity={0.14} type="stepAfter" />
          <Line isAnimationActive={false} dataKey="base" stroke="var(--kas)" strokeOpacity={0.6} strokeDasharray="5 4" strokeWidth={2} dot={false} type="stepAfter" />
          <Line isAnimationActive={false} dataKey="mean" stroke="var(--kas)" strokeWidth={2.75} dot={false} type="stepAfter" />
        </ComposedChart></ResponsiveContainer></div></div>
    </Block>
  );
}

function Circles() {
  const { s } = useApp(); const rows = [...s.analysis.circles].sort((a, b) => (a.circle_share ?? 0) - (b.circle_share ?? 0) || a.name.localeCompare(b.name));
  if (!rows.length) return null;
  const kas = mean(rows.map((r) => r.n / r.ub_area)), shelf = mean(rows.filter((r) => r.shelf_n != null).map((r) => r.shelf_n! / r.ub_area)), hex = mean(rows.filter((r) => r.hex_n != null).map((r) => r.hex_n! / r.ub_area));
  const rh = 22, top = 28, left = 84, W = 720, right = 16, H = top + rows.length * rh + 14;
  const X = (v: number) => left + ((v - 0.3) / (1 - 0.3)) * (W - left - right);
  return (
    <Block id="hinh-tron" n={4} eyebrow="Hình tròn" title={<>Hình tròn: KAS <span className="tnum text-kas">{fmt(kas)}</span> so với shelf <span className="tnum">{fmt(shelf)}</span> và hex-packing <span className="tnum">{fmt(hex)}</span></>}
      lead={`${rows.length} instance tổng hợp, sắp theo tỉ lệ mảnh tròn. Hex-packing chỉ có cho ${rows.filter((r) => r.hex_n != null).length} instance toàn tròn. n/UB tính theo UB diện tích; trục bắt đầu ở 0.30.`} source="results/bench/circles/{m9_t100.csv,bounds.jsonl}"
      table={<table className="tbl"><thead><tr><th>Instance</th><th>Tỉ lệ tròn</th><th>Regime</th><th className="text-right">UB</th><th className="text-right">KAS n</th><th className="text-right">shelf n</th><th className="text-right">hex n</th></tr></thead><tbody>{rows.map((r) => <tr key={r.name} className="tnum"><td><a className="mono text-kas hover:underline" href={href("viewer", { ds: "circles", set: r.name })}>{r.name}</a></td><td>{r.circle_share ?? "–"}</td><td>{r.regime ?? "–"}</td><td className="text-right">{r.ub_area}</td><td className="text-right">{r.n}</td><td className="text-right">{r.shelf_n ?? "–"}</td><td className="text-right">{r.hex_n ?? "–"}</td></tr>)}</tbody></table>}>
      <div className="card p-4 md:p-6">
        <div className="mb-2 flex flex-wrap gap-4 text-xs text-muted">{[["var(--kas)", "KAS"], ["var(--base-fill)", "Hex packing"]].map(([c, l]) => <span key={l} className="inline-flex items-center gap-1.5"><i className="h-2.5 w-2.5 rounded-full" style={{ background: c }} />{l}</span>)}<span className="inline-flex items-center gap-1.5"><i className="h-2.5 w-2.5 rounded-full border border-muted" />Shelf (mốc sàn)</span></div>
        <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label="n/UB từng instance hình tròn: KAS, hex, shelf" style={{ display: "block" }}>
          {[0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1].map((t) => <g key={t}><line x1={X(t)} x2={X(t)} y1={top - 8} y2={H - 12} stroke="var(--line)" /><text x={X(t)} y={top - 12} textAnchor="middle" fontSize={10.5} fill="var(--muted)" className="tnum">{t.toFixed(1)}</text></g>)}
          {rows.map((r, i) => { const y = top + i * rh + rh / 2; const k = r.n / r.ub_area;
            return (<g key={r.name}><text x={left - 8} y={y + 3.5} textAnchor="end" fontSize={10.5} fill="var(--text)" className="mono">{r.name}</text>
              {r.hex_n != null && <circle cx={X(r.hex_n / r.ub_area)} cy={y} r={4.5} fill="var(--base-fill)"><title>{`hex ${r.hex_n}/${r.ub_area}`}</title></circle>}
              {r.shelf_n != null && X(r.shelf_n / r.ub_area) > left && <circle cx={X(r.shelf_n / r.ub_area)} cy={y} r={4} fill="none" stroke="var(--muted)" strokeWidth={1.5}><title>{`shelf ${r.shelf_n}/${r.ub_area}`}</title></circle>}
              <circle cx={X(k)} cy={y} r={5.5} fill="var(--kas)" stroke="var(--surface)" strokeWidth={1.5}><title>{`KAS ${r.n}/${r.ub_area} = ${k.toFixed(3)}`}</title></circle></g>); })}
        </svg>
        <p className={cn("mt-2 text-xs text-muted")}>Shelf thường nằm dưới 0.30 nên không vẽ nếu ngoài trục; giá trị trung bình xem ở tiêu đề.</p>
      </div>
    </Block>
  );
}
