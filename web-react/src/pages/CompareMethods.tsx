import { useMemo, useState } from "react";
import { ArrowDown, ArrowUp, ArrowUpRight, Download, Search } from "lucide-react";
import { useApp } from "../lib/app";
import { dataUrl, fmt, mean, methodsFor, roleVar, stats } from "../lib/data";
import { go, href, setQuery } from "../route";
import { BarList, Dumbbell, Legend, type BarRow } from "../components/charts";
import { FairChip } from "../components/FairChip";
import { Callout, Seg } from "../components/ui/misc";
import { cn } from "../lib/utils";

type SortKey = "set" | "ub" | "na" | "nb" | "d" | "nub" | "wall";
/** Method explorer (all datasets, all runs): ranking, paired dumbbell, per-instance table. Lives in a "Chi tiết" expander on the compare page. */
export default function CompareMethods({ q }: { q: URLSearchParams }) {
  const { s } = useApp();
  const [ds, setDsRaw] = useState(q.get("ds") ?? "mini_30");
  const dset = s.datasets.find((d) => d.key === ds) ?? s.datasets[0];
  const insts = dset.instances;
  const avail = useMemo(() => methodsFor(s, insts, 0.3, dset.key), [s, insts, dset.key]);
  const pick = (want: string, fb: number) => (avail.find((m) => m.key === want) ?? avail[Math.min(fb, avail.length - 1)])?.key;
  const defA = dset.key === "dev_200" ? "kas_dev200_new" : dset.key === "circles" ? "kas_circles" : dset.key === "q0" ? "kas_q0" : "kas_new_s0";
  const defB = dset.key === "dev_200" ? "kas_dev200_base" : dset.key === "circles" ? "circ_hex" : dset.key === "q0" ? "kas_q0" : "sparrow_a120";
  const [ka, setKa] = useState<string | null>(q.get("a")); const [kb, setKb] = useState<string | null>(q.get("b"));
  const A = avail.find((m) => m.key === (ka && avail.some((m) => m.key === ka) ? ka : pick(defA, 0)))!;
  const B = avail.find((m) => m.key === (kb && avail.some((m) => m.key === kb) ? kb : pick(defB, 1)))!;
  const setDs = (v: string) => { setDsRaw(v); setKa(null); setKb(null); setQuery("compare", { ds: v, mx: "1" }); };

  // ranking
  const stRows = avail.map((m) => ({ m, st: stats(m, insts) }));
  const top = Math.max(...stRows.map((r) => r.st.meanNUB));
  const isFloor = (r: { m: { emphasis: string }; st: { meanNUB: number } }) => r.m.emphasis === "floor" || r.st.meanNUB < 0.55 * top;
  const toRow = (r: (typeof stRows)[number]): BarRow => ({ key: r.m.key, label: r.m.short_label, value: r.st.meanNUB, role: r.m.role, strong: r.m.emphasis === "primary", count: r.st.count, note: r.st.invalid ? `${r.st.invalid} nghiệm không hợp lệ` : undefined });
  const ranked = stRows.filter((r) => !isFloor(r)).map(toRow).sort((a, b) => b.value - a.value);
  const floors = stRows.filter(isFloor).map(toRow);
  const minAxis = Math.max(0, Math.floor((Math.min(...ranked.map((r) => r.value)) - 0.04) * 20) / 20);

  // pair
  const common = insts.filter((i) => A?.results[i] && B?.results[i]);
  const diffs = common.map((i) => A.results[i].n - B.results[i].n);
  const win = diffs.filter((d) => d > 0).length, tie = diffs.filter((d) => d === 0).length, loss = diffs.filter((d) => d < 0).length;
  const dumb = [...common].sort((a, b) => s.instances[a].UB - s.instances[b].UB).map((i) => ({ id: i, a: A.results[i].n / A.results[i].ub, b: B.results[i].n / B.results[i].ub, ub: A.results[i].ub, na: A.results[i].n, nb: B.results[i].n, label: i.replace("set_000", "#") + " · UB " + A.results[i].ub }));

  // table
  const [search, setSearch] = useState(""); const [filter, setFilter] = useState<"all" | "w" | "t" | "l">("all");
  const [sort, setSort] = useState<{ k: SortKey; dir: 1 | -1 }>({ k: "d", dir: -1 });
  const [hoverSet, setHoverSet] = useState<{ id: string; y: number } | null>(null);
  const rows = useMemo(() => {
    if (!A || !B) return [];
    const r = common.map((i) => { const a = A.results[i], b = B.results[i]; return { set: i, ub: a.ub, na: a.n, nb: b.n, d: a.n - b.n, nub: a.n / a.ub, wall: a.wall ?? 0, valid: a.valid && b.valid }; });
    const f = r.filter((x) => (filter === "all" || (filter === "w" ? x.d > 0 : filter === "t" ? x.d === 0 : x.d < 0)) && x.set.includes(search.trim().toLowerCase()));
    return f.sort((x, y) => (sort.k === "set" ? x.set.localeCompare(y.set) : (x[sort.k] as number) - (y[sort.k] as number)) * sort.dir || x.set.localeCompare(y.set));
  }, [A, B, common, filter, search, sort]);
  const th = (k: SortKey, l: string, right = false) => (
    <th scope="col" aria-sort={sort.k === k ? (sort.dir > 0 ? "ascending" : "descending") : "none"} className={right ? "text-right" : ""}>
      <button className="inline-flex items-center gap-1 hover:text-fg" onClick={() => setSort({ k, dir: sort.k === k ? (-sort.dir as 1 | -1) : -1 })}>{l}{sort.k === k && (sort.dir > 0 ? <ArrowUp className="h-3 w-3" /> : <ArrowDown className="h-3 w-3" />)}</button></th>);
  const csv = () => {
    const t = "instance,UB,A_n,B_n,delta,A_nUB,A_wall\n" + rows.map((r) => [r.set, r.ub, r.na, r.nb, r.d, r.nub.toFixed(4), r.wall].join(",")).join("\n");
    const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([t], { type: "text/csv" })); a.download = `compare_${ds}_${A.key}_vs_${B.key}.csv`; a.click(); URL.revokeObjectURL(a.href);
  };
  const sparrowInvolved = A?.role === "rival" || B?.role === "rival";

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <p className="max-w-2xl text-[12.5px] text-muted">{dset.label}. n/UB trung bình trên các instance có kết quả (số instance trong ngoặc).</p>
        <Seg label="Bộ dữ liệu" value={dset.key} onChange={setDs} options={s.datasets.map((d) => ({ v: d.key, l: `${d.key.replace("_", "-")} · ${d.instances.length}` }))} />
      </div>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)]">
        <section className="border-t-2 border-[var(--ink)] pt-3" aria-labelledby="rank-h">
          <h2 id="rank-h" className="mb-4 text-[15px] font-bold">Xếp hạng n/UB</h2>
          {ranked.length ? <BarList rows={ranked} floorRows={floors} min={minAxis} onPick={(k) => { setKa(k); }} activeKey={A?.key} /> : <p className="text-sm text-muted">Chưa có dữ liệu.</p>}
          <p className="mt-3 text-xs text-muted">Bấm một dòng để đặt làm A. Màu theo vai trò: cam = KAS, xám đậm = sparrow, xám nhạt = baseline.</p>
          {ranked.some((r) => r.role === "rival") && <FairChip className="mt-3" />}
        </section>

        <section className="border-t-2 border-[var(--ink)] pt-3" aria-labelledby="pair-h">
          <div className="mb-4 flex flex-wrap items-center gap-2"><h2 id="pair-h" className="mr-auto text-[15px] font-bold">So sánh cặp</h2>
            <label className="sr-only" htmlFor="c-a">Phương pháp A</label>
            <select id="c-a" className="sel h-9 text-[13px]" value={A?.key} onChange={(e) => setKa(e.target.value)}>{avail.map((m) => <option key={m.key} value={m.key}>A: {m.short_label}</option>)}</select>
            <label className="sr-only" htmlFor="c-b">Phương pháp B</label>
            <select id="c-b" className="sel h-9 text-[13px]" value={B?.key} onChange={(e) => setKb(e.target.value)}>{avail.map((m) => <option key={m.key} value={m.key}>B: {m.short_label}</option>)}</select></div>
          {A && B && common.length > 0 ? (
            <>
              <div className="mb-4 grid grid-cols-3 gap-3">
                {[{ l: "A thắng", v: win, c: "var(--kas)" }, { l: "Hòa", v: tie, c: "var(--muted)" }, { l: "A thua", v: loss, c: "var(--bad)" }].map((x) => (
                  <div key={x.l} className="border-t-[3px] border-[var(--ink)] pt-2"><p className="text-xs text-muted">{x.l}</p><p className="numeral text-[44px]" style={{ color: x.c }}>{x.v}<span className="text-sm font-normal text-muted"> /{common.length}</span></p></div>))}
              </div>
              <p className="mb-3 text-sm text-muted">Chênh lệch n trung bình (A − B): <b className="tnum text-fg">{mean(diffs) >= 0 ? "+" : ""}{fmt(mean(diffs), 2)}</b> bộ trên mỗi bộ rập · n/UB: <b className="tnum text-fg">{fmt(mean(common.map((i) => A.results[i].n / A.results[i].ub)))}</b> so với <b className="tnum text-fg">{fmt(mean(common.map((i) => B.results[i].n / B.results[i].ub)))}</b></p>
              <Legend items={[{ color: roleVar(A.role), label: `A: ${A.short_label}` }, { color: roleVar(B.role), label: `B: ${B.short_label}` }]} />
              <div className="mt-3 max-h-[380px] overflow-y-auto scroll-thin pr-1"><Dumbbell rows={dumb} A={A} B={B} s={s} height={20} onRow={(id) => go("viewer", { ds, set: id, a: A.key, b: B.key, mode: "ab" })} /></div>
              {sparrowInvolved && <FairChip className="mt-3" />}
            </>
          ) : <Callout kind="warn">Hai phương pháp này chưa có instance chung trong bộ dữ liệu đang chọn.</Callout>}
        </section>
      </div>

      {A && B && common.length > 0 && (
        <section className="overflow-hidden border-t-2 border-[var(--ink)]" aria-labelledby="tbl-h">
          <div className="flex flex-wrap items-center gap-2 py-3">
            <h2 id="tbl-h" className="mr-auto text-[15px] font-bold">Từng bộ rập ({rows.length}/{common.length})</h2>
            <div className="relative"><Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-muted" aria-hidden /><input className="sel h-9 w-44 pl-8 text-[13px]" placeholder="Tìm instance…" aria-label="Tìm instance" value={search} onChange={(e) => setSearch(e.target.value)} /></div>
            <Seg label="Lọc kết quả" value={filter} onChange={setFilter} options={[{ v: "all", l: "Tất cả" }, { v: "w", l: "A thắng" }, { v: "t", l: "Hòa" }, { v: "l", l: "A thua" }]} />
            <button className="btn btn-sm h-9" onClick={csv}><Download className="h-4 w-4" />CSV</button>
          </div>
          <div className="max-h-[520px] overflow-auto scroll-thin" tabIndex={0} aria-label="Bảng so sánh từng instance">
            <table className="tbl">
              <thead><tr>{th("set", "Instance")}{th("ub", "UB", true)}{th("na", "A n", true)}{th("nb", "B n", true)}{th("d", "A − B", true)}{th("nub", "n/UB (A)")}{th("wall", "Wall A", true)}<th scope="col">Hợp lệ</th><th scope="col"><span className="sr-only">Mở</span></th></tr></thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.set} className="tnum hover:bg-surface2" onMouseEnter={(e) => setHoverSet({ id: r.set, y: e.currentTarget.getBoundingClientRect().top })} onMouseLeave={() => setHoverSet(null)}>
                    <td className="mono text-[13px]">{r.set}</td><td className="text-right">{r.ub}</td><td className="text-right">{r.na}</td><td className="text-right">{r.nb}</td>
                    <td className={cn("text-right font-medium", r.d > 0 ? "text-good" : r.d < 0 ? "text-bad" : "text-muted")}>{r.d > 0 ? "▲ +" : r.d < 0 ? "▼ " : "= "}{r.d}</td>
                    <td><span className="inline-flex items-center gap-2"><span className="inline-block h-1.5 w-20 overflow-hidden rounded-full bg-surface2" aria-hidden><span className="block h-full" style={{ width: `${r.nub * 100}%`, background: roleVar(A.role) }} /></span>{r.nub.toFixed(3)}</span></td>
                    <td className="text-right text-muted">{r.wall ? r.wall.toFixed(1) + " s" : "–"}</td>
                    <td>{r.valid ? <span className="text-kas">✓ hợp lệ</span> : <span className="text-bad">✗ không</span>}</td>
                    <td><a className="inline-flex items-center gap-1 text-kas hover:underline" href={href("viewer", { ds, set: r.set, a: A.key, b: B.key, mode: "ab" })}>Mở<ArrowUpRight className="h-3.5 w-3.5" /></a></td>
                  </tr>))}
                {!rows.length && <tr><td colSpan={9} className="py-8 text-center text-muted">Không có instance khớp bộ lọc.</td></tr>}
              </tbody>
            </table>
          </div>
        </section>
      )}
      {hoverSet && s.instances[hoverSet.id]?.thumb && (
        <div className="pointer-events-none fixed right-6 z-30 hidden w-[280px] border border-[var(--ink)] bg-[var(--bg)] p-2 md:block" style={{ top: Math.min(Math.max(70, hoverSet.y - 40), window.innerHeight - 140) }}>
          <img src={dataUrl(s.instances[hoverSet.id].thumb!)} alt={`Bản xem trước ${hoverSet.id}`} className="w-full rounded-md bg-[var(--sheet)]" width={280} height={70} />
          <p className="mt-1 px-1 text-[11px] text-muted"><span className="mono">{hoverSet.id}</span> · run {s.instances[hoverSet.id].thumb_run}</p></div>)}
    </div>
  );
}
