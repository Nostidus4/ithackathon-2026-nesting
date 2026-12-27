/**
 * TableAdvisor: "bàn cắt dài bao nhiêu thì đáng?" Efficiency against cutting-table length, from a finished (or still running) job of kind `table_curve`.
 *
 * Self-contained: only React, lucide-react, clsx and the primitives in ./ui. It styles itself with the app's CSS variables (--accent, --line, --surface...)
 * plus a small scoped style block (classes `tadv-*`), so it also follows the three "Nếp Studio" styles.
 *
 * Props
 *   curve        `state.curve` of the job (see API.md, kind table_curve), or null/undefined while nothing has arrived yet.
 *                Points may arrive one by one: pass the latest `curve` on every poll, new points animate in.
 *   running      true while the job is queued/running (shows the progress line and the "đang tính" row). Default false.
 *   onUseLength  (mm: number) => void   called by the button "Dùng bàn 6.000 mm" (the recommended length). The button only shows when the
 *                recommendation says changing is worth it; without this prop the button is hidden.
 *   onStop       () => void   optional; shows "Dừng" while running (the points already computed stay).
 *   className    optional class for the outer card.
 *
 * Types exported: TableCurve, CurvePoint.
 * Nothing is extrapolated: a length with no value is drawn nowhere; the chart joins only computed points. Hollow markers are guaranteed floors
 * (re-solved from markers of other runs, not nested for that length); filled markers are measured.
 */
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Check, Loader2, Ruler, X } from "lucide-react";
import clsx from "clsx";
import { Badge, Button, Segmented, fmtN } from "./ui";
import { maxOf, minOf } from "../safe";

export interface CurvePoint {
  length_mm: number;
  status: "ok" | "infeasible";
  efficiency: number | null;
  fabric_m: number | null;
  longest_marker_mm: number | null;
  n_markers: number | null;
  n_spreads: number | null;
  valid: boolean;
  source: "measured" | "floor" | "none";
  note?: string;
}
export interface TableCurve {
  current_mm: number | null;
  current_source?: "user" | "job" | "auto";
  min_single_set_mm: number | null;
  thresholds: { sets: number; length_mm: number; measured: boolean }[];
  noise_points: number;
  points: CurvePoint[];
  pending_mm: number[];
  running_mm: number | null;
  done: boolean;
  recommendation: {
    text: string;
    worth_changing: boolean;
    recommended_mm: number | null;
    best_mm: number | null;
    delta_points: number | null;
    delta_fabric_m: number | null;
    disclaimer?: string;
  };
}
interface Props {
  curve: TableCurve | null | undefined;
  running?: boolean;
  onUseLength?: (mm: number) => void;
  onStop?: () => void;
  className?: string;
}

const mm = (x: number) => x.toLocaleString("vi-VN") + " mm";
const niceStep = (span: number, target: number) => {
  const raw = span / target,
    p = 10 ** Math.floor(Math.log10(raw)),
    m = raw / p;
  return (m <= 1 ? 1 : m <= 2 ? 2 : m <= 5 ? 5 : 10) * p;
};
const CSS = `
.tadv-svg text{font-family:inherit;font-variant-numeric:tabular-nums}
.tadv-pt{transform-box:fill-box;transform-origin:center;animation:tadv-pop .42s var(--ease-spring,cubic-bezier(.34,1.45,.5,1)) both}
.tadv-line{transition:d .35s var(--ease-out,ease)}
.tadv-ring{transform-box:fill-box;transform-origin:center;animation:tadv-ring 1.6s ease-out infinite}
.tadv-tip{position:absolute;z-index:5;pointer-events:none;min-width:190px;max-width:240px;padding:8px 10px;border-radius:var(--r-2,8px);background:var(--ink);color:#fff;font-size:12px;line-height:1.45;box-shadow:var(--shadow-2);transition:left .12s var(--ease-out,ease),top .12s var(--ease-out,ease),opacity .12s}
.tadv-tip b{font-weight:650}
.tadv-wrap{border-radius:var(--r-2,8px)}.tadv-wrap:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.tadv-tbl{width:100%;border-collapse:collapse;font-size:13px;font-variant-numeric:tabular-nums}
.tadv-tbl th{font-weight:600;color:var(--muted);text-align:right;padding:6px 10px;border-bottom:1px solid var(--line);white-space:nowrap}
.tadv-tbl td{text-align:right;padding:7px 10px;border-bottom:1px solid var(--line);white-space:nowrap}
.tadv-tbl th:first-child,.tadv-tbl td:first-child{text-align:left}
.tadv-tbl tr[data-cur=true] td{background:var(--accent-soft)}
.tadv-tbl tr[data-pending=true] td{color:var(--muted)}
@keyframes tadv-pop{from{transform:scale(.2);opacity:0}to{transform:scale(1);opacity:1}}
@keyframes tadv-ring{0%{transform:scale(.6);opacity:.7}100%{transform:scale(2.4);opacity:0}}
@media (prefers-reduced-motion:reduce){.tadv-pt,.tadv-ring{animation:none}.tadv-line,.tadv-tip{transition:none}}
`;

