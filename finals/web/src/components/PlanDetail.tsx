import { useMemo, useState } from "react";
import { Check, Download, FileText, Loader2, Pencil, X } from "lucide-react";
import { useApp } from "../store";
import type { MarkerT, Plan } from "../types";
import { sizesOf } from "../geometry";
import { produced, sum } from "../metrics";
import { download, markerDxf, markerSvg, planCsv, resultJson, safeName } from "../exporters";
import { MarkerViewer } from "./MarkerViewer";
import { Badge, Seg, SizeSwatch, fmt, fmtInt } from "./ui";
import { LimitsPanel, SpreadFlow } from "./Answer";
import { fits, tableOf } from "../ux";
import { planLabel } from "../planLabel";
import { lazy, Suspense } from "react";
const EditorModal = lazy(() => import("./EditorModal"));
const SavedVersions = lazy(() => import("./SavedVersions"));
if (typeof window !== "undefined")
  window.setTimeout(() => {
    void import("./EditorModal");
  }, 2500); // warm the chunk once the page is idle

/** The eight required indicators, always visible in the plan result. */
export function EightIndicators({ plan }: { plan: Plan }) {
  return (
    <section aria-labelledby="eight-h" className="space-y-2" data-testid="eight">
      <h3 id="eight-h" className="text-[15px] font-semibold">
        Tám chỉ tiêu của phương án
      </h3>
      <MetricsGrid plan={plan} testid="eight-metrics" />
    </section>
  );
}

export function MetricsGrid({ plan, testid = "metrics" }: { plan: Plan; testid?: string }) {
  const { input } = useApp();
  const m = plan.metrics;
  const sizes = input ? sizesOf(input).filter((s) => m.consumption_by_size[s] !== undefined) : [];
  const T = ({ n, title, unit, children }: { n: number; title: string; unit: string; children: React.ReactNode }) => (
    <div className="bg-white px-3.5 py-3 avoid-break">
      <div className="flex items-baseline justify-between gap-2">
        <span className="text-[12px] font-medium text-muted">
          <span className="mr-1 text-accent">{n}.</span>
          {title}
        </span>
        <span className="shrink-0 text-[11.5px] text-muted">{unit}</span>
      </div>
      <div className="mt-1">{children}</div>
    </div>
  );
  const big = "text-[22px] font-semibold leading-tight num";
  return (
    <div
      className="grid grid-cols-2 gap-px overflow-hidden rounded-xl border border-line bg-line xl:grid-cols-4"
      data-testid={testid}
    >
      <T n={1} title="Số lượng sơ đồ" unit="sơ đồ">
        <div className={big}>{fmtInt(m.n_markers)}</div>
      </T>
      <T n={2} title="Số bàn trải" unit="bàn">
        <div className={big}>{fmtInt(m.n_spreads)}</div>
      </T>
      <T n={3} title="Chiều dài từng sơ đồ" unit="m">
        <div className="num flex flex-wrap gap-x-3 text-[13px] leading-snug">
          {plan.markers.map((k) => (
            <span key={k.marker_id}>
              <span className="text-muted">SĐ{k.marker_id}</span> <b>{fmt(k.length_mm / 1000)}</b>
            </span>
          ))}
        </div>
      </T>
      <T n={4} title="Hiệu suất giác sơ đồ" unit="%">
        <div className={big}>{fmt(m.efficiency)}</div>
        <div className="num mt-0.5 flex flex-wrap gap-x-3 text-[12.5px] leading-snug">
          {plan.markers.map((k) => (
            <span key={k.marker_id}>
              <span className="text-muted">SĐ{k.marker_id}</span> <b>{fmt(k.efficiency)}</b>
            </span>
          ))}
        </div>
      </T>
      <T n={5} title="Tổng lượng vải sử dụng" unit="m">
        <div className={big}>{fmt(m.total_fabric_m)}</div>
      </T>
      <T n={6} title="Định mức bình quân và từng cỡ" unit="m/sản phẩm">
        <div className={big}>{fmt(m.consumption_avg_m, 4)}</div>
        <div className="num mt-0.5 flex flex-wrap gap-x-3 text-[12.5px]">
          {sizes.map((s) => (
            <span key={s}>
              <span className="text-muted">{s}</span> <b>{fmt(m.consumption_by_size[s], 4)}</b>
            </span>
          ))}
        </div>
      </T>
      <T n={7} title="Lượng vải thừa" unit="m">
        <div className={big}>{fmt(m.waste_m)}</div>
      </T>
      <T n={8} title="Thời gian xử lý" unit="phút">
        <div className={big}>{fmt(m.time_min, 2)}</div>
      </T>
    </div>
  );
}

