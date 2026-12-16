import { ArrowRight, Lock } from "lucide-react";
import { useApp } from "../lib/app";
import { useProduct, vd, vp } from "../lib/product";
import { BigNum, DotMatrix, Expander, Fig, Lede, NumRow, Page, PageError, PageLoading, Section, SourceTip } from "../components/ds";
import { NegativeMarker } from "../components/MethodStrips";
import { Tip } from "../components/ui/tooltip";

const DS_COL = { dev: "var(--c-clay)", eval: "var(--c-indigo)", fresh: "var(--c-plum)" } as const;
const METHOD_LABEL: Record<string, string> = { two_stage: "Hai bước (đóng băng)", feat_only: "Chỉ đặc trưng rập", const: "Hằng số", raw_nt: "n(t) thô" };
const METRIC: [string, string, (x: number) => string][] = [["exact", "Đúng số bộ", (x) => vp(x)], ["within1", "Sai ≤ 1 bộ", (x) => vp(x)], ["MAPE", "MAPE vải", (x) => `${vd(x, 2)}%`], ["MAEn", "MAE bộ", (x) => vd(x, 2)]];

export default function Verify() {
  const { openEvidence, s } = useApp();
  const { p, err } = useProduct();
  if (err) return <PageError msg={err} />;
  if (!p) return <PageLoading />;
  const e = p.eval200, v = p.validity, fk = p.fresh150_kas, dv = p.dev200_walls, f = p.forecast.fresh150;
  const res = f.result ?? {};
  const sets = [
    dv && { k: "dev", name: "dev-200", role: "phát triển, huấn luyện dự báo", n: dv.n, bad: dv.invalid, wall: Math.max(...dv.walls), walls: dv.walls, nubs: dv.nubs, src: dv.source },
    { k: "eval", name: "eval-200", role: "giữ riêng, số báo cáo chính", n: e.n_instances, bad: e.invalid, wall: e.wall_max, walls: e.walls, nubs: e.nubs, src: e.source },
    fk && { k: "fresh", name: "fresh150", role: "chưa từng dùng, kiểm chứng cuối", n: fk.n_instances, bad: fk.invalid, wall: fk.wall_max, walls: fk.walls, nubs: fk.nubs, src: fk.source },
  ].filter(Boolean) as { k: keyof typeof DS_COL; name: string; role: string; n: number; bad: number; wall: number; walls: number[]; nubs: number[]; src: string }[];
  const total = sets.reduce((a, x) => a + x.n, 0) + v.mini30.runs_total, totalBad = sets.reduce((a, x) => a + x.bad, 0) + v.mini30.invalid_total;
  const wallMax = Math.max(...sets.map((x) => x.wall));
  const mean = (a: number[]) => a.reduce((x, y) => x + y, 0) / a.length;
  const rowsM = [...sets.map((x) => ({ name: x.name, role: x.role, n: x.n, bad: x.bad, src: x.src, c: DS_COL[x.k] as string })), { name: "mini-30", role: "mọi phương pháp, kể cả so sánh công bằng", n: v.mini30.runs_total, bad: v.mini30.invalid_total, src: "summary.json (story.invalid_total, runs_total)", c: "var(--c-olive)" }];

  return (
    <Page topic="ver">
      <Lede kicker="Kiểm chứng"
        title={totalBad ? <><em>{totalBad}</em> sơ đồ sai trong {total.toLocaleString("vi-VN")} lượt chạy.</> : <>Không một sơ đồ sai nào trong <em>{vd(total, 0)} lượt chạy</em>.</>}
        dek={<>Mọi sơ đồ đi qua validator chính xác trước khi được tính: không chồng lấn, không ra ngoài tấm vải, đủ chi tiết cho từng bộ. Số liệu trên trang này đọc lại trực tiếp từ file kết quả.</>}
        aside={<BigNum value={vd(wallMax, 1)} unit="s" tone="acc" size={104}>lượt chạy chậm nhất, trên ngân sách <b>{e.time_budget} giây</b>. Thời gian đo từ bên ngoài, gồm cả nạp và ghi file.</BigNum>} />

      <section className="mt-12" aria-label="Mỗi ô là một lượt chạy">
        <p className="ann mb-3 text-[16px] text-muted">Mỗi ô vuông là một lượt chạy; ô lỗi sẽ hiện màu đỏ.</p>
        <ol className="border-t-2 border-[var(--ink)]">
          {rowsM.map((x) => (
            <li key={x.name} className="grid items-center gap-x-6 gap-y-2 border-b border-line py-4 md:grid-cols-[180px_minmax(0,1fr)_120px]">
              <div><p className="flex items-center gap-2 text-[15px] font-bold"><i className="h-2.5 w-2.5" style={{ background: x.c }} />{x.name}</p><p className="text-[13px] text-muted">{x.role}</p></div>
              <DotMatrix total={x.n} bad={x.bad} cols={x.n > 300 ? 98 : 50} size={5} gap={2} color={x.c} />
              <p className="flex items-baseline gap-2 md:justify-end"><span className={`numeral text-[48px] ${x.bad ? "text-bad" : ""}`}>{x.bad}</span><span className="text-[13px] text-muted">lỗi / {x.n}</span><SourceTip source={x.src} /></p>
            </li>))}
        </ol>
      </section>

      <NumRow className="mt-12" items={[
        { v: vd(total, 0), acc: true, label: "Lượt chạy đã kiểm", text: "trên bốn tập dữ liệu." },
        { v: vd(wallMax, 1), unit: "s", label: "Chậm nhất", text: `ngân sách ${e.time_budget} s; dư ít nhất ${vd(e.time_budget - wallMax, 1)} s.` },
        { v: vd(e.ram_peak_kb / 1024, 0), unit: "MB", label: "RAM đỉnh", text: `RSS, ${vd(e.ram_samples, 0)} mẫu.`, source: e.ram_source },
        { v: <>{(p.export.roundtrip_mm * 1e10).toFixed(0)}<span className="text-[0.45em] font-medium text-muted">×10⁻¹⁰</span></>, unit: "mm", sig: true, label: "DXF round-trip", text: "sai số khi xuất rồi đọc lại.", source: p.export.source },
      ]} />

      <Section band title="Thời gian và chất lượng ổn định giữa các tập" lead="Không tập nào chạm ngân sách thời gian; phân bố n/UB của dữ liệu mới gần như trùng với tập phát triển.">
        <div className="grid gap-x-14 gap-y-12 lg:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)]">
          <Fig title="Thời gian chạy so với ngân sách" note="Mỗi chấm là một lượt chạy; vạch đen là lượt chậm nhất của mỗi tập." source={sets.map((x) => x.src).join("; ")}><WallStrip sets={sets} budget={e.time_budget} /></Fig>
          <Fig title="Phân bố n/UB từng bộ rập" note="KAS mặc định, 100 s, seed 0; tím là dữ liệu mới."><Ridge sets={sets} /></Fig>
        </div>
      </Section>

      <Section title="Validator nhìn thấy gì" lead="Cùng sơ đồ ở trang Tổng quan, in âm bản: đen là vải thành chi tiết, trắng là vải thừa. Validator kiểm từng đỉnh của từng chi tiết trên tấm này.">
        <NegativeMarker set={s.story.hero_instance ?? "set_000278"} runKey={s.story.headline.kas_key} />
      </Section>

      <Section title="Dữ liệu được dùng theo thứ tự" lead="Mô hình dự báo được đóng băng trước khi chấm tập cuối cùng.">
        <div className="grid gap-x-14 gap-y-12 lg:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)]">
          <Splits p={p} />
          <div className="border-t-2 border-[var(--ink)]">
            {([["fair", "So sánh cùng ngân sách"], ["validity", "Độ tin cậy phép đo"], ["provenance", "Truy vết số liệu"], ["data", "Dữ liệu và cảnh báo"], ["replay", "Replay của solver"]] as const).map(([k, l], i) => (
              <button key={k} onClick={() => openEvidence(k)} className="group flex w-full items-center gap-3 border-b border-line py-3 text-left transition-colors hover:bg-surface2">
                <span className="num text-[12px] font-semibold" style={{ color: "var(--acc)" }}>0{i + 1}</span><span className="serif flex-1 text-[19px]">{l}</span><ArrowRight className="h-4 w-4 text-muted transition-transform group-hover:translate-x-0.5" aria-hidden /></button>))}
          </div>
        </div>
      </Section>

      <div className="pt-16">
        <Expander title="Kết quả dự báo trên dữ liệu mới, thông số tập dữ liệu">
          <div className="grid gap-6 lg:grid-cols-[1.4fr_1fr]">
            {f.status === "ready" ? (
              <div className="overflow-x-auto"><p className="mb-2 flex items-center gap-1.5 text-[13px] font-bold"><Lock className="h-3 w-3" />fresh150 · mô hình đóng băng, chạy một lần</p>
                <table className="tbl"><thead><tr><th>Mô hình</th>{METRIC.map(([k, l]) => <th key={k} className="text-right">{l}</th>)}</tr></thead>
                  <tbody>{Object.keys(METHOD_LABEL).filter((m) => res[m]).map((m) => <tr key={m}><td>{METHOD_LABEL[m]}</td>{METRIC.map(([k, , fm]) => <td key={k} className="num text-right">{res[m][k] ? <>{fm(res[m][k].v)}<span className="ml-1 text-[11px] text-muted">[{fm(res[m][k].lo)}; {fm(res[m][k].hi)}]</span></> : "–"}</td>)}</tr>)}</tbody></table>
                <p className="mt-2 text-[11.5px] text-muted">Nguồn: <span className="mono">{f.source}</span></p></div>
            ) : <p className="text-muted">fresh150: đang chạy, sẽ cập nhật. {f.note}</p>}
            <div className="overflow-x-auto"><table className="tbl"><tbody>
              {([["Tập huấn luyện gốc", `${v.dataset_facts.train_instances} bộ rập`], ["Vải", String(v.dataset_facts.fabric)], ["Số mảnh / bộ", String(v.dataset_facts.pieces_per_set)], ["Số loại / bộ", String(v.dataset_facts.types_per_set)], ["UB (trung vị; khoảng)", `${v.dataset_facts.UB_median}; ${v.dataset_facts.UB_range}`], ["Mảnh trên một sơ đồ", String(v.dataset_facts.layout_pieces ?? "–")], ["n/UB trung bình (" + sets.map((x) => x.name).join(" / ") + ")", sets.map((x) => vd(mean(x.nubs), 3)).join(" / ")]] as [string, string][]).map(([l, x]) => <tr key={l}><td className="text-muted !whitespace-normal">{l}</td><td className="num text-right">{x}</td></tr>)}
            </tbody></table>
              <p className="mt-2 text-[11.5px] text-muted">Wall trong log nội bộ của kas tối đa 97,13 s ({e.log_note.split(":")[0]}).</p></div>
          </div>
        </Expander>
      </div>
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
    <div>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label={`Thời gian chạy từng lượt, mọi lượt dưới ngân sách ${budget} s`}>
        <defs><marker id="ar" viewBox="0 0 6 6" refX="3" refY="3" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0 0L6 3L0 6z" fill="var(--c-plum)" /></marker></defs>
        <rect x={X(budget)} y={top - 6} width={W - right - X(budget)} height={sets.length * rowH + 6} fill="var(--surface-2)" />
        {ticks.map((t) => <g key={t}><line x1={X(t)} x2={X(t)} y1={top - 6} y2={top + sets.length * rowH} stroke="var(--line)" />
          <text x={X(t)} y={H - 10} textAnchor="middle" fontSize={11} fill="var(--muted)" fontFamily="JetBrains Mono Variable">{t} s</text></g>)}
        <line x1={X(budget)} x2={X(budget)} y1={top - 6} y2={top + sets.length * rowH} stroke="var(--text)" strokeWidth={1.5} />
        <text x={X(budget) + 6} y={top + 8} fontSize={12} fill="var(--text)" fontWeight={700}>ngân sách</text>
        {(() => { const mx = Math.max(...sets.flatMap((s) => s.walls)); const y = top + sets.length * rowH - 4; return <g>
          <line x1={X(mx)} x2={X(budget)} y1={y} y2={y} stroke="var(--c-plum)" strokeWidth={1.5} markerEnd="url(#ar)" markerStart="url(#ar)" />
          <text x={(X(mx) + X(budget)) / 2} y={y - 6} textAnchor="middle" fontSize={15} fill="var(--c-plum)" fontStyle="italic" fontFamily="Newsreader Variable">dư ≥ {vd(budget - mx, 1)} s</text></g>; })()}
        {sets.map((s, r) => {
          const y0 = top + r * rowH, mx = Math.max(...s.walls);
          return (
            <g key={s.k}>
              <text x={0} y={y0 + rowH / 2 + 4} fontSize={12} fill="var(--text)" fontWeight={500}>{s.name}</text>
              {s.walls.map((w, i) => <circle key={i} cx={X(w)} cy={y0 + 10 + jit(i + r * 1000) * (rowH - 20)} r={2.6} fill={DS_COL[s.k]} opacity={0.8} />)}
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
    <div>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label="Histogram n/UB của từng tập">
        {sets.map((s, r) => {
          const c = new Array(bins).fill(0); s.nubs.forEach((v) => c[Math.min(bins - 1, Math.max(0, Math.floor(((v - lo) / (hi - lo)) * bins)))]++);
          const mx = Math.max(...c), base = top + (r + 1) * rowH - 6, m = s.nubs.reduce((a, b) => a + b, 0) / s.nubs.length;
          return (
            <g key={s.k}>
              <text x={0} y={base - 4} fontSize={12} fill="var(--text)" fontWeight={500}>{s.name}</text>
              <line x1={left} x2={W - right} y1={base} y2={base} stroke="var(--line)" />
              {c.map((x, i) => x ? <Tip key={i} content={<span className="num">{vd(lo + i * (hi - lo) / bins, 2)}–{vd(lo + (i + 1) * (hi - lo) / bins, 2)}: {x} instance</span>}>
                <rect x={left + i * bw + 1} y={base - (x / mx) * (rowH - 14)} width={bw - 2} height={(x / mx) * (rowH - 14)} fill={DS_COL[s.k]} /></Tip> : null)}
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
  const col: Record<string, string> = { mini_30: "var(--c-olive)", "dev-200": "var(--c-clay)", "eval-200": "var(--c-indigo)", fresh150: "var(--c-plum)" };
  return (
    <div>
      <ol className="grid grid-cols-2 gap-x-5 gap-y-6 xl:grid-cols-4">
        {v.splits.map((x, i) => (
          <li key={x.name} className="relative flex flex-col pt-2" style={{ borderTop: `3px solid ${col[x.name] ?? "var(--ink)"}` }}>
            <span className="flex items-center justify-between"><span className="flex items-center gap-1 text-[12.5px] font-semibold">{x.name.replace("_", "-")}{x.name === "fresh150" && <Lock className="h-3 w-3" style={{ color: "var(--c-plum)" }} />}</span><span className="num text-[11px] text-subtle">{i + 1}</span></span>
            <span className="numeral mt-2 text-[48px]" style={{ color: col[x.name] ?? "var(--text)" }}>{nOf[x.name] ?? "–"}</span>
            <span className="mt-2 text-[13px] leading-snug text-muted" title={x.role}>{roleShort(x.role)}</span>
          </li>))}
      </ol>
      <p className="mt-4 text-[11.5px] text-muted">Bộ train của ban tổ chức: <span className="num text-fg">{String(v.dataset_facts.train_instances)}</span> instance · vải {String(v.dataset_facts.fabric)} · {String(v.dataset_facts.pieces_per_set)} mảnh/bộ · UB trung vị {String(v.dataset_facts.UB_median)} ({String(v.dataset_facts.UB_range)}).</p>
    </div>
  );
}
