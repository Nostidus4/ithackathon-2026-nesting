import { ArrowRight, Database, FileCode2, Film, ListTree, Lock, MemoryStick, Scale, ShieldCheck } from "lucide-react";
import { useApp } from "../lib/app";
import { useProduct, vd, vp } from "../lib/product";
import { Card, CardHead, DotMatrix, Expander, Page, PageError, PageHeader, PageLoading, Pill, SourceTip } from "../components/ds";
import { Tip } from "../components/ui/tooltip";

const DS_COL = { dev: "var(--base-fill)", eval: "var(--kas)", fresh: "var(--good)" } as const;
const METHOD_LABEL: Record<string, string> = { two_stage: "Hai bước (đóng băng)", feat_only: "Chỉ đặc trưng rập", const: "Hằng số", raw_nt: "n(t) thô" };
const METRIC: [string, string, (x: number) => string][] = [["exact", "Đúng số bộ", (x) => vp(x)], ["within1", "Sai ≤ 1 bộ", (x) => vp(x)], ["MAPE", "MAPE vải", (x) => `${vd(x, 2)}%`], ["MAEn", "MAE bộ", (x) => vd(x, 2)]];

export default function Verify() {
  const { openEvidence } = useApp();
  const { p, err } = useProduct();
  if (err) return <PageError msg={err} />;
  if (!p) return <PageLoading />;
  const e = p.eval200, v = p.validity, fk = p.fresh150_kas, dv = p.dev200_walls, f = p.forecast.fresh150;
  const res = f.result ?? {};
  const sets = [
    dv && { k: "dev", name: "dev-200", role: "phát triển + huấn luyện dự báo", n: dv.n, bad: dv.invalid, wall: Math.max(...dv.walls), walls: dv.walls, nubs: dv.nubs, src: dv.source },
    { k: "eval", name: "eval-200", role: "held-out · số báo cáo chính", n: e.n_instances, bad: e.invalid, wall: e.wall_max, walls: e.walls, nubs: e.nubs, src: e.source },
    fk && { k: "fresh", name: "fresh150", role: "chưa từng dùng · kiểm chứng cuối", n: fk.n_instances, bad: fk.invalid, wall: fk.wall_max, walls: fk.walls, nubs: fk.nubs, src: fk.source },
  ].filter(Boolean) as { k: keyof typeof DS_COL; name: string; role: string; n: number; bad: number; wall: number; walls: number[]; nubs: number[]; src: string }[];
  const total = sets.reduce((a, x) => a + x.n, 0) + v.mini30.runs_total, totalBad = sets.reduce((a, x) => a + x.bad, 0) + v.mini30.invalid_total;
  const mean = (a: number[]) => a.reduce((x, y) => x + y, 0) / a.length;

  return (
    <Page>
      <PageHeader icon={ShieldCheck} title="Kiểm chứng" sub="Mọi sơ đồ qua validator chính xác trước khi được tính; số liệu đọc lại từ file kết quả."
        actions={<Pill tone={totalBad ? "bad" : "good"}>{totalBad} lỗi / {total.toLocaleString("vi-VN")} lượt chạy</Pill>} />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {sets.map((x) => (
          <Card key={x.k} as="div" className="card-hover flex flex-col p-5">
            <div className="flex items-start justify-between gap-2">
              <div><p className="flex items-center gap-1.5 text-[13.5px] font-semibold"><i className="h-2 w-2 rounded-full" style={{ background: DS_COL[x.k] }} />{x.name}</p><p className="mt-0.5 text-[11.5px] text-muted">{x.role}</p></div>
              <SourceTip source={x.src} />
            </div>
            <div className="mt-4 flex items-end justify-between">
              <p className="flex items-baseline gap-1.5"><span className="num text-[32px] font-semibold leading-none" style={{ color: x.bad ? "var(--bad)" : "var(--good)" }}>{x.bad}</span><span className="text-[12.5px] text-muted">lỗi / {x.n}</span></p>
              <ShieldCheck className="h-6 w-6" style={{ color: x.bad ? "var(--bad)" : "var(--good)" }} aria-hidden />
            </div>
            <div className="mt-3 grid grid-cols-2 gap-2 text-[11.5px]">
              <div><p className="text-muted">wall tối đa</p><p className="num font-semibold">{vd(x.wall, 2)} s</p></div>
              <div><p className="text-muted">n/UB TB</p><p className="num font-semibold">{vd(mean(x.nubs), 3)}</p></div>
            </div>
            <div className="mt-auto pt-4"><DotMatrix total={x.n} bad={x.bad} cols={40}  /></div>
          </Card>))}
        <Card as="div" className="card-hover flex flex-col p-5">
          <div className="flex items-start justify-between gap-2">
            <div><p className="text-[13.5px] font-semibold">mini-30 · mọi phương pháp</p><p className="mt-0.5 text-[11.5px] text-muted">KAS + đối chứng + so sánh công bằng</p></div>
            <SourceTip source="summary.json (story.invalid_total, runs_total)" />
          </div>
          <div className="mt-4 flex items-end justify-between">
            <p className="flex items-baseline gap-1.5"><span className="num text-[32px] font-semibold leading-none" style={{ color: v.mini30.invalid_total ? "var(--bad)" : "var(--good)" }}>{v.mini30.invalid_total}</span><span className="text-[12.5px] text-muted">lỗi / {v.mini30.runs_total}</span></p>
            <ShieldCheck className="h-6 w-6 text-good" aria-hidden />
          </div>
          <div className="mt-3 grid grid-cols-2 gap-2 text-[11.5px]">
            <div><p className="text-muted">wall tối đa</p><p className="num font-semibold">{v.mini30.wall_max != null ? `${vd(v.mini30.wall_max, 2)} s` : "–"}</p></div>
            <div><p className="text-muted">RAM đỉnh</p><p className="num font-semibold">{vd(e.ram_peak_kb / 1024, 0)} MB</p></div>
          </div>
          <div className="mt-auto pt-4"><DotMatrix total={v.mini30.runs_total} bad={v.mini30.invalid_total} cols={60} size={4} gap={1.5} /></div>
        </Card>
      </div>

      <div className="mt-4 grid grid-cols-12 gap-4">
        <Card className="col-span-12 lg:col-span-7">
          <CardHead title="Thời gian chạy so với ngân sách" hint={`Mỗi chấm là một lượt chạy (wall đo bên ngoài, gồm nạp/ghi file); ngân sách ${e.time_budget} s.`} source={sets.map((x) => x.src).join("; ")} />
          <WallStrip sets={sets} budget={e.time_budget} />
        </Card>
        <Card className="col-span-12 lg:col-span-5">
          <CardHead title="Phân bố n/UB từng instance" hint="Cùng KAS mặc định, 100 s, seed 0." />
          <Ridge sets={sets} />
        </Card>

        <Card className="col-span-12 lg:col-span-7">
          <CardHead title="Tập dữ liệu và vai trò" hint="Theo thứ tự sử dụng; mô hình dự báo đóng băng trước khi chấm fresh150." source={String(v.dataset_facts.source)} />
          <Splits p={p} />
        </Card>
        <Card className="col-span-12 lg:col-span-5">
          <CardHead title="Bằng chứng" hint="Mở nguồn gốc từng con số." />
          <ul className="grid grid-cols-1 gap-2 p-5 pt-4 sm:grid-cols-2">
            {([["fair", Scale, "So sánh cùng ngân sách"], ["validity", ShieldCheck, "Độ tin cậy phép đo"], ["provenance", ListTree, "Truy vết số liệu"], ["data", Database, "Dữ liệu & cảnh báo"], ["replay", Film, "Replay của solver"]] as const).map(([k, Icon, l]) => (
              <li key={k}><button onClick={() => openEvidence(k)} className="group flex w-full items-center gap-2.5 rounded-lg border border-line px-3 py-2.5 text-left text-[12.5px] font-medium transition-colors hover:border-line-strong hover:bg-surface2">
                <Icon className="h-4 w-4 text-kas" aria-hidden /><span className="flex-1">{l}</span><ArrowRight className="h-3.5 w-3.5 text-subtle transition-transform group-hover:translate-x-0.5" aria-hidden /></button></li>))}
            <li className="flex items-center gap-2.5 rounded-lg bg-surface2 px-3 py-2.5 text-[12.5px]"><FileCode2 className="h-4 w-4 text-muted" aria-hidden /><span className="flex-1">DXF round-trip</span><span className="num font-semibold">{(p.export.roundtrip_mm * 1e10).toFixed(0)}×10⁻¹⁰ mm</span></li>
            <li className="flex items-center gap-2.5 rounded-lg bg-surface2 px-3 py-2.5 text-[12.5px] sm:col-span-2"><MemoryStick className="h-4 w-4 text-muted" aria-hidden /><span className="flex-1">RAM đỉnh (RSS, {e.ram_samples.toLocaleString("vi-VN")} mẫu)</span><span className="num font-semibold">{vd(e.ram_peak_kb / 1024, 0)} MB</span></li>
          </ul>
        </Card>
      </div>

      <Expander className="mt-4" title="Chi tiết: kết quả fresh150 của bộ dự báo, thông số tập dữ liệu">
        <div className="grid gap-6 lg:grid-cols-[1.4fr_1fr]">
          {f.status === "ready" ? (
            <div className="overflow-x-auto"><p className="label-xs mb-2 flex items-center gap-1.5"><Lock className="h-3 w-3" />fresh150 · mô hình đóng băng, chạy một lần</p>
              <table className="tbl"><thead><tr><th>Mô hình</th>{METRIC.map(([k, l]) => <th key={k} className="text-right">{l}</th>)}</tr></thead>
                <tbody>{Object.keys(METHOD_LABEL).filter((m) => res[m]).map((m) => <tr key={m}><td>{METHOD_LABEL[m]}</td>{METRIC.map(([k, , fm]) => <td key={k} className="num text-right">{res[m][k] ? <>{fm(res[m][k].v)}<span className="ml-1 text-[11px] text-muted">[{fm(res[m][k].lo)}; {fm(res[m][k].hi)}]</span></> : "–"}</td>)}</tr>)}</tbody></table>
              <p className="mt-2 text-[11.5px] text-muted">Nguồn: <span className="mono">{f.source}</span></p></div>
          ) : <p className="text-muted">fresh150: đang chạy, sẽ cập nhật. {f.note}</p>}
          <div className="overflow-x-auto"><table className="tbl"><tbody>
            {([["Tập huấn luyện gốc", `${v.dataset_facts.train_instances} instance`], ["Vải", String(v.dataset_facts.fabric)], ["Số mảnh / bộ", String(v.dataset_facts.pieces_per_set)], ["Số loại / bộ", String(v.dataset_facts.types_per_set)], ["UB (trung vị; khoảng)", `${v.dataset_facts.UB_median}; ${v.dataset_facts.UB_range}`], ["Mảnh trên một sơ đồ", String(v.dataset_facts.layout_pieces ?? "–")]] as [string, string][]).map(([l, x]) => <tr key={l}><td className="text-muted">{l}</td><td className="num text-right">{x}</td></tr>)}
          </tbody></table>
            <p className="mt-2 text-[11.5px] text-muted">Wall trong log nội bộ của kas tối đa 97,13 s ({e.log_note.split(":")[0]}).</p></div>
        </div>
      </Expander>
    </Page>
  );
}