export function PlanTable({ plan }: { plan: Plan }) {
  const { input } = useApp();
  if (!input) return null;
  const sizes = sizesOf(input);
  const pr = produced(plan.markers, sizes);
  const mark = (s: string) => {
    const d = pr[s] - (input.order[s] || 0);
    return d === 0 ? (
      <span className="inline-flex items-center gap-1 text-good">
        <Check size={14} />
        Đủ
      </span>
    ) : (
      <span className="inline-flex items-center gap-1 text-bad">
        <X size={14} />
        {d < 0 ? "Thiếu" : "Thừa"} {fmtInt(Math.abs(d))}
      </span>
    );
  };
  return (
    <div className="overflow-x-auto">
      <table className="tbl" data-testid="plan-table">
        <thead>
          <tr>
            <th>Sơ đồ</th>
            {sizes.map((s) => (
              <th key={s} className="text-right">
                Số bộ {s}
              </th>
            ))}
            <th className="text-right">Số bàn trải</th>
            <th>Số lớp từng bàn</th>
            <th className="text-right">Tổng lớp</th>
            <th className="text-right">Dài (m)</th>
            <th className="text-right">Hiệu suất (%)</th>
          </tr>
        </thead>
        <tbody>
          {plan.markers.map((m) => (
            <tr key={m.marker_id}>
              <td className="font-semibold">{m.marker_id}</td>
              {sizes.map((s) => (
                <td key={s} className="num text-right">
                  {m.counts[s] || 0}
                </td>
              ))}
              <td className="num text-right">{m.spreads.length}</td>
              <td className="num">{m.spreads.join(" + ")}</td>
              <td className="num text-right">{sum(m.spreads)}</td>
              <td className="num text-right">{fmt(m.length_mm / 1000)}</td>
              <td className="num text-right">{fmt(m.efficiency)}</td>
            </tr>
          ))}
          <tr className="bg-surface2 font-medium">
            <td colSpan={1}>Sản xuất (bộ x lớp)</td>
            {sizes.map((s) => (
              <td key={s} className="num text-right">
                {fmtInt(pr[s])}
              </td>
            ))}
            <td colSpan={5} />
          </tr>
          <tr className="bg-surface2">
            <td>Đơn hàng</td>
            {sizes.map((s) => (
              <td key={s} className="num text-right">
                {fmtInt(input.order[s] || 0)}
              </td>
            ))}
            <td colSpan={5} />
          </tr>
          <tr className="bg-surface2 font-semibold" data-testid="check-row">
            <td>Kiểm tra</td>
            {sizes.map((s) => (
              <td key={s} className="text-right">
                {mark(s)}
              </td>
            ))}
            <td colSpan={5} />
          </tr>
        </tbody>
      </table>
    </div>
  );
}

