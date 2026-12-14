import { useMemo, useState } from "react";
import { Bar, BarChart, CartesianGrid, Cell, ComposedChart, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis, LabelList } from "recharts";
import type { Summary } from "../types";
import { Card, Kpi, Note, Seg } from "../components/ui";
import { colorOf, fmt, mean, inScope } from "../data";

const TT = { contentStyle: { background: "var(--card)", border: "1px solid var(--line)", borderRadius: 8 }, cursor: { fill: "var(--hover-bg)" } };
const FACETS: { v: string; l: string; pre: string }[] = [
  { v: "hull", l: "Theo hull", pre: "hull:" }, { v: "size", l: "Theo kích thước lỗ", pre: "size:" }, { v: "loc", l: "Theo vị trí", pre: "loc:" },
  { v: "hs", l: "hull × size", pre: "hull*size:" }, { v: "ls", l: "vị trí × size", pre: "loc*size:" }, { v: "lh", l: "vị trí × hull", pre: "loc*hull:" },
];
const NAMES: Record<string, string> = { in_hull: "trong hull", between_hulls: "giữa các hull", sliver: "sliver", pocket8: "pocket ≥ 8 mm", hole20: "hole ≥ 20 mm",
  edge_y: "mép trên/dưới", left: "mép trái", seam: "đường ghép khối", interior: "vùng trong" };
const nm = (k: string) => k.split(":")[1].split("/").map((x) => NAMES[x] ?? x).join(" · ").replace(/^/, "");

export default function Analysis({ s }: { s: Summary }) {
  const A = s.analysis, L = A.loss;
  const [facet, setFacet] = useState("hull");
  const comp = A.composition;
  const wf = useMemo(() => {
    const f = FACETS.find((x) => x.v === facet)!;
    const ents = Object.entries(L.anatomy_pts ?? {}).filter(([k]) => k.startsWith(f.pre)).sort((a, b) => b[1] - a[1]);
    let cum = 0; const out: any[] = [];
    for (const [k, v] of ents) { out.push({ name: nm(k), base: cum, v, total: false }); cum += v; }
    out.push({ name: "Tổng free", base: 0, v: cum, total: true });
    return out;
  }, [facet, L]);

  return (
    <div className="page">
      <Card title="Cấu thành diện tích dải và tổn thất" sub="Loss anatomy trên 30 nghiệm ACC-2 (mini_30). Nguồn: results/bench/loss_anatomy/tables.{json,txt}.">
        {comp && (
          <>
            <div className="stackbar" role="img" aria-label={`Mảnh ${comp.P}, khe ${comp.clear}, trống ${comp.free}`}>
              <div style={{ width: `${comp.P * 100}%`, background: "var(--c-kas)" }}>mảnh rập {(comp.P * 100).toFixed(1)}%</div>
              <div style={{ width: `${comp.clear * 100}%`, background: "var(--c-sparrow)" }} title="khe cắt 0.5 mm" />
              <div style={{ width: `${comp.free * 100}%`, background: "var(--c-shelf)", color: "var(--text)" }}>trống {(comp.free * 100).toFixed(1)}%</div>
            </div>
            <p className="sub">Khe (vòng kerf 0.5 mm) chiếm {(comp.clear * 100).toFixed(2)}%. Đuôi chưa dùng: {comp.tail_pts.toFixed(2)} điểm n/UB; làm tròn xuống số kit nguyên: {comp.rounding.toFixed(2)} điểm.</p>
          </>
        )}
        <div className="row between">
          <h4>Phân rã phần diện tích trống ({L.anatomy_pts?.["free total"]?.toFixed(2)} điểm n/UB)</h4>
          <Seg label="Chiều phân rã" value={facet} onChange={setFacet} options={FACETS.map((f) => ({ v: f.v, l: f.l }))} />
        </div>
        <div className="chart" style={{ height: 320 }}>
          <ResponsiveContainer>
            <BarChart data={wf} margin={{ top: 18, bottom: 0 }}>
              <CartesianGrid vertical={false} stroke="var(--grid)" />
              <XAxis dataKey="name" interval={0} angle={wf.length > 5 ? -28 : 0} textAnchor={wf.length > 5 ? "end" : "middle"} height={70} stroke="var(--muted)" tick={{ fontSize: 11 }} />
              <YAxis stroke="var(--muted)" unit=" đ" />
              <Tooltip {...TT} formatter={(v: number, n) => (n === "base" ? [null, null] : [v.toFixed(2) + " điểm n/UB", "Đóng góp"]) as any} />
              <Bar isAnimationActive={false} dataKey="base" stackId="a" fill="transparent" legendType="none" />
              <Bar isAnimationActive={false} dataKey="v" stackId="a" radius={[3, 3, 0, 0]}>
                {wf.map((w, i) => <Cell key={i} fill={w.total ? "var(--c-sparrow)" : "var(--c-kas)"} />)}
                <LabelList dataKey="v" position="top" formatter={(v: number) => v.toFixed(2)} fill="var(--text)" fontSize={11} />
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
        <p className="sub">Waterfall: mỗi cột là phần đóng góp vào tổng phần trống (đơn vị: điểm phần trăm n/UB), các cột cộng lại bằng cột tổng.</p>
        {L.excess_rho_pts && <p className="sub">Vùng biên trống hơn vùng trong (điểm mật độ): mép trên/dưới {L.excess_rho_pts.edge_y?.toFixed(2)}, mép trái {L.excess_rho_pts.left?.toFixed(2)}, đường ghép {L.excess_rho_pts.seam?.toFixed(2)}.</p>}
      </Card>

      <div>
        <Card title="Độ nhạy: tăng mật độ thì thêm bao nhiêu kit" sub="Nguồn: results/bench/loss_anatomy/elasticity.txt (DP trên độ rộng khối H3e)">
          <div className="chart" style={{ height: 260 }}>
            <ResponsiveContainer>
              <ComposedChart data={A.elasticity} margin={{ top: 10, right: 16, bottom: 14 }}>
                <CartesianGrid stroke="var(--grid)" />
                <XAxis dataKey="delta" stroke="var(--muted)" unit="%" label={{ value: "giảm độ rộng khối δ", position: "insideBottom", offset: -4, fill: "var(--muted)", fontSize: 11 }} height={42} />
                <YAxis domain={["auto", "auto"]} stroke="var(--muted)" tickFormatter={(v) => v.toFixed(3)} />
                <Tooltip {...TT} formatter={(v: number, n) => [n === "mean_nub" ? v.toFixed(4) : v, n === "mean_nub" ? "n/UB" : n]} />
                <Line isAnimationActive={false} dataKey="mean_nub" name="n/UB" stroke="var(--c-kas)" strokeWidth={2.5} dot={{ r: 4 }} />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
          <table className="tbl"><thead><tr><th>δ %</th><th>Σ n</th><th>n/UB TB</th><th>so với gốc</th></tr></thead>
            <tbody>{A.elasticity.map((e) => <tr key={e.delta}><td>{e.delta}</td><td>{e.sum_n}</td><td>{e.mean_nub.toFixed(4)}</td><td>+{e.pts.toFixed(2)} đ</td></tr>)}</tbody></table>
          <p className="sub">{A.elasticity_head}</p>
        </Card>
      </div>

      <Anytime s={s} />
      <Circles s={s} />
    </div>
  );
}