type DS = { k: keyof typeof DS_COL; name: string; walls: number[]; nubs: number[] };

/** Deterministic jitter so the strip plot is stable between renders. */
const jit = (i: number) => ((Math.sin(i * 12.9898) * 43758.5453) % 1 + 1) % 1;

function WallStrip({ sets, budget }: { sets: DS[]; budget: number }) {
  const W = 720, rowH = 54, top = 14, left = 82, right = 70, H = top + sets.length * rowH + 30;
  const lo = 96.5, hi = budget + 0.5;
  const X = (t: number) => left + ((Math.min(hi, Math.max(lo, t)) - lo) / (hi - lo)) * (W - left - right);
  const ticks = [97, 98, 99, 100].filter((t) => t <= hi);
  return (
    <div className="px-5 pb-4 pt-3">
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label={`Thời gian chạy từng lượt, mọi lượt dưới ngân sách ${budget} s`}>
        <defs><marker id="ar" viewBox="0 0 6 6" refX="3" refY="3" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0 0L6 3L0 6z" fill="var(--good)" /></marker></defs>
        <rect x={X(budget)} y={top - 6} width={W - right - X(budget)} height={sets.length * rowH + 6} fill="var(--bad-soft)" />
        {ticks.map((t) => <g key={t}><line x1={X(t)} x2={X(t)} y1={top - 6} y2={top + sets.length * rowH} stroke="var(--line)" />
          <text x={X(t)} y={H - 10} textAnchor="middle" fontSize={11} fill="var(--muted)" fontFamily="JetBrains Mono Variable">{t} s</text></g>)}
        <line x1={X(budget)} x2={X(budget)} y1={top - 6} y2={top + sets.length * rowH} stroke="var(--bad)" strokeWidth={1.5} strokeDasharray="5 4" />
        <text x={X(budget) + 6} y={top + 8} fontSize={11} fill="var(--bad)" fontWeight={600}>ngân sách</text>
        {(() => { const mx = Math.max(...sets.flatMap((s) => s.walls)); const y = top + sets.length * rowH - 4; return <g>
          <line x1={X(mx)} x2={X(budget)} y1={y} y2={y} stroke="var(--good)" strokeWidth={1.5} markerEnd="url(#ar)" markerStart="url(#ar)" />
          <text x={(X(mx) + X(budget)) / 2} y={y - 6} textAnchor="middle" fontSize={11} fill="var(--good)" fontWeight={600}>dư ≥ {vd(budget - mx, 1)} s</text></g>; })()}
        {sets.map((s, r) => {
          const y0 = top + r * rowH, mx = Math.max(...s.walls);
          return (
            <g key={s.k}>
              <text x={0} y={y0 + rowH / 2 + 4} fontSize={12} fill="var(--text)" fontWeight={500}>{s.name}</text>
              {s.walls.map((w, i) => <circle key={i} cx={X(w)} cy={y0 + 10 + jit(i + r * 1000) * (rowH - 20)} r={2.6} fill={DS_COL[s.k]} opacity={0.6} />)}
              <line x1={X(mx)} x2={X(mx)} y1={y0 + 6} y2={y0 + rowH - 6} stroke="var(--text)" strokeWidth={1.5} />
              <text x={X(mx) + 6} y={y0 + rowH / 2 + 4} fontSize={10.5} fill="var(--muted)" fontFamily="JetBrains Mono Variable">max {vd(mx, 2)}</text>
            </g>);
        })}
      </svg>
    </div>
  );
}