function MarkerCard({ plan, idx, onEdit }: { plan: Plan; idx: number; onEdit: () => void }) {
  const { input, settings } = useApp();
  const m: MarkerT = plan.markers[idx];
  const tb = tableOf(plan);
  const [colorBy, setColorBy] = useState<"size" | "set">("size");
  const [labels, setLabels] = useState(true);
  if (!input) return null;
  const sizes = sizesOf(input).filter((s) => (m.counts[s] || 0) > 0);
  const base = safeName(`${plan.id}_somo${m.marker_id}`);
  return (
    <div className="card avoid-break" data-testid="marker-card">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 border-b border-line px-3 py-2">
        <div className="text-[14px] font-semibold">Sơ đồ {m.marker_id}</div>
        <div className="text-[13px] text-muted">
          {sizes.map((s) => (
            <span key={s} className="mr-2">
              <SizeSwatch size={s} />
              {s}: <b className="text-fg">{m.counts[s]}</b> bộ
            </span>
          ))}
        </div>
        <div className="num text-[13px] text-muted">
          Dài <b className="text-fg">{fmt(m.length_mm / 1000)} m</b> · Hiệu suất{" "}
          <b className="text-fg">{fmt(m.efficiency)}%</b> · {m.placements.length} chi tiết · {m.spreads.join(" + ")} lớp
        </div>
        {tb.mm != null &&
          (fits(m, tb.mm) ? (
            <Badge kind="good">
              <Check size={12} />
              {tb.kind === "user" ? `Vừa bàn cắt, dư ${fmt((tb.mm - m.length_mm) / 1000)} m` : "Vừa bàn đề xuất"}
            </Badge>
          ) : (
            <Badge kind="bad">
              <X size={12} />
              Vượt bàn cắt {fmt((m.length_mm - tb.mm) / 1000)} m
            </Badge>
          ))}
        <div className="no-print flex w-full flex-wrap items-center justify-between gap-x-3 gap-y-1.5">
          <div className="flex flex-wrap items-center gap-1.5">
            <Seg
              size="sm"
              value={colorBy}
              options={[
                { v: "size", label: "Màu theo cỡ" },
                { v: "set", label: "Màu theo bộ" },
              ]}
              onChange={setColorBy}
            />
            <button
              className={"btn btn-sm " + (labels ? "btn-on" : "")}
              aria-pressed={labels}
              onClick={() => setLabels(!labels)}
            >
              Nhãn
            </button>
          </div>
          <div className="flex flex-wrap items-center gap-1.5">
            <button
              className="btn btn-sm"
              onClick={() => download(base + ".svg", markerSvg(m, input.W, { colorBy }), "image/svg+xml")}
            >
              <Download size={13} />
              SVG
            </button>
            <button
              className="btn btn-sm"
              onClick={() => download(base + ".dxf", markerDxf(m, input.W), "application/dxf")}
            >
              <Download size={13} />
              DXF
            </button>
            <button
              className="btn btn-sm btn-primary"
              onClick={onEdit}
              title="Di chuyển, khóa chi tiết, rồi để phần mềm giác lại phần còn lại"
              data-testid="edit-marker"
            >
              <Pencil size={13} />
              Chỉnh sơ đồ
            </button>
          </div>
        </div>
      </div>
      <MarkerViewer
        className="h-[300px]"
        placements={m.placements}
        W={input.W}
        length={m.length_mm}
        colorBy={colorBy}
        labels={labels}
        compact
        limitLength={tb.mm}
        limitKind={tb.kind}
        fitKey={plan.id + m.marker_id + m.length_mm.toFixed(0)}
      />
      <div className="px-3 py-1 text-[11.5px] text-muted">
        Mũi tên trong chi tiết: hướng 0° (sang phải) hoặc 180° (sang trái). Mỗi cỡ một màu, tên cỡ đứng đầu nhãn. Chế
        độ: {settings.mode === "one_way" ? "tất cả 1 chiều" : settings.mode === "per_set" ? "mỗi bộ 1 chiều" : "tự do"}.
      </div>
    </div>
  );
}