const GRID = [0.1, 0.2, 0.5, 1, 2, 3, 5, 8, 12, 20, 30, 45, 60, 80, 100];
function Anytime({ s }: { s: Summary }) {
  const [ds, setDs] = useState("mini_30");
  const dset = s.datasets.find((d) => d.key === ds)!;
  const cand = s.methods.filter((m) => m.family === "kas" && m.key !== "base_H3e" && inScope(m.key, ds) && dset.instances.filter((i) => m.results[i]?.commits?.length).length >= 0.5 * dset.instances.length);
  const insts = dset.instances.filter((i) => cand.every((m) => m.results[i]?.commits?.length));
  const data = GRID.map((t) => {
    const row: any = { t };
    for (const m of cand) {
      row[m.key] = mean(insts.map((i) => {
        const r = m.results[i]; const pts = r.commits!; let n = pts[0][1];
        for (const [tt, nn] of pts) if (tt <= t) n = Math.max(n, nn);
        if (pts[0][0] > t) return pts[0][1] / r.ub;   // before the first record: its n (fallback appears at ~0.01 s)
        return n / r.ub;
      }));
    }
    return row;
  });
  return (
    <Card title="Anytime: n/UB trung bình theo thời gian" sub={`Từ các dòng "commit n=…" trong log kas; trung bình trên ${insts.length} instance mà mọi run đang vẽ đều có log.`}
      right={<Seg label="Bộ dữ liệu" value={ds} onChange={setDs} options={s.datasets.filter((d) => d.key !== "circles" || true).map((d) => ({ v: d.key, l: d.label.split(" (")[0] }))} />}>
      {insts.length === 0 ? <Note kind="warn">Chưa có log phù hợp.</Note> : (
        <div className="chart" style={{ height: 320 }}>
          <ResponsiveContainer>
            <LineChart data={data} margin={{ top: 10, right: 20 }}>
              <CartesianGrid stroke="var(--grid)" />
              <XAxis dataKey="t" type="number" scale="log" domain={[0.1, 100]} ticks={[0.1, 1, 10, 100]} stroke="var(--muted)" unit=" s" />
              <YAxis domain={["auto", "auto"]} stroke="var(--muted)" tickFormatter={(v) => v.toFixed(2)} />
              <Tooltip {...TT} formatter={(v: number) => v.toFixed(4)} labelFormatter={(t) => `t = ${t} s`} />
              <Legend verticalAlign="top" />
              {cand.map((m) => <Line isAnimationActive={false} key={m.key} dataKey={m.key} name={m.label} stroke={colorOf(m.key)} strokeWidth={2.2} dot={false} type="stepAfter" strokeDasharray={m.key.includes("base") ? "5 4" : undefined} />)}
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
    </Card>
  );
}

function Circles({ s }: { s: Summary }) {
  const rows = s.analysis.circles;
  const data = rows.map((r) => ({
    name: r.name.replace(/^c/, "c"), kas: r.n / r.ub_area, hex: r.hex_n != null ? r.hex_n / r.ub_area : null, shelf: r.shelf_n != null ? r.shelf_n / r.ub_area : null,
    share: r.circle_share, n: r.n, ub: r.ub_area, hexn: r.hex_n, shelfn: r.shelf_n,
  }));
  const kasM = mean(rows.map((r) => r.n / r.ub_area));
  return (
    <Card title="Benchmark hình tròn (synthetic_circles)" sub={`KAS m9_t100 trên ${rows.length} instance; so với shelf và cận hex-packing (chỉ có cho kit toàn tròn). n/UB tính theo UB diện tích. Nguồn: results/bench/circles.`}>
      <div className="kpis small">
        <Kpi label="n/UB TB (KAS)" value={fmt(kasM)} color="var(--c-kas)" />
        <Kpi label="n/UB TB shelf" value={fmt(mean(rows.filter((r) => r.shelf_n != null).map((r) => r.shelf_n! / r.ub_area)))} color="var(--c-shelf)" />
        <Kpi label="n/UB TB hex" value={fmt(mean(rows.filter((r) => r.hex_n != null).map((r) => r.hex_n! / r.ub_area)))} color="var(--c-hex)" sub={`${rows.filter((r) => r.hex_n != null).length} instance có hex`} />
      </div>
      <div className="chart" style={{ height: 330 }}>
        <ResponsiveContainer>
          <BarChart data={data} margin={{ bottom: 70, top: 10 }}>
            <CartesianGrid vertical={false} stroke="var(--grid)" />
            <XAxis dataKey="name" interval={0} angle={-45} textAnchor="end" height={80} stroke="var(--muted)" tick={{ fontSize: 10 }} />
            <YAxis domain={[0, 1]} stroke="var(--muted)" />
            <Tooltip {...TT} formatter={(v: number, n, p: any) => v == null ? ["–", n] : [`${v.toFixed(3)} (n=${n === "KAS" ? p.payload.n : n === "shelf" ? p.payload.shelfn : p.payload.hexn}/${p.payload.ub})`, n]} labelFormatter={(l, pl) => `${l} · tỉ lệ tròn ${pl?.[0]?.payload?.share ?? "?"}`} />
            <Legend verticalAlign="top" />
            <ReferenceLine y={1} stroke="var(--ok)" strokeDasharray="4 3" />
            <Bar isAnimationActive={false} dataKey="shelf" name="shelf" fill="var(--c-shelf)" />
            <Bar isAnimationActive={false} dataKey="hex" name="hex" fill="var(--c-hex)" />
            <Bar isAnimationActive={false} dataKey="kas" name="KAS" fill="var(--c-kas)" />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <div className="scroll-x">
        <table className="tbl"><thead><tr><th>Instance</th><th>Tỉ lệ tròn</th><th>Regime</th><th>Mảnh/kit</th><th>UB</th><th>KAS n</th><th>n/UB</th><th>shelf n</th><th>hex n</th></tr></thead>
          <tbody>{rows.map((r) => <tr key={r.name}><td><a href={`#/viewer?ds=circles&set=${r.name}`}>{r.name}</a></td><td>{r.circle_share ?? "–"}</td><td>{r.regime ?? "–"}</td><td>{r.pieces_per_kit ?? "–"}</td><td>{r.ub_area}</td><td>{r.n}</td><td>{(r.n / r.ub_area).toFixed(3)}</td><td>{r.shelf_n ?? "–"}</td><td>{r.hex_n ?? "–"}</td></tr>)}</tbody></table>
      </div>
    </Card>
  );
}
