import { Bar, BarChart, CartesianGrid, Cell, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { Summary } from "../types";
import { Card, Kpi, Note } from "../components/ui";
import { colorOf, fmt, methodsFor, stats } from "../data";

export default function Overview({ s }: { s: Summary }) {
  const mini = s.datasets.find((d) => d.key === "mini_30")!.instances;
  const M = Object.fromEntries(s.methods.map((m) => [m.key, m]));
  const kas = stats(M[s.headline.kas], mini), sp = stats(M[s.headline.sparrow], mini);
  const baseKeys = s.headline.baselines.filter((k) => M[k]);
  const baseStats = baseKeys.map((k) => ({ k, st: stats(M[k], mini) }));
  const bestBase = [...baseStats].filter((b) => b.k !== "shelf").sort((a, b) => b.st.meanNUB - a.st.meanNUB)[0];
  const kasKeys = s.methods.filter((m) => m.family === "kas" && m.key !== "base_H3e").map((m) => m.key);
  const kasAll = kasKeys.map((k) => ({ k, st: stats(M[k], Object.keys(M[k].results)) }));
  const invalid = kasAll.reduce((a, x) => a + x.st.invalid, 0);
  const runsTotal = kasAll.reduce((a, x) => a + x.st.count, 0);
  const wallMini = Math.max(...["kas_new_s0", "kas_new_s1", "kas_base_s0", "kas_base_s1", "kas_acc2"].map((k) => stats(M[k], mini).maxWall));
  const dev = s.datasets.find((d) => d.key === "dev_200");
  const devWall = dev ? Math.max(...["kas_dev200_new", "kas_dev200_base"].map((k) => (M[k] ? stats(M[k], dev.instances).maxWall : 0))) : 0;
  const sleepN = s.methods.reduce((a, m) => a + Object.values(m.results).filter((r) => r.sleep_affected).length, 0);
  const nInst = Object.keys(s.instances).length;

  const bars = methodsFor(s, mini, 0.99, "mini_30").filter((m) => !["kas_acc2", "kas_new_s1", "kas_base_s1"].includes(m.key)).map((m) => {
    const st = stats(m, mini);
    return { key: m.key, name: m.label, v: st.meanNUB, invalid: st.invalid };
  });

  return (
    <div className="page">
      <div className="hero">
        <h1>Xếp mảnh rập lên vải 6000 × 1500 mm: nhiều bộ hơn trong 100 giây</h1>
        <p>Cho một tập mảnh rập (đa giác lõm hoặc hình tròn) tạo thành một <i>kit</i>, cần xếp được <b>n</b> kit lặp lại lên tấm vải sao cho khe giữa các mảnh ≥ 1 mm và n lớn nhất.
          Chất lượng đo bằng <b>n / UB</b>, với UB = ⌊diện tích tấm / diện tích một kit⌋ là cận trên theo diện tích.</p>
      </div>

      <div className="kpis">
        <Kpi label="KAS (Rust), mini_30" value={fmt(kas.meanNUB)} color="var(--c-kas)" sub={<>n/UB trung bình · seed 1: {fmt(stats(M["kas_new_s1"], mini).meanNUB)}</>} />
        <Kpi label="sparrow (SOTA), 120 s" value={fmt(sp.meanNUB)} color="var(--c-sparrow)" sub="n/UB trung bình · 2 luồng, 1 seed" />
        <Kpi label={`Baseline tốt nhất: ${M[bestBase.k].label}`} value={fmt(bestBase.st.meanNUB)} color="var(--c-b)" sub={<>Shelf mốc sàn: {fmt(baseStats.find((b) => b.k === "shelf")?.st.meanNUB ?? NaN)}</>} />
        <Kpi label="Nghiệm không hợp lệ (KAS)" value={`${invalid} / ${runsTotal}`} sub="theo validator Rust của kas; số lượt instance-run" />
        <Kpi label="Wall tối đa (KAS, mini_30)" value={`${fmt(wallMini, 1)} s`} sub={<>ngân sách --time 100 · dev-200: {fmt(devWall, 1)} s · wall lấy từ đồng hồ của solver (log){sleepN ? `; ${sleepN} lượt dev-200 có wall ngoài bị sai lệch do macOS ngủ` : ""}</>} />
        <Kpi label="Số instance (duy nhất)" value={String(nInst)} sub={s.datasets.map((d) => `${d.label.split(" ")[0]} ${d.instances.length}`).join(" · ")} />
      </div>

      <div className="grid2">
        <Card title="n/UB trung bình trên mini_30" sub="30 instance train; cột xanh là KAS">
          <div className="chart" style={{ height: 330 }}>
            <ResponsiveContainer>
              <BarChart data={bars} layout="vertical" margin={{ left: 8, right: 56 }}>
                <CartesianGrid horizontal={false} stroke="var(--grid)" />
                <XAxis type="number" domain={[0, 1]} stroke="var(--muted)" tickFormatter={(v) => v.toFixed(1)} />
                <YAxis type="category" dataKey="name" width={170} stroke="var(--muted)" tick={{ fontSize: 12 }} />
                <Tooltip cursor={{ fill: "var(--hover-bg)" }} formatter={(v: number) => v.toFixed(4)} contentStyle={{ background: "var(--card)", border: "1px solid var(--line)" }} />
                <Bar isAnimationActive={false} dataKey="v" name="n/UB" radius={[0, 4, 4, 0]}>
                  {bars.map((b) => <Cell key={b.key} fill={colorOf(b.key)} />)}
                  <LabelList dataKey="v" position="right" formatter={(v: number) => v.toFixed(3)} fill="var(--text)" fontSize={12} />
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
        <Card title="KAS hoạt động thế nào" sub="Kit-Aware Sparrow">
          <ol className="steps">
            <li><b>Khai thác tính lặp.</b> n kit giống hệt nhau, nên bố cục tốt xấp xỉ là chuỗi các khối nhỏ (1–4 kit) ghép nối tiếp theo chiều dài tấm vải.</li>
            <li><b>Nén từng khối</b> bằng sparrow (tối thiểu hóa chồng lấn + GLS) cho vài độ rộng khác nhau.</li>
            <li><b>Ghép bằng quy hoạch động</b> theo chiều dài 6000 mm: chọn dãy khối cho n lớn nhất; phần đuôi quyết định số kit.</li>
            <li><b>Anytime, một tiến trình Rust.</b> Nghiệm dự phòng hợp lệ có ngay (&lt; 1 s), nghiệm tốt nhất được ghi nguyên tử và validator chạy trước khi xuất.</li>
          </ol>
          <Note kind="warn">Lưu ý công bằng: sparrow chạy 2 luồng, 120 s, 1 seed (máy tải biến động); kas chạy 8 luồng với --time 100. So sánh <b>chưa cùng ngân sách tính toán</b> nên 0.803 là cận dưới của sparrow.</Note>
        </Card>
      </div>
      <Note>Số liệu sơ bộ, còn cập nhật (dev-200 đang chạy: {dev?.instances.length ?? 0} instance đã có kết quả). Dữ liệu chỉ lấy từ file kết quả trong <code>results/bench</code>.{s.compare_present && " Thư mục compare/ đã xuất hiện nhưng chưa có định dạng để đưa vào."}</Note>
    </div>
  );
}