/** Beside the point, on the side with room: below a high point, above a low one, never over the line's right-hand plateau. */
function tipPos(x: number, y: number, W: number, H: number): React.CSSProperties {
  const w = 240,
    h = 132;
  const left = x + 14 + w <= W ? x + 14 : Math.max(4, x - 14 - w);
  const top = y < H / 2 ? Math.min(y + 18, H - h - 4) : Math.max(y - h - 18, 2);
  return { left, top };
}
function useWidth(active: boolean) {
  const ref = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(640);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const set = () => setW(Math.max(280, Math.round(el.clientWidth)));
    set();
    if (typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(set);
    ro.observe(el);
    return () => ro.disconnect();
  }, [active]);
  return [ref, w] as const;
}

export default function TableAdvisor({ curve, running = false, onUseLength, onStop, className }: Props) {
  const [view, setView] = useState<"chart" | "table">("chart");
  const [active, setActive] = useState<number | null>(null);
  const pts = useMemo(
    () =>
      (curve?.points ?? [])
        .filter((p) => p.efficiency != null && p.status === "ok")
        .sort((a, b) => a.length_mm - b.length_mm),
    [curve],
  );
  const [box, W] = useWidth(pts.length > 0 && view === "chart");
  const rec = curve?.recommendation;
  const cur = curve?.current_mm ?? null;

  const H = W < 480 ? 250 : 300;
  const L = W < 480 ? 44 : 52,
    R = 14,
    T = 16,
    B = 40;
  const g = useMemo(() => {
    if (!pts.length) return null;
    const xs = [...pts.map((p) => p.length_mm), cur ?? 0, ...(curve?.thresholds ?? []).map((t) => t.length_mm)];
    const x1 = maxOf(xs) * 1.04;
    const ys = pts.map((p) => p.efficiency as number);
    let y0 = minOf(ys),
      y1 = maxOf(ys);
    const pad = Math.max((y1 - y0) * 0.15, 1.2);
    y0 = Math.max(0, y0 - pad);
    y1 = Math.min(100, y1 + pad);
    if (y1 - y0 < 4) {
      const m = (y0 + y1) / 2;
      y0 = Math.max(0, m - 2);
      y1 = Math.min(100, m + 2);
    }
    const ys_ = niceStep(y1 - y0, 4);
    y0 = Math.floor(y0 / ys_) * ys_;
    y1 = Math.ceil(y1 / ys_) * ys_;
    const yt: number[] = [];
    for (let v = y0; v <= y1 + 1e-9; v += ys_) yt.push(+v.toFixed(6));
    const xs_ = niceStep(x1, W < 480 ? 3 : 6);
    const xt: number[] = [];
    for (let v = 0; v <= x1; v += xs_) xt.push(v);
    return {
      x1,
      y0,
      y1,
      yt,
      xt,
      X: (v: number) => L + (v / x1) * (W - L - R),
      Y: (v: number) => T + (1 - (v - y0) / (y1 - y0)) * (H - T - B),
    };
  }, [pts, cur, curve, W, H, L]);

  const move = useCallback(
    (dir: number) =>
      setActive((a) =>
        pts.length ? Math.min(pts.length - 1, Math.max(0, (a ?? (dir > 0 ? -1 : pts.length)) + dir)) : null,
      ),
    [pts.length],
  );
  const onKey = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowRight") {
      e.preventDefault();
      move(1);
    } else if (e.key === "ArrowLeft") {
      e.preventDefault();
      move(-1);
    } else if (e.key === "Home") {
      e.preventDefault();
      setActive(0);
    } else if (e.key === "End") {
      e.preventDefault();
      setActive(pts.length - 1);
    } else if (e.key === "Escape") setActive(null);
  };
  const onPointer = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!g || !pts.length) return;
    const r = e.currentTarget.getBoundingClientRect();
    const x = e.clientX - r.left;
    let best = 0,
      bd = 1e9;
    pts.forEach((p, i) => {
      const d = Math.abs(g.X(p.length_mm) - x);
      if (d < bd) {
        bd = d;
        best = i;
      }
    });
    setActive(best);
  };

  const sel = active != null ? pts[active] : null;
  const ariaChart = pts.length
    ? `Biểu đồ hiệu suất theo chiều dài bàn cắt. ${pts.map((p) => `${mm(p.length_mm)}: ${fmtN(p.efficiency as number, 2)}%`).join("; ")}.`
    : "Chưa có điểm nào";
  const useLen =
    rec?.worth_changing && rec.recommended_mm != null && rec.recommended_mm !== cur ? rec.recommended_mm : null;
  const rows = useMemo(() => {
    const all = [
      ...(curve?.points ?? []),
      ...(curve?.pending_mm ?? []).map((l) => ({ length_mm: l, pending: true }) as const),
    ];
    return all.sort((a, b) => a.length_mm - b.length_mm);
  }, [curve]);

  return (
    <section className={clsx("card p-4", className)} aria-labelledby="tadv-h" data-testid="table-advisor">
      <style>{CSS}</style>
      <header className="mb-3 flex flex-wrap items-center gap-x-3 gap-y-2">
        <h3 id="tadv-h" className="flex items-center gap-2 text-[15px] font-semibold">
          <Ruler size={16} className="text-accent" aria-hidden />
          Chiều dài bàn cắt
        </h3>
        {running ? (
          <Badge kind="info">
            <Loader2 size={12} className="nep-spin" aria-hidden />
            Đang tính{curve?.running_mm ? ` bàn ${mm(curve.running_mm)}` : ""}
          </Badge>
        ) : curve?.done ? (
          <Badge kind="good">
            <Check size={12} aria-hidden />
            Đã tính {pts.length} mức
          </Badge>
        ) : null}
        <div className="ml-auto flex items-center gap-2">
          {running && onStop && (
            <Button size="sm" variant="ghost" icon={<X size={13} />} onClick={onStop}>
              Dừng
            </Button>
          )}
          <Segmented
            size="sm"
            label="Cách xem"
            value={view}
            onChange={setView}
            options={[
              { v: "chart", label: "Biểu đồ" },
              { v: "table", label: "Bảng" },
            ]}
          />
        </div>
      </header>

      {rec && (
        <div
          className="mb-3 rounded-[var(--r-2)] border border-line bg-surface2 p-3"
          aria-live="polite"
          data-testid="advisor-reco"
        >
          {rec.worth_changing && (
            <div className="mb-1">
              <Badge kind="warn">Nên đổi</Badge>
            </div>
          )}
          <p className="text-[13.5px] leading-snug">{rec.text}</p>
          <p className="mt-2 text-[12px] leading-snug text-muted" data-testid="advisor-disclaimer">
            {rec.disclaimer ??
              "Mỗi giá trị là mức tối thiểu chắc chắn đạt từ một lượt chạy ngắn; chạy đầy đủ thường cao hơn."}
          </p>
          {useLen != null && onUseLength && (
            <Button variant="primary" className="mt-2.5" onClick={() => onUseLength(useLen)}>
              Dùng bàn {mm(useLen)}
            </Button>
          )}
        </div>
      )}

      {!pts.length ? (
        <div className="flex h-[180px] items-center justify-center rounded border border-dashed border-line px-4 text-center text-[13px] text-muted">
          {running
            ? "Các điểm sẽ hiện lần lượt khi mỗi chiều dài bàn tính xong."
            : "Chưa có kết quả theo chiều dài bàn cắt."}
        </div>
      ) : view === "chart" && g ? (
        <div ref={box} className="relative">
          <div
            className="tadv-wrap relative"
            tabIndex={0}
            role="group"
            aria-label={ariaChart + " Dùng phím mũi tên trái phải để xem từng mức."}
            onKeyDown={onKey}
            onPointerMove={onPointer}
            onPointerLeave={() => setActive(null)}
            onBlur={() => setActive(null)}
            style={{ touchAction: "pan-y" }}
          >
            <svg className="tadv-svg" width={W} height={H} viewBox={`0 0 ${W} ${H}`} role="img" aria-hidden>
              {/* zone where not even one set fits */}
              {curve?.min_single_set_mm ? (
                <g>
                  <rect
                    x={L}
                    y={T}
                    width={Math.max(0, g.X(curve.min_single_set_mm) - L)}
                    height={H - T - B}
                    style={{ fill: "var(--warn-soft)" }}
                    opacity={0.9}
                  />
                  {g.X(curve.min_single_set_mm) - L > 110 && (
                    <text x={L + 6} y={T + 14} fontSize="11" style={{ fill: "var(--warn)" }}>
                      không vừa một bộ
                    </text>
                  )}
                </g>
              ) : null}
              {g.yt.map((v) => (
                <g key={v}>
                  <line x1={L} x2={W - R} y1={g.Y(v)} y2={g.Y(v)} style={{ stroke: "var(--line)" }} />
                  <text x={L - 6} y={g.Y(v) + 4} textAnchor="end" fontSize="11" style={{ fill: "var(--muted)" }}>
                    {fmtN(v, v % 1 ? 1 : 0)}%
                  </text>
                </g>
              ))}
              {g.xt.map((v) => (
                <text
                  key={v}
                  x={g.X(v)}
                  y={H - B + 16}
                  textAnchor="middle"
                  fontSize="11"
                  style={{ fill: "var(--muted)" }}
                >
                  {v.toLocaleString("vi-VN")}
                </text>
              ))}
              <text x={(L + W - R) / 2} y={H - 6} textAnchor="middle" fontSize="11" style={{ fill: "var(--muted)" }}>
                Chiều dài bàn cắt (mm)
              </text>
              {/* noise band around the best value */}
              {(() => {
                const best = maxOf(pts.map((p) => p.efficiency as number)),
                  nz = curve?.noise_points ?? 1;
                return (
                  <rect
                    x={L}
                    width={W - L - R}
                    y={g.Y(Math.min(g.y1, best))}
                    height={Math.max(2, g.Y(best - nz) - g.Y(best))}
                    style={{ fill: "var(--accent-soft)" }}
                    opacity={0.8}
                  >
                    <title>
                      Trong {fmtN(nz, 0)} điểm của mức tốt nhất: coi như bằng nhau (sai số của lượt chạy ngắn)
                    </title>
                  </rect>
                );
              })()}
              {cur != null && cur <= g.x1 && (
                <g>
                  <line
                    x1={g.X(cur)}
                    x2={g.X(cur)}
                    y1={T}
                    y2={H - B}
                    strokeDasharray="4 4"
                    strokeWidth="1.5"
                    style={{ stroke: "var(--ink)" }}
                  />
                  <text
                    x={g.X(cur)}
                    y={T - 4}
                    textAnchor={g.X(cur) > W - 60 ? "end" : "middle"}
                    fontSize="11"
                    fontWeight="600"
                    style={{ fill: "var(--ink)" }}
                  >
                    Hiện tại
                  </text>
                </g>
              )}
              <path
                className="tadv-line"
                d={pts
                  .map(
                    (p, i) =>
                      `${i ? "L" : "M"}${g.X(p.length_mm).toFixed(1)},${g.Y(p.efficiency as number).toFixed(1)}`,
                  )
                  .join(" ")}
                fill="none"
                strokeWidth="2"
                strokeLinejoin="round"
                strokeLinecap="round"
                style={{ stroke: "var(--accent)" }}
              />
              {pts.map((p, i) => {
                const x = g.X(p.length_mm),
                  y = g.Y(p.efficiency as number),
                  floor = p.source === "floor",
                  isRec = rec?.recommended_mm === p.length_mm && rec.worth_changing;
                return (
                  <g key={p.length_mm}>
                    {isRec && (
                      <circle cx={x} cy={y} r="9" fill="none" strokeWidth="1.5" style={{ stroke: "var(--good)" }} />
                    )}
                    <circle
                      className="tadv-pt"
                      cx={x}
                      cy={y}
                      r={active === i ? 6.5 : 5}
                      strokeWidth="2"
                      style={{
                        stroke: "var(--accent)",
                        fill: floor ? "var(--surface)" : "var(--accent)",
                        transition: "r .12s",
                      }}
                    />
                  </g>
                );
              })}
              {curve?.running_mm && g && curve.running_mm <= g.x1 && (
                <circle
                  className="tadv-ring"
                  cx={g.X(curve.running_mm)}
                  cy={H - B}
                  r="5"
                  style={{ fill: "var(--accent)" }}
                  opacity={0.5}
                />
              )}
              {sel && (
                <line
                  x1={g.X(sel.length_mm)}
                  x2={g.X(sel.length_mm)}
                  y1={T}
                  y2={H - B}
                  style={{ stroke: "var(--line-strong)" }}
                />
              )}
            </svg>
            {sel && (
              <div
                className="tadv-tip"
                role="status"
                style={tipPos(g.X(sel.length_mm), g.Y(sel.efficiency as number), W, H)}
              >
                <b>Bàn {mm(sel.length_mm)}</b>
                {sel.length_mm === cur && " (hiện tại)"}
                <br />
                Hiệu suất <b>{fmtN(sel.efficiency as number, 2)}%</b>
                <br />
                Vải {fmtN(sel.fabric_m as number, 1)} m · sơ đồ dài nhất {fmtN(sel.longest_marker_mm as number, 0)} mm
                <br />
                {sel.n_markers} sơ đồ, {sel.n_spreads} bàn trải · {sel.valid ? "đã kiểm tra hợp lệ" : "chưa hợp lệ"}
                <br />
                <span style={{ opacity: 0.8 }}>
                  {sel.source === "floor"
                    ? "Mức tối thiểu chắc chắn đạt (chưa giác riêng)"
                    : "Đã giác riêng cho chiều dài này"}
                </span>
              </div>
            )}
          </div>
          <ul className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-[12px] text-muted" aria-label="Chú thích">
            <li className="flex items-center gap-1.5">
              <svg width="12" height="12" aria-hidden>
                <circle
                  cx="6"
                  cy="6"
                  r="4.5"
                  strokeWidth="2"
                  style={{ stroke: "var(--accent)", fill: "var(--accent)" }}
                />
              </svg>
              đã giác riêng
            </li>
            <li className="flex items-center gap-1.5">
              <svg width="12" height="12" aria-hidden>
                <circle
                  cx="6"
                  cy="6"
                  r="4.5"
                  strokeWidth="2"
                  style={{ stroke: "var(--accent)", fill: "var(--surface)" }}
                />
              </svg>
              mức chắc chắn đạt
            </li>
            {curve?.min_single_set_mm ? (
              <li className="flex items-center gap-1.5">
                <span
                  aria-hidden
                  className="inline-block h-2.5 w-4 rounded-sm"
                  style={{ background: "var(--warn-soft)" }}
                />
                không vừa một bộ (dưới {mm(curve.min_single_set_mm)})
              </li>
            ) : null}
            <li className="flex items-center gap-1.5">
              <span
                aria-hidden
                className="inline-block h-2.5 w-4 rounded-sm"
                style={{ background: "var(--accent-soft)" }}
              />
              trong sai số {fmtN(curve?.noise_points ?? 1, 0)} điểm so với tốt nhất
            </li>
          </ul>
        </div>
      ) : (
        <div className="scroll-thin overflow-x-auto" ref={box}>
          <table className="tadv-tbl">
            <caption className="sr-only">Hiệu suất theo chiều dài bàn cắt</caption>
            <thead>
              <tr>
                <th scope="col">Bàn cắt</th>
                <th scope="col">Hiệu suất</th>
                <th scope="col">Vải (m)</th>
                <th scope="col">Sơ đồ dài nhất</th>
                <th scope="col">Sơ đồ / bàn trải</th>
                <th scope="col">Hợp lệ</th>
                <th scope="col">Nguồn</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) =>
                "pending" in r ? (
                  <tr key={"p" + r.length_mm} data-pending="true">
                    <td>{mm(r.length_mm)}</td>
                    <td colSpan={6} style={{ textAlign: "left" }}>
                      {curve?.running_mm === r.length_mm ? "đang tính..." : "chờ tính"}
                    </td>
                  </tr>
                ) : r.efficiency == null ? (
                  <tr key={r.length_mm}>
                    <td>{mm(r.length_mm)}</td>
                    <td colSpan={6} style={{ textAlign: "left" }} className="text-muted">
                      {r.note ?? "Không có kết quả"}
                    </td>
                  </tr>
                ) : (
                  <tr key={r.length_mm} data-cur={r.length_mm === cur}>
                    <td>
                      {mm(r.length_mm)}
                      {r.length_mm === cur && " (hiện tại)"}
                    </td>
                    <td>
                      <b>{fmtN(r.efficiency, 2)}%</b>
                    </td>
                    <td>{fmtN(r.fabric_m as number, 1)}</td>
                    <td>{fmtN(r.longest_marker_mm as number, 0)} mm</td>
                    <td>
                      {r.n_markers} / {r.n_spreads}
                    </td>
                    <td>{r.valid ? "Có" : "Không"}</td>
                    <td>{r.source === "floor" ? "chắc chắn đạt" : "đã giác"}</td>
                  </tr>
                ),
              )}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
