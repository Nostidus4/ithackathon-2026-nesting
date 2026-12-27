import { useEffect } from "react";
import { Printer, X } from "lucide-react";
import { planLabel } from "../planLabel";
import { useApp } from "../store";
import { sizesOf } from "../geometry";
import { markerSvg } from "../exporters";
import { Badge, fmt, fmtInt } from "./ui";
import { PlanTable } from "./PlanDetail";
import { AI_NOTE } from "./AiNote";
import { sizeInk } from "../colors";
import { fitSummary } from "../ux";
import { dong, loadCost, parsePrice } from "../cost";

const MODE = { one_way: "Tất cả 1 chiều", per_set: "Mỗi bộ 1 chiều", free: "Tự do (xoay 180°)" } as const;
const STRIP = 4000;

export function Report() {
  const { input, inputName, plans, selectedId, setReport, settings, edited } = useApp();
  useEffect(() => {
    const k = (e: KeyboardEvent) => {
      if (e.key === "Escape") setReport(false);
    };
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [setReport]);
  const plan = plans.find((p) => p.id === selectedId);
  if (!input || !plan) return null;
  const sizes = sizesOf(input).filter((s) => (input.order[s] || 0) > 0);
  const m = plan.metrics;
  const src = (s: string) => (s === "user" ? "người dùng nhập" : "phần mềm đề xuất");
  const pr = parsePrice(loadCost().price);
  const price = "value" in pr ? pr.value : null;
  const products = sizes.reduce((a, s) => a + (input.order[s] || 0), 0);
  const now = new Date().toLocaleString("vi-VN");
  const rows: [number, string, string, React.ReactNode][] = [
    [1, "Số lượng sơ đồ", "sơ đồ", fmtInt(m.n_markers)],
    [2, "Số bàn trải", "bàn", fmtInt(m.n_spreads)],
    [
      3,
      "Chiều dài từng sơ đồ",
      "m",
      plan.markers.map((k) => `Sơ đồ ${k.marker_id}: ${fmt(k.length_mm / 1000)}`).join(" · "),
    ],
    [4, "Hiệu suất giác sơ đồ", "%", fmt(m.efficiency)],
    [5, "Tổng lượng vải sử dụng", "m", fmt(m.total_fabric_m)],
    [
      6,
      "Định mức bình quân và từng cỡ",
      "m/sản phẩm",
      `Bình quân ${fmt(m.consumption_avg_m, 4)} · ` +
        sizes
          .filter((s) => m.consumption_by_size[s] !== undefined)
          .map((s) => `${s}: ${fmt(m.consumption_by_size[s], 4)}`)
          .join(" · "),
    ],
    [7, "Lượng vải thừa", "m", fmt(m.waste_m)],
    [8, "Thời gian xử lý", "phút", fmt(m.time_min, 2)],
  ];
  return (
    <div className="report-overlay fixed inset-0 z-[60] overflow-auto bg-[#d5d9dd] p-4" data-testid="report">
      <div className="report-toolbar mx-auto mb-3 flex max-w-[210mm] items-center justify-between rounded-lg bg-white px-3 py-2 shadow">
        <span className="text-[13px] text-muted">Bấm In rồi chọn "Lưu dạng PDF" để có file báo cáo.</span>
        <div className="flex gap-2">
          <button className="btn btn-primary" onClick={() => window.print()}>
            <Printer size={14} />
            In / Lưu PDF
          </button>
          <button className="btn" onClick={() => setReport(false)}>
            <X size={14} />
            Đóng
          </button>
        </div>
      </div>
      <div className="report-page mx-auto max-w-[210mm] bg-white p-[12mm] text-[12.5px] shadow">
        <header className="mb-4 border-b-2 border-ink pb-2">
          <div className="flex items-end justify-between gap-4">
            <h1 className="text-[22px] font-bold uppercase leading-tight tracking-wide">Kế hoạch cắt (Cutting Plan)</h1>
            <div className="text-right text-[11px] text-muted">Lập lúc {now}</div>
          </div>
          <table className="mt-2 w-full border-collapse text-[12px]">
            <tbody>
              <tr>
                <td className="w-1/4 border border-line-strong bg-surface2 px-2 py-1 font-semibold">
                  Mã hàng / dữ liệu
                </td>
                <td className="w-1/4 border border-line-strong px-2 py-1">{inputName}</td>
                <td className="w-1/4 border border-line-strong bg-surface2 px-2 py-1 font-semibold">Khổ vải</td>
                <td className="w-1/4 border border-line-strong px-2 py-1 num">{input.W} mm</td>
              </tr>
              <tr>
                <td className="border border-line-strong bg-surface2 px-2 py-1 font-semibold">Chiều hướng giác</td>
                <td className="border border-line-strong px-2 py-1">{MODE[settings.mode]}</td>
                <td className="border border-line-strong bg-surface2 px-2 py-1 font-semibold">Tổng số lượng đặt</td>
                <td className="border border-line-strong px-2 py-1 num">
                  {fmtInt(sizes.reduce((a, s) => a + (input.order[s] || 0), 0))} sản phẩm
                </td>
              </tr>
            </tbody>
          </table>
        </header>
        <section className="mb-4">
          <h2 className="mb-1 text-[14px] font-semibold">
            Phương án: {planLabel(plan, plans)} {plan.recommended && <Badge kind="good">Đề xuất</Badge>}{" "}
            {edited.has(plan.id) && <Badge kind="warn">Đã chỉnh tay</Badge>}{" "}
            {plan.validation.ok ? <Badge kind="good">Hợp lệ</Badge> : <Badge kind="bad">Không hợp lệ</Badge>}
          </h2>
          <p className="text-muted">{plan.description}</p>
        </section>
        <section className="mb-4 avoid-break">
          <h2 className="mb-1 text-[14px] font-semibold">Đơn hàng</h2>
          <div className="overflow-x-auto">
            <table className="tbl">
              <thead>
                <tr>
                  <th>Cỡ</th>
                  {sizes.map((s) => (
                    <th key={s} className="text-right">
                      {s}
                    </th>
                  ))}
                  <th className="text-right">Tổng</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td>Số lượng</td>
                  {sizes.map((s) => (
                    <td key={s} className="num text-right">
                      {fmtInt(input.order[s] || 0)}
                    </td>
                  ))}
                  <td className="num text-right font-semibold">
                    {fmtInt(sizes.reduce((a, s) => a + (input.order[s] || 0), 0))}
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>
        <section className="mb-4 avoid-break">
          <h2 className="mb-1 text-[14px] font-semibold">Bảng chỉ tiêu</h2>
          <table className="tbl">
            <thead>
              <tr>
                <th className="w-8">STT</th>
                <th>Chỉ tiêu</th>
                <th>Đơn vị</th>
                <th>Giá trị</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r[0]}>
                  <td>{r[0]}</td>
                  <td>{r[1]}</td>
                  <td>{r[2]}</td>
                  <td className="num font-semibold">{r[3]}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
        {price != null && (
          <section className="mb-4 avoid-break" data-testid="report-cost">
            <h2 className="mb-1 text-[14px] font-semibold">Chi phí vải</h2>
            <table className="tbl">
              <thead>
                <tr>
                  <th>Khoản</th>
                  <th>Cách tính</th>
                  <th className="text-right">Số tiền</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td>Giá vải</td>
                  <td>người dùng nhập</td>
                  <td className="num text-right">{dong(price)} / m</td>
                </tr>
                <tr>
                  <td>Tiền vải cả đơn</td>
                  <td className="num">{fmt(m.total_fabric_m)} m × giá vải</td>
                  <td className="num text-right font-semibold">{dong(m.total_fabric_m * price)}</td>
                </tr>
                {products > 0 && (
                  <tr>
                    <td>Tiền vải mỗi sản phẩm</td>
                    <td className="num">chia cho {fmtInt(products)} sản phẩm</td>
                    <td className="num text-right">{dong((m.total_fabric_m * price) / products)}</td>
                  </tr>
                )}
                <tr>
                  <td>Tiền phần vải thừa</td>
                  <td className="num">{fmt(m.waste_m)} m × giá vải</td>
                  <td className="num text-right">{dong(m.waste_m * price)}</td>
                </tr>
              </tbody>
            </table>
          </section>
        )}
        <section className="mb-4 avoid-break">
          <h2 className="mb-1 text-[14px] font-semibold">Kế hoạch cắt</h2>
          <PlanTable plan={plan} />
        </section>
        <section className="mb-4 avoid-break">
          <h2 className="mb-1 text-[14px] font-semibold">Sơ đồ và bàn cắt</h2>
          {(() => {
            const f = fitSummary(plan);
            return (
              <>
                <table className="tbl">
                  <thead>
                    <tr>
                      <th>Sơ đồ</th>
                      <th className="text-right">Dài sơ đồ (m)</th>
                      <th className="text-right">Bàn cắt (m)</th>
                      <th className="text-right">Còn dư (m)</th>
                      <th>Kết luận</th>
                    </tr>
                  </thead>
                  <tbody>
                    {plan.markers.map((k) => (
                      <tr key={k.marker_id}>
                        <td>{k.marker_id}</td>
                        <td className="num text-right">{fmt(k.length_mm / 1000)}</td>
                        <td className="num text-right">{f.table == null ? "–" : fmt(f.table / 1000)}</td>
                        <td className="num text-right">
                          {f.table == null || f.kind === "auto" ? "–" : fmt((f.table - k.length_mm) / 1000)}
                        </td>
                        <td>{f.table == null ? "–" : k.length_mm <= f.table + 0.5 ? "Vừa bàn cắt" : "VƯỢT bàn cắt"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                <p className="mt-1 text-[11.5px] text-muted">
                  {f.table == null
                    ? "Chưa có chiều dài bàn cắt."
                    : f.ok
                      ? `Mọi sơ đồ đều vừa bàn cắt ${fmt(f.table / 1000)} m (${f.kind === "user" ? "người dùng nhập" : "phần mềm đề xuất"}), không phải gập vải.`
                      : "Có sơ đồ vượt chiều dài bàn cắt."}
                </p>
              </>
            );
          })()}
        </section>
        <section className="mb-4 avoid-break">
          <h2 className="mb-1 text-[14px] font-semibold">Giá trị giới hạn đã dùng</h2>
          <table className="tbl">
            <thead>
              <tr>
                <th>Giới hạn</th>
                <th>Giá trị</th>
                <th>Nguồn</th>
              </tr>
            </thead>
            <tbody>
              {(
                [
                  ["max_layers", "Số lớp tối đa / bàn trải", "lớp"],
                  ["max_sets", "Số bộ tối đa / sơ đồ", "bộ"],
                  ["max_length", "Chiều dài bàn cắt", "mm"],
                ] as const
              ).map(([k, l, u]) => (
                <tr key={k}>
                  <td>{l}</td>
                  <td className="num">
                    {plan.suggested[k] == null ? "–" : `${fmtInt(plan.suggested[k] as number)} ${u}`}
                  </td>
                  <td>{src(plan.suggested_source[k])}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
        <section>
          <h2 className="mb-1 text-[14px] font-semibold" style={{ breakAfter: "avoid" }}>
            Hình vẽ sơ đồ
          </h2>
          <div className="mb-2 flex gap-3 text-[11px] text-muted">
            {sizes.map((s) => (
              <span key={s}>
                <span className="mr-1 inline-block h-2 w-2" style={{ background: sizeInk(s) }} />
                Cỡ {s}
              </span>
            ))}
            <span>Nhãn: tên chi tiết</span>
          </div>
          {plan.markers.map((mk) => {
            const parts = Math.max(1, Math.ceil(mk.length_mm / STRIP));
            const w = mk.length_mm / parts;
            return (
              <div key={mk.marker_id} className="mb-4 avoid-break">
                <div className="num mb-1 text-[12px]">
                  <b>Sơ đồ {mk.marker_id}</b> ·{" "}
                  {sizes
                    .filter((s) => mk.counts[s])
                    .map((s) => `${s}: ${mk.counts[s]} bộ`)
                    .join(", ")}{" "}
                  · {mk.spreads.join(" + ")} lớp · dài {fmt(mk.length_mm / 1000)} m · hiệu suất {fmt(mk.efficiency)}%
                </div>
                {Array.from({ length: parts }, (_, i) => (
                  <div
                    key={i}
                    className="avoid-break"
                    dangerouslySetInnerHTML={{
                      __html: markerSvg(mk, input.W, {
                        x0: i * w,
                        x1: (i + 1) * w,
                        width: parts > 1 ? "100%" : Math.max(18, (mk.length_mm / STRIP) * 100).toFixed(1) + "%",
                        ruler: true,
                      }),
                    }}
                  />
                ))}
                {parts > 1 && (
                  <div className="text-[10.5px] text-muted">
                    Sơ đồ dài được chia thành {parts} đoạn liên tiếp để dễ đọc.
                  </div>
                )}
              </div>
            );
          })}
        </section>
        <section className="mt-6 avoid-break">
          <div className="grid grid-cols-3 gap-6 text-center text-[12px]">
            {["Người lập", "Trưởng bộ phận cắt", "Duyệt"].map((r) => (
              <div key={r}>
                <div className="font-semibold">{r}</div>
                <div className="mt-12 border-t border-line-strong pt-1 text-muted">(Ký, ghi rõ họ tên)</div>
              </div>
            ))}
          </div>
        </section>
        <footer className="mt-4 border-t border-line pt-2 text-[11px] text-muted">
          <b>Minh bạch AI.</b> {AI_NOTE}
        </footer>
      </div>
    </div>
  );
}