export function PlanDetail({ plan }: { plan: Plan }) {
  const { input, edited, originals, setEdit, validating, revalidate, validateError, setReport, inputName, plans } =
    useApp();
  const [view, setView] = useState("Sơ đồ");
  const [editIdx, setEditIdx] = useState<number | null>(null);
  const isEdited = edited.has(plan.id);
  const busy = validating.has(plan.id);
  const v = plan.validation;
  const orig = useMemo(() => originals.find((p) => p.id === plan.id), [originals, plan.id]);
  if (!input) return null;
  const base = safeName(`${inputName}_${plan.id}`);
  return (
    <div className="space-y-4" data-testid="plan-detail">
      <div className="flex flex-wrap items-center gap-2">
        <h2 className="text-[17px] font-semibold">{planLabel(plan, plans)}</h2>
        {plan.recommended && <Badge kind="good">Đề xuất</Badge>}
        {isEdited && <Badge kind="warn">Đã chỉnh tay</Badge>}
        {busy ? (
          <Badge kind="neutral">
            <Loader2 size={12} className="animate-spin" /> Đang kiểm tra
          </Badge>
        ) : v.ok ? (
          <Badge kind="good">
            <Check size={12} /> Hợp lệ
          </Badge>
        ) : (
          <Badge kind="bad">
            <X size={12} /> Không hợp lệ ({v.errors.length} lỗi)
          </Badge>
        )}
        <div className="no-print ml-auto flex flex-wrap gap-1.5">
          {isEdited && orig && (
            <button className="btn btn-sm" onClick={() => setEdit(plan.id, null)}>
              Khôi phục phương án gốc
            </button>
          )}
          <button
            className="btn btn-sm"
            onClick={() => download(base + "_ketqua.json", resultJson(plan), "application/json")}
          >
            <Download size={13} />
            File kết quả JSON
          </button>
          <button className="btn btn-sm" onClick={() => download(base + ".csv", planCsv(plan, input), "text/csv")}>
            <Download size={13} />
            CSV
          </button>
          <button className="btn btn-sm" onClick={() => setReport(true)}>
            <FileText size={13} />
            Báo cáo
          </button>
        </div>
      </div>
      {!v.ok && !busy && (
        <div
          className="rounded border border-bad/50 bg-bad-soft p-2.5 text-[13px] text-bad"
          role="alert"
          data-testid="validation-errors"
        >
          <div className="mb-1 font-semibold">
            Máy chủ kiểm tra phát hiện lỗi (chồng lấn lớn nhất {fmt(v.max_overlap_mm)} mm, lọt ra ngoài lớn nhất{" "}
            {fmt(v.max_outside_mm)} mm)
          </div>
          <ul className="list-disc space-y-0.5 pl-4">
            {v.errors.slice(0, 8).map((e, i) => (
              <li key={i}>{e.message}</li>
            ))}
            {v.errors.length > 8 && <li>... và {v.errors.length - 8} lỗi khác</li>}
          </ul>
        </div>
      )}
      {validateError && (
        <div className="rounded border border-bad/50 bg-bad-soft p-2 text-[13px] text-bad">
          Không kiểm tra được với máy chủ: {validateError}{" "}
          <button className="underline" onClick={() => revalidate(plan)}>
            Thử lại
          </button>
        </div>
      )}
      <Suspense fallback={null}>
        <SavedVersions />
      </Suspense>
      <div className="desk-nav" role="group" aria-label="Chi tiết phương án">
        {["Sơ đồ", "Bàn trải", "Chỉ tiêu", "Giới hạn"].map((item) => (
          <button key={item} aria-pressed={view === item} onClick={() => setView(item)}>
            {item}
            {item === "Sơ đồ" && <span>{plan.markers.length}</span>}
          </button>
        ))}
      </div>
      <div hidden={view !== "Sơ đồ"} className="space-y-3">
        {plan.markers.map((m, i) => (
          <MarkerCard key={m.marker_id} plan={plan} idx={i} onEdit={() => setEditIdx(i)} />
        ))}
      </div>
      <div hidden={view !== "Bàn trải"} className="space-y-4">
        <div className="card p-2">
          <PlanTable plan={plan} />
        </div>
        <SpreadFlow plan={plan} />
      </div>
      <div hidden={view !== "Chỉ tiêu"} className="space-y-3">
        <p className="text-[13px] text-muted">{plan.description}</p>
        <MetricsGrid plan={plan} testid="metrics-tab" />
      </div>
      <div hidden={view !== "Giới hạn"}>
        <LimitsPanel plan={plan} />
      </div>
      {editIdx !== null && (
        <Suspense fallback={null}>
          <EditorModal plan={plan} markerIdx={editIdx} onClose={() => setEditIdx(null)} />
        </Suspense>
      )}
    </div>
  );
}