function Ridge({ sets }: { sets: DS[] }) {
  const lo = 0.7, hi = 0.95, bins = 25, W = 520, rowH = 62, left = 74, right = 18, top = 14, H = top + sets.length * rowH + 22;
  const bw = (W - left - right) / bins;
  return (
    <div className="px-5 pb-4 pt-3">
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label="Histogram n/UB của từng tập">
        {sets.map((s, r) => {
          const c = new Array(bins).fill(0); s.nubs.forEach((v) => c[Math.min(bins - 1, Math.max(0, Math.floor(((v - lo) / (hi - lo)) * bins)))]++);
          const mx = Math.max(...c), base = top + (r + 1) * rowH - 6, m = s.nubs.reduce((a, b) => a + b, 0) / s.nubs.length;
          return (
            <g key={s.k}>
              <text x={0} y={base - 4} fontSize={12} fill="var(--text)" fontWeight={500}>{s.name}</text>
              <line x1={left} x2={W - right} y1={base} y2={base} stroke="var(--line)" />
              {c.map((x, i) => x ? <Tip key={i} content={<span className="num">{vd(lo + i * (hi - lo) / bins, 2)}–{vd(lo + (i + 1) * (hi - lo) / bins, 2)}: {x} instance</span>}>
                <rect x={left + i * bw + 1} y={base - (x / mx) * (rowH - 14)} width={bw - 2} height={(x / mx) * (rowH - 14)} rx={2} fill={DS_COL[s.k]} opacity={0.75} /></Tip> : null)}
              <line x1={left + ((m - lo) / (hi - lo)) * (W - left - right)} x2={left + ((m - lo) / (hi - lo)) * (W - left - right)} y1={base - rowH + 8} y2={base} stroke="var(--text)" strokeDasharray="3 2" />
              <text x={left + ((m - lo) / (hi - lo)) * (W - left - right) - 5} y={base - rowH + 14} textAnchor="end" fontSize={10.5} fill="var(--text)" fontWeight={600} fontFamily="JetBrains Mono Variable">TB {vd(m, 3)}</text>
            </g>);
        })}
        {[0.7, 0.75, 0.8, 0.85, 0.9, 0.95].map((t) => <text key={t} x={left + ((t - lo) / (hi - lo)) * (W - left - right)} y={H - 6} textAnchor="middle" fontSize={10.5} fill="var(--muted)" fontFamily="JetBrains Mono Variable">{vd(t, 2)}</text>)}
      </svg>
    </div>
  );
}

