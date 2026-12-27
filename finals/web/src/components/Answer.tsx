import { numOrNull, parseNum } from "../numParse";
import { PlanHero } from "./PlanInsights";
import { useState } from "react";
import { AlertTriangle, Check, RotateCcw, X } from "lucide-react";
import clsx from "clsx";
import { useApp } from "../store";
import { sizesOf } from "../geometry";
import { sortSizes } from "../sizes";
import { sum } from "../metrics";
import { sizeColor } from "../colors";
import type { MarkerT, Plan } from "../types";
import { clock, fitSummary, useUx, type Scenario } from "../ux";
import { Badge, SizeSwatch, fmt, fmtInt } from "./ui";
import { maxOf, minOf } from "../safe";

/** The answer first: efficiency, fabric, exact order, validity, and whether every marker fits the cutting table. */
export function Answer({ plan }: { plan: Plan }) {
  const f = fitSummary(plan);
  return (
    <section data-testid="answer" aria-label="Kết quả chính" className="space-y-2">
      <PlanHero plan={plan} />
      <FitBanner plan={plan} f={f} />
    </section>
  );
}

function FitBanner({ plan, f }: { plan: Plan; f: ReturnType<typeof fitSummary> }) {
  const n = plan.markers.length;
  const t = f.table;
  if (t == null) return null;
  const src = f.kind === "user" ? "bạn nhập" : "phần mềm đề xuất";
  if (f.ok)
    return (
      <div
        className="nep-rise flex items-center gap-2.5 rounded-md border border-good/40 bg-good-soft px-3 py-1.5 text-[13px]"
        data-testid="fit-ok"
        role="status"
        title={
          f.kind === "user"
            ? undefined
            : "Độ dài này vừa đủ cho sơ đồ dài nhất. Nhập chiều dài bàn thật của xưởng để kiểm tra."
        }
      >
        <Check size={16} className="shrink-0 text-good" />
        <span>
          <b>
            {n === 1 ? "Sơ đồ vừa" : `Cả ${n} sơ đồ đều vừa`} bàn cắt {fmt(t / 1000)} m
          </b>{" "}
          <span className="text-muted">
            ({src}) · sơ đồ dài nhất {fmt(f.longest.length_mm / 1000)} m
            {f.kind === "user" ? `, còn dư ${fmt((f.margin ?? 0) / 1000)} m` : ""}
          </span>
        </span>
      </div>
    );
  return (
    <div
      className="rounded border border-bad/50 bg-bad-soft px-3 py-2 text-[13.5px] text-bad"
      role="alert"
      data-testid="fit-bad"
    >
      <div className="flex items-center gap-2 font-semibold">
        <AlertTriangle size={17} />
        Không phải sơ đồ nào cũng vừa bàn cắt {fmt(t / 1000)} m ({src}): vải sẽ phải gập.
      </div>
      <ul className="mt-1 list-disc pl-6">
        {f.bad.map((m) => (
          <li key={m.marker_id}>
            Sơ đồ {m.marker_id} dài {fmt(m.length_mm / 1000)} m, vượt {fmt((m.length_mm - t) / 1000)} m.
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Proposed or typed numbers of sets, layers, table length, with one-click change and recompute. */
export function LimitsPanel({ plan }: { plan: Plan }) {
  const { rerunWithLimit } = useUx();
  const { planJob } = useApp();
  const [edit, setEdit] = useState<null | "max_layers" | "max_sets" | "max_length">(null);
  const [draft, setDraft] = useState("");
  const items = [
    ["max_sets", "Số bộ tối đa trên một sơ đồ", "bộ"],
    ["max_length", "Chiều dài bàn cắt", "mm"],
    ["max_layers", "Số lớp tối đa trên một bàn trải", "lớp"],
  ] as const;
  const bad = (k: string) => {
    const r = parseNum(draft, { integer: k !== "max_length", min: 1e-9 });
    return !("value" in r);
  };
  return (
    <section data-testid="limits-panel">
      <h3 className="h-sec mb-1.5">Số bộ, bàn cắt và số lớp đã dùng</h3>
      <div className="grid grid-cols-1 gap-2 md:grid-cols-3">
        {items.map(([k, label, unit]) => {
          const v = plan.suggested[k];
          const user = plan.suggested_source[k] === "user";
          return (
            <div key={k} className="rounded border border-line bg-white p-2.5">
              <div className="flex items-center justify-between gap-2">
                <span className="text-[12.5px] text-muted">{label}</span>
                {user ? <Badge kind="info">bạn nhập</Badge> : <Badge kind="good">phần mềm đề xuất</Badge>}
              </div>
              {edit === k ? (
                <form
                  className="mt-1 flex items-center gap-1.5"
                  onSubmit={(e) => {
                    e.preventDefault();
                    if (!bad(k)) {
                      rerunWithLimit(k, numOrNull(draft) as number);
                      setEdit(null);
                    }
                  }}
                >
                  <input
                    autoFocus
                    onFocus={(e) => e.currentTarget.select()}
                    className={clsx("field num w-24 font-mono", draft && bad(k) && "border-bad")}
                    inputMode="numeric"
                    value={draft}
                    onChange={(e) => setDraft(e.target.value)}
                    aria-label={label}
                  />
                  <span className="text-[12px] text-muted">{unit}</span>
                  <button className="btn btn-primary btn-sm" type="submit" disabled={bad(k) || planJob.busy}>
                    Tính lại
                  </button>
                  <button className="btn btn-sm" type="button" onClick={() => setEdit(null)}>
                    Hủy
                  </button>
                </form>
              ) : (
                <div className="mt-1 flex flex-wrap items-baseline justify-between gap-2">
                  <span className="num text-[24px] font-semibold leading-tight">
                    {v == null ? "–" : fmtInt(v)}{" "}
                    <span className="text-[13px] font-normal text-muted">
                      {unit}
                      {k === "max_length" && v != null ? ` = ${fmt(v / 1000)} m` : ""}
                    </span>
                  </span>
                  <span className="no-print flex gap-1">
                    <button
                      className="btn btn-sm"
                      disabled={planJob.busy}
                      onClick={() => {
                        setEdit(k);
                        setDraft(v == null ? "" : String(v));
                      }}
                    >
                      Đổi giá trị
                    </button>
                    {user && (
                      <button
                        className="btn btn-sm"
                        disabled={planJob.busy}
                        onClick={() => rerunWithLimit(k, null)}
                        title="Bỏ giá trị đã nhập, để phần mềm đề xuất rồi tính lại"
                      >
                        <RotateCcw size={12} />
                        Để phần mềm đề xuất
                      </button>
                    )}
                  </span>
                </div>
              )}
            </div>
          );
        })}
      </div>
      <p className="mt-1 text-[12px] text-muted">
        Nhập giá trị khác rồi bấm Tính lại: phần mềm tính lại cả kế hoạch với giá trị đó, các giá trị còn lại vẫn do
        phần mềm đề xuất. Mỗi lần tính được lưu trong bảng so sánh các lần tính.
      </p>
    </section>
  );
}

function Stack({ layers, m }: { layers: number; m: MarkerT }) {
  const n = Math.max(2, Math.min(8, Math.ceil(layers / 12)));
  const w = 74,
    sh = 22;
  const sizes = sortSizes(Object.keys(m.counts)).filter((s) => (m.counts[s] || 0) > 0);
  return (
    <svg width={w + 8} height={sh + n * 3 + 4} role="img" aria-label={`${layers} lớp vải chồng lên nhau`}>
      {Array.from({ length: n }, (_, i) => {
        const y = (n - 1 - i) * 3 + 2;
        const top = i === n - 1;
        return (
          <g key={i}>
            <rect
              x={2 + i * 1}
              y={y}
              width={w - 4}
              height={sh}
              rx="1.5"
              fill={top ? "#fff" : "#f4f6f8"}
              stroke="#5a6672"
              strokeWidth="1"
            />
            {top &&
              sizes.map((s, j) => (
                <rect
                  key={s}
                  x={5 + j * ((w - 10) / sizes.length)}
                  y={y + 4}
                  width={(w - 10) / sizes.length - 2}
                  height={sh - 8}
                  fill={sizeColor(s)}
                />
              ))}
          </g>
        );
      })}
    </svg>
  );
}

/** How spreads of N layers cut with one marker become finished garments per size, adding up to the order. */
export function SpreadFlow({ plan }: { plan: Plan }) {
  const { input } = useApp();
  if (!input) return null;
  const sizes = sizesOf(input).filter((s) => (input.order[s] || 0) > 0);
  return (
    <section data-testid="spread-flow" className="avoid-break">
      <h3 className="h-sec mb-1.5">Từ sơ đồ và bàn trải đến số sản phẩm</h3>
      <div className="card divide-y divide-line">
        {plan.markers.map((m) => {
          const L = sum(m.spreads);
          return (
            <div key={m.marker_id} className="flex flex-wrap items-center gap-x-5 gap-y-2 px-3 py-2.5 text-[13px]">
              <div className="w-40">
                <div className="font-semibold">Sơ đồ {m.marker_id}</div>
                <div className="text-muted">
                  {sizes
                    .filter((s) => m.counts[s])
                    .map((s) => (
                      <span key={s} className="mr-2 whitespace-nowrap">
                        <SizeSwatch size={s} />
                        {s} ×{m.counts[s]}
                      </span>
                    ))}
                  bộ
                </div>
              </div>
              <div className="flex flex-wrap items-end gap-3">
                {m.spreads.map((l, i) => (
                  <div key={i} className="text-center">
                    <Stack layers={l} m={m} />
                    <div className="num text-[12px]">
                      <b>Bàn {i + 1}</b>: {l} lớp
                    </div>
                  </div>
                ))}
              </div>
              <div className="text-[18px] text-muted" aria-hidden>
                →
              </div>
              <div className="num min-w-[220px] flex-1">
                <div className="mb-0.5 text-[12px] text-muted">
                  Mỗi lớp cắt ra đủ các bộ trên sơ đồ, nhân với tổng {L} lớp
                </div>
                <div className="flex flex-wrap gap-x-4 gap-y-0.5">
                  {sizes
                    .filter((s) => m.counts[s])
                    .map((s) => (
                      <span key={s}>
                        <SizeSwatch size={s} />
                        {s}: {m.counts[s]} x {L} = <b>{fmtInt(m.counts[s] * L)}</b>
                      </span>
                    ))}
                </div>
              </div>
            </div>
          );
        })}
        <div className="px-3 py-2.5">
          <div className="mb-1.5 text-[12px] text-muted">
            Cộng các sơ đồ lại ra đúng đơn hàng (mỗi thanh là số đặt của một cỡ, các đoạn là phần do từng sơ đồ cắt)
          </div>
          <div className="space-y-1">
            {sizes.map((s) => {
              const parts = plan.markers
                .map((m) => ({ id: m.marker_id, n: (m.counts[s] || 0) * sum(m.spreads) }))
                .filter((p) => p.n > 0);
              const tot = sum(parts.map((p) => p.n));
              const need = input.order[s] || 0;
              return (
                <div key={s} className="flex items-center gap-2">
                  <span className="w-7 text-[13px] font-semibold">{s}</span>
                  <div className="flex h-6 flex-1 overflow-hidden rounded-sm border border-line-strong bg-surface2">
                    {parts.map((p, i) => (
                      <div
                        key={p.id}
                        className="flex items-center justify-center overflow-hidden border-r border-white/70 text-[11.5px] font-medium text-ink"
                        style={{
                          width: `${(p.n / Math.max(need, tot)) * 100}%`,
                          background: sizeColor(s),
                          opacity: i % 2 ? 0.7 : 1,
                        }}
                        title={`Sơ đồ ${p.id}: ${p.n}`}
                      >
                        {p.n >= need * 0.08 ? `SĐ${p.id}: ${fmtInt(p.n)}` : ""}
                      </div>
                    ))}
                  </div>
                  <span className={clsx("num w-28 text-right text-[12.5px]", tot === need ? "text-good" : "text-bad")}>
                    {tot === need ? (
                      <Check size={13} className="mr-1 inline" />
                    ) : (
                      <X size={13} className="mr-1 inline" />
                    )}
                    {fmtInt(tot)} / {fmtInt(need)}
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </section>
  );
}

/** Finished runs of this session for the same order, side by side. */
export function ScenarioTable() {
  const { scenarios, openScenario } = useUx();
  const { planJob } = useApp();
  const cur = planJob.state?.job_id;
  if (scenarios.length < 2) return null;
  const minFab = minOf(scenarios.map((s) => s.best.metrics.total_fabric_m));
  const maxEff = maxOf(scenarios.map((s) => s.best.metrics.efficiency));
  const lim = (s: Scenario, k: "max_sets" | "max_length" | "max_layers") => {
    const v = s.best.suggested[k];
    const u = s.best.suggested_source[k] === "user";
    return (
      <span>
        {v == null ? "–" : k === "max_length" ? `${fmt(v / 1000)} m` : fmtInt(v)}
        <span className="ml-1 text-[11px] text-muted">{u ? "nhập" : "đề xuất"}</span>
      </span>
    );
  };
  return (
    <section data-testid="scenarios">
      <h3 className="h-sec mb-1.5">So sánh các lần tính trong phiên này ({scenarios.length})</h3>
      <div className="card overflow-x-auto">
        <table className="tbl">
          <thead>
            <tr>
              <th>Lần chạy</th>
              <th>Bàn cắt</th>
              <th>Số bộ tối đa</th>
              <th>Số lớp tối đa</th>
              <th className="text-right">Hiệu suất (%)</th>
              <th className="text-right">Tổng vải (m)</th>
              <th className="text-right">So với ít vải nhất</th>
              <th className="text-right">Sơ đồ</th>
              <th className="text-right">Bàn trải</th>
              <th className="text-right">Sơ đồ dài nhất (m)</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {scenarios.map((s) => {
              const m = s.best.metrics;
              const longest = maxOf(s.best.markers.map((k) => k.length_mm));
              const d = m.total_fabric_m - minFab;
              return (
                <tr key={s.id} className={clsx(s.id === cur && "bg-accent-soft")}>
                  <td className="font-semibold">
                    Lần {s.n} <span className="font-normal text-muted">({clock(s.at)})</span>
                    {s.id === cur && <span className="ml-1 text-[11px] font-normal text-accent">(đang xem)</span>}
                  </td>
                  <td className="num">{lim(s, "max_length")}</td>
                  <td className="num">{lim(s, "max_sets")}</td>
                  <td className="num">{lim(s, "max_layers")}</td>
                  <td className={clsx("num text-right", m.efficiency === maxEff && "font-semibold text-good")}>
                    {fmt(m.efficiency)}
                  </td>
                  <td className={clsx("num text-right", m.total_fabric_m === minFab && "font-semibold text-good")}>
                    {fmt(m.total_fabric_m)}
                  </td>
                  <td className="num text-right">{d === 0 ? "ít nhất" : `+${fmt(d)} m`}</td>
                  <td className="num text-right">{m.n_markers}</td>
                  <td className="num text-right">{m.n_spreads}</td>
                  <td className="num text-right">{fmt(longest / 1000)}</td>
                  <td className="text-right">
                    <button
                      className="btn btn-sm whitespace-nowrap"
                      disabled={s.id === cur || planJob.busy}
                      onClick={() => openScenario(s)}
                    >
                      Mở lại
                    </button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="mt-1 text-[12px] text-muted">
        Mỗi dòng là phương án tốt nhất của một lần tính cho cùng đơn hàng. Mở lại để xem đầy đủ các phương án, sơ đồ và
        chỉnh tay của lần đó (lần tính mới thay cho kết quả đang xem, các dòng ở đây vẫn giữ).
      </p>
    </section>
  );
}
