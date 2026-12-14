import { useMemo, useState } from "react";
import { Bar, BarChart, CartesianGrid, Cell, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { Method, Summary } from "../types";
import { Card, Field, Kpi, Note, Seg } from "../components/ui";
import { colorOf, fmt, methodsFor, stats, mean } from "../data";
import { go } from "../route";

export default function Compare({ s, q }: { s: Summary; q: URLSearchParams }) {
  const [ds, setDs] = useState(q.get("ds") ?? "mini_30");
  const dset = s.datasets.find((d) => d.key === ds) ?? s.datasets[0];
  const insts = dset.instances;
  const avail = useMemo(() => methodsFor(s, insts, 0.3, ds), [s, insts, ds]);
  const pick = (want: string, fb: number) => (avail.find((m) => m.key === want) ?? avail[Math.min(fb, avail.length - 1)])?.key;
  const defA = ds === "dev_200" ? "kas_dev200_new" : ds === "circles" ? "kas_circles" : ds === "q0" ? "kas_q0" : "kas_new_s0";
  const defB = ds === "dev_200" ? "kas_dev200_base" : ds === "circles" ? "circ_hex" : ds === "q0" ? "kas_q0" : "sparrow_a120";
  const [ka, setKa] = useState<string | null>(null);
  const [kb, setKb] = useState<string | null>(null);
  const A = avail.find((m) => m.key === (ka && avail.some((m) => m.key === ka) ? ka : pick(defA, 0)))!;
  const B = avail.find((m) => m.key === (kb && avail.some((m) => m.key === kb) ? kb : pick(defB, 1)))!;

  const bars = avail.map((m) => { const st = stats(m, insts); return { key: m.key, name: m.label, v: st.meanNUB, cnt: st.count, invalid: st.invalid, wall: st.maxWall }; });
  const common = insts.filter((i) => A?.results[i] && B?.results[i]);
  const diffs = common.map((i) => A.results[i].n - B.results[i].n);
  const win = diffs.filter((d) => d > 0).length, tie = diffs.filter((d) => d === 0).length, loss = diffs.filter((d) => d < 0).length;
  const rows = [...common].sort((a, b) => s.instances[a].UB - s.instances[b].UB);

  return (
    <div className="page">
      <div className="toolbar">
        <Seg label="Bộ dữ liệu" value={ds} onChange={(v) => { setDs(v); setKa(null); setKb(null); }}
          options={s.datasets.map((d) => ({ v: d.key, l: `${d.label.split(" (")[0]} · ${d.instances.length}` }))} />
        <span className="sub">{dset.label}</span>
      </div>

      <Card title="n/UB trung bình theo phương pháp" sub={`Chỉ tính các instance của bộ "${dset.label}" mà phương pháp đã có kết quả (số instance ghi trong ngoặc).`}>
        <div className="chart" style={{ height: Math.max(220, 36 * bars.length + 40) }}>
          <ResponsiveContainer>
            <BarChart data={bars} layout="vertical" margin={{ left: 8, right: 90 }}>
              <CartesianGrid horizontal={false} stroke="var(--grid)" />
              <XAxis type="number" domain={[0, 1]} stroke="var(--muted)" tickFormatter={(v) => v.toFixed(1)} />
              <YAxis type="category" dataKey="name" width={190} stroke="var(--muted)" tick={{ fontSize: 12 }} />
              <Tooltip cursor={{ fill: "var(--hover-bg)" }} contentStyle={{ background: "var(--card)", border: "1px solid var(--line)" }}
                formatter={(v: number, _n, p: any) => [`${v.toFixed(4)} (${p.payload.cnt} instance, ${p.payload.invalid} không hợp lệ, wall max ${p.payload.wall.toFixed(1)} s)`, "n/UB"]} />
              <Bar isAnimationActive={false} dataKey="v" radius={[0, 4, 4, 0]}>
                {bars.map((b) => <Cell key={b.key} fill={colorOf(b.key)} />)}
                <LabelList dataKey="v" position="right" fill="var(--text)" fontSize={12} content={(p: any) => (
                  <text x={p.x + p.width + 6} y={p.y + p.height / 2 + 4} fontSize={12} fill="var(--text)">{(+p.value).toFixed(3)} ({bars[p.index].cnt})</text>)} />
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </Card>

      <Card title="So sánh cặp theo từng instance" right={
        <div className="row">
          <Field label="Phương pháp A"><MethodSelect methods={avail} value={A?.key} onChange={setKa} /></Field>
          <Field label="Phương pháp B"><MethodSelect methods={avail} value={B?.key} onChange={setKb} /></Field>
        </div>}>
        {A && B && common.length > 0 ? (
          <>
            <div className="kpis small">
              <Kpi label={`A thắng (n lớn hơn)`} value={`${win}`} color="var(--ok)" sub={`/ ${common.length} instance chung`} />
              <Kpi label="Hòa" value={`${tie}`} color="var(--muted)" />
              <Kpi label="A thua" value={`${loss}`} color="var(--bad)" />
              <Kpi label="Chênh lệch n trung bình (A − B)" value={(mean(diffs) >= 0 ? "+" : "") + fmt(mean(diffs), 2)} sub="số kit / instance" />
              <Kpi label="n/UB: A / B" value={`${fmt(mean(common.map((i) => A.results[i].n / A.results[i].ub)))} / ${fmt(mean(common.map((i) => B.results[i].n / B.results[i].ub)))}`} />
            </div>
            <Dumbbell s={s} rows={rows} A={A} B={B} ds={ds} />
          </>
        ) : <Note kind="warn">Hai phương pháp này chưa có instance chung trong bộ dữ liệu đang chọn.</Note>}
        {A?.key === "sparrow_a120" || B?.key === "sparrow_a120" ? <Note kind="warn">sparrow và kas chưa cùng ngân sách tính toán (xem trang Tổng quan).</Note> : null}
      </Card>
    </div>
  );
}

function MethodSelect({ methods, value, onChange }: { methods: Method[]; value: string; onChange: (k: string) => void }) {
  return <select value={value} onChange={(e) => onChange(e.target.value)}>{methods.map((m) => <option key={m.key} value={m.key}>{m.label}</option>)}</select>;
}

function Dumbbell({ s, rows, A, B, ds }: { s: Summary; rows: string[]; A: Method; B: Method; ds: string }) {
  const rh = 20, top = 34, left = 112, W = 960, right = 24;
  const H = top + rows.length * rh + 28;
  const maxv = Math.max(1, ...rows.flatMap((i) => [A.results[i].n / A.results[i].ub, B.results[i].n / B.results[i].ub]));
  const lo = Math.min(0.5, ...rows.flatMap((i) => [A.results[i].n / A.results[i].ub, B.results[i].n / B.results[i].ub])) - 0.02;
  const x0 = Math.max(0, Math.floor(lo * 20) / 20);
  const X = (v: number) => left + ((v - x0) / (maxv - x0)) * (W - left - right);
  const ticks: number[] = []; for (let t = x0; t <= maxv + 1e-9; t += 0.05) ticks.push(+t.toFixed(2));
  return (
    <>
    <div className="scroll-y" tabIndex={0} aria-label="Biểu đồ dumbbell theo instance">
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label={`n/UB từng instance: ${A.label} và ${B.label}`}>
        {ticks.map((t) => (
          <g key={t}><line x1={X(t)} x2={X(t)} y1={top - 8} y2={H - 24} stroke="var(--grid)" />
            <text x={X(t)} y={top - 14} textAnchor="middle" fontSize={11} fill="var(--muted)">{t.toFixed(2)}</text></g>
        ))}
        <line x1={X(1)} x2={X(1)} y1={top - 8} y2={H - 24} stroke="var(--ok)" strokeDasharray="4 3" />
        <text x={X(1)} y={H - 8} textAnchor="middle" fontSize={11} fill="var(--ok)">UB = 1.0</text>
        {rows.map((i, r) => {
          const a = A.results[i].n / A.results[i].ub, b = B.results[i].n / B.results[i].ub, y = top + r * rh + rh / 2;
          const col = a > b ? "var(--ok)" : a < b ? "var(--bad)" : "var(--muted)";
          return (
            <g key={i}>
              <a href={`#/viewer?ds=${ds}&set=${i}&a=${A.key}&b=${B.key}`} onClick={() => go("viewer", { ds, set: i, a: A.key, b: B.key })}>
                <text x={left - 8} y={y + 4} textAnchor="end" fontSize={11} fill="var(--text)">{i.replace("set_000", "#")} · UB {s.instances[i].UB}</text>
              </a>
              <line x1={X(a)} x2={X(b)} y1={y} y2={y} stroke={col} strokeWidth={2.5} opacity={0.7} />
              <circle cx={X(b)} cy={y} r={5} fill={colorOf(B.key)} stroke="var(--card)" strokeWidth={1.5}><title>{`${B.label}: n=${B.results[i].n} (${b.toFixed(3)})`}</title></circle>
              <circle cx={X(a)} cy={y} r={5.5} fill={colorOf(A.key)} stroke="var(--text)" strokeWidth={1}><title>{`${A.label}: n=${A.results[i].n} (${a.toFixed(3)})`}</title></circle>
            </g>
          );
        })}
      </svg>
    </div>
      <div className="legend"><span><i style={{ background: colorOf(A.key), outline: "1px solid var(--text)" }} />A: {A.label}</span><span><i style={{ background: colorOf(B.key) }} />B: {B.label}</span>
        <span className="sub">Đường nối: xanh = A hơn, đỏ = A kém, xám = hòa. Nhấn nhãn instance để mở trình xem bố cục. Sắp theo UB.</span></div>
    </>
  );
}