/** "200 instance dev: huấn luyện …, … (kas 0,8438)" -> "huấn luyện …, …"; "30 instance dev-mini (so sánh …)" -> "so sánh …". */
const roleShort = (r: string) => {
  const after = r.includes(":") ? r.slice(r.lastIndexOf(":") + 1) : (r.match(/\(([^)]*)\)/)?.[1] ?? r);
  return after.replace(/\s*\([^)]*\)/g, "").trim().replace(/^./, (c) => c.toUpperCase());
};
function Splits({ p }: { p: NonNullable<ReturnType<typeof useProduct>["p"]> }) {
  const v = p.validity;
  const nOf: Record<string, number | undefined> = { mini_30: v.datasets.find((d) => d.key === "mini_30")?.n, "dev-200": p.dev200_walls?.n ?? 200, "eval-200": p.eval200.n_instances, fresh150: p.fresh150_kas?.n_instances };
  const col: Record<string, string> = { mini_30: "var(--base-fill)", "dev-200": "var(--base-fill)", "eval-200": "var(--kas)", fresh150: "var(--good)" };
  return (
    <div className="px-5 pb-5 pt-4">
      <ol className="grid grid-cols-1 gap-2 sm:grid-cols-2 xl:grid-cols-4">
        {v.splits.map((x, i) => (
          <li key={x.name} className="relative flex flex-col rounded-lg border border-line px-3 py-3" style={{ borderTop: `3px solid ${col[x.name] ?? "var(--line-strong)"}` }}>
            <span className="flex items-center justify-between"><span className="flex items-center gap-1 text-[12.5px] font-semibold">{x.name.replace("_", "-")}{x.name === "fresh150" && <Lock className="h-3 w-3 text-good" />}</span><span className="num text-[11px] text-subtle">{i + 1}</span></span>
            <span className="num mt-1 text-[22px] font-semibold leading-tight" style={{ color: col[x.name] === "var(--base-fill)" ? "var(--text)" : col[x.name] }}>{nOf[x.name] ?? "–"}</span>
            <span className="mt-1 text-[11.5px] leading-snug text-muted" title={x.role}>{roleShort(x.role)}</span>
          </li>))}
      </ol>
      <p className="mt-4 text-[11.5px] text-muted">Bộ train của ban tổ chức: <span className="num text-fg">{String(v.dataset_facts.train_instances)}</span> instance · vải {String(v.dataset_facts.fabric)} · {String(v.dataset_facts.pieces_per_set)} mảnh/bộ · UB trung vị {String(v.dataset_facts.UB_median)} ({String(v.dataset_facts.UB_range)}).</p>
    </div>
  );
}
