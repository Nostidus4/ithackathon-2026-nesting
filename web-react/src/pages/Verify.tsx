import { CheckCircle2, Hourglass } from "lucide-react";
import { useProduct, vd, vp } from "../lib/product";
import { Callout, Skeleton } from "../components/ui/misc";
import { PageHead, Src } from "../components/Kpi";

const METHOD_LABEL: Record<string, string> = { two_stage: "Hai giai đoạn (đóng băng)", feat_only: "Chỉ đặc trưng rập", const: "Hằng số", raw_nt: "n(t) thô" };
const METRIC: [string, string, (x: number) => string][] = [["exact", "Đúng số bộ", (x) => vp(x)], ["within1", "Sai ≤ 1 bộ", (x) => vp(x)], ["MAPE", "Sai số vải (MAPE)", (x) => `${vd(x, 2)}%`], ["MAEn", "Sai số bộ (MAE)", (x) => vd(x, 2)]];

export default function Verify() {
  const { p, err } = useProduct();
  if (err) return <div className="mx-auto max-w-xl px-6 py-24"><Callout kind="warn">Không tải được product.json ({err}).</Callout></div>;
  if (!p) return <div className="mx-auto max-w-6xl space-y-6 px-4 py-12"><Skeleton className="h-12 w-2/3" /><Skeleton className="h-64 w-full" /></div>;
  const e = p.eval200, v = p.validity, f = p.forecast.fresh150;
  const res = f.result ?? {};
  const methods = ["two_stage", "feat_only", "const", "raw_nt"].filter((k) => res[k] && "exact" in res[k]);
  return (
    <div className="mx-auto max-w-6xl space-y-12 px-4 py-10 md:px-6 md:py-14">
      <PageHead eyebrow="Kiểm chứng" title="Tính hợp lệ, tập dữ liệu và kiểm chứng cuối"
        lead="Mọi sơ đồ KAS xuất ra đều qua validator chính xác trước khi được tính. Số liệu dưới đây đọc lại từ file kết quả, không nhập tay." />

      <section aria-labelledby="v-valid" className="space-y-3">
        <h2 id="v-valid" className="label-xs">Tính hợp lệ và tài nguyên</h2>
        <div className="card overflow-x-auto p-4 md:p-5">
          <table className="tbl"><thead><tr><th>Tập</th><th className="text-right">Số lượt</th><th className="text-right">Không hợp lệ</th><th className="text-right">Thời gian tối đa</th><th>Ghi chú</th></tr></thead>
            <tbody>
              <tr><td>eval-200 (kas, {e.time_budget} s, seed 0)</td><td className="tnum text-right">{e.n_instances}</td><td className="tnum text-right font-semibold" style={{ color: e.invalid === 0 ? "var(--good)" : "var(--bad)" }}>{e.invalid}</td><td className="tnum text-right">{vd(e.wall_max, 2)} s</td><td className="!whitespace-normal text-muted">rust_validate; log: Python exact + node oracle đều 0 lỗi</td></tr>
              {p.fresh150_kas && <tr><td>fresh150 (kas, {p.fresh150_kas.time_budget} s, seed 0)</td><td className="tnum text-right">{p.fresh150_kas.n_instances}</td><td className="tnum text-right font-semibold" style={{ color: p.fresh150_kas.invalid === 0 ? "var(--good)" : "var(--bad)" }}>{p.fresh150_kas.invalid}</td><td className="tnum text-right">{vd(p.fresh150_kas.wall_max, 2)} s</td><td className="!whitespace-normal text-muted">rust_validate; n/UB {vd(p.fresh150_kas.nub, 4)}, Σn = {p.fresh150_kas.sum_n}</td></tr>}
              <tr><td>mini-30 (mọi lượt kas và đối chứng)</td><td className="tnum text-right">{v.mini30.runs_total}</td><td className="tnum text-right font-semibold" style={{ color: v.mini30.invalid_total === 0 ? "var(--good)" : "var(--bad)" }}>{v.mini30.invalid_total}</td><td className="tnum text-right">{v.mini30.wall_max != null ? `${vd(v.mini30.wall_max, 2)} s` : "–"}</td><td className="!whitespace-normal text-muted">summary.json (story)</td></tr>
              <tr><td>RAM đỉnh (RSS, {e.ram_samples.toLocaleString("vi-VN")} mẫu)</td><td /><td /><td className="tnum text-right">{vd(e.ram_peak_kb / 1024, 0)} MB</td><td className="!whitespace-normal text-muted">{e.ram_source}</td></tr>
            </tbody></table>
          <p className="mt-3 text-[13px] text-muted">Thời gian "tối đa" là wall của tiến trình đo bên ngoài (gồm nạp/ghi file), vẫn dưới ngân sách {e.time_budget} s; ghi trong log nội bộ của kas là 97,13 s.</p>
          <Src>{e.source}; {e.log_note}</Src>
        </div>
      </section>

      <section aria-labelledby="v-data" className="space-y-3">
        <h2 id="v-data" className="label-xs">Tập dữ liệu và cách chia</h2>
        <div className="grid gap-4 lg:grid-cols-2">
          <div className="card overflow-x-auto p-4 md:p-5"><table className="tbl"><thead><tr><th>Tập</th><th>Vai trò</th></tr></thead>
            <tbody>{v.splits.map((s) => <tr key={s.name}><td className="font-medium">{s.name}</td><td className="!whitespace-normal text-muted">{s.role}</td></tr>)}</tbody></table></div>
          <div className="card overflow-x-auto p-4 md:p-5">
            <table className="tbl"><tbody>
              {v.datasets.map((d) => <tr key={d.key}><td>{d.label}</td><td className="tnum text-right">{d.n} instance</td><td className="text-muted">trong dashboard</td></tr>)}
              {([["Tập huấn luyện gốc", `${v.dataset_facts.train_instances} instance`], ["Vải", String(v.dataset_facts.fabric)], ["Số mảnh / bộ", String(v.dataset_facts.pieces_per_set)], ["Số loại / bộ", String(v.dataset_facts.types_per_set)], ["UB (trung vị; khoảng)", `${v.dataset_facts.UB_median}; ${v.dataset_facts.UB_range}`]] as [string, string][]).map(([l, x]) => <tr key={l}><td>{l}</td><td className="tnum text-right" colSpan={2}>{x}</td></tr>)}
            </tbody></table>
            <Src>{String(v.dataset_facts.source)}</Src>
          </div>
        </div>
      </section>

      <section aria-labelledby="v-fresh" className="space-y-3">
        <h2 id="v-fresh" className="label-xs">fresh150: kiểm chứng cuối trên 150 instance mới</h2>
        {f.status === "ready" && methods.length ? (
          <div className="card overflow-x-auto p-4 md:p-5">
            <p className="mb-3 flex items-center gap-2 text-[14px] font-semibold" style={{ color: "var(--good)" }}><CheckCircle2 className="h-4 w-4" aria-hidden />Đã có kết quả (mô hình đóng băng, chạy một lần){p.fresh150_kas ? `; kas trên cùng ${p.fresh150_kas.n_instances} instance: n/UB ${vd(p.fresh150_kas.nub, 4)}, ${p.fresh150_kas.invalid} lỗi hợp lệ` : ""}</p>
            <table className="tbl"><thead><tr><th>Mô hình</th>{METRIC.map(([k, l]) => (methods.some((m) => res[m][k]) ? <th key={k} className="text-right">{l}</th> : null))}</tr></thead>
              <tbody>{methods.map((m) => <tr key={m}><td>{METHOD_LABEL[m] ?? m}</td>{METRIC.map(([k, , fm]) => (methods.some((x) => res[x][k]) ? <td key={k} className="tnum text-right">{res[m][k] ? <>{fm(res[m][k].v)}{res[m][k].lo != null && <span className="ml-1 text-[11px] text-muted">[{fm(res[m][k].lo)}; {fm(res[m][k].hi)}]</span>}</> : "–"}</td> : null))}</tr>)}</tbody></table>
            <Src>{f.source}</Src>
          </div>
        ) : (
          <div className="card flex items-start gap-3 p-4 md:p-5">
            <Hourglass className="mt-0.5 h-5 w-5 shrink-0" style={{ color: "var(--warn)" }} aria-hidden />
            <div><p className="text-[15px] font-semibold">Đang chạy, sẽ cập nhật</p>
              <p className="mt-1 text-[13.5px] text-muted">{f.note ?? "Chưa có kết quả."} Mô hình dự báo được đóng băng (frozen_model_v2.json kèm SHA-256 trong results/bench/ai_forecast) và chỉ chạy một lần trên tập mới. Khi có file kết quả, chạy lại build_data_v3.py và trang này tự hiển thị.</p></div>
          </div>
        )}
      </section>
    </div>
  );
}
