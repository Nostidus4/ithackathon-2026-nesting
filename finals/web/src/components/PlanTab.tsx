import { PlanInsights } from "./PlanInsights";
import { CostCard } from "./CostCard";
import { FoundAt } from "./FoundAt";
import { lazy, Suspense, useEffect, useMemo, useRef, useState } from "react";
import { AlertTriangle, Check, ChevronDown, ChevronRight, Download, Loader2, Square, X } from "lucide-react";
import { LOST_TEXT } from "../jobs";
import clsx from "clsx";
import { useApp } from "../store";
import type { JobState, Plan } from "../types";
import { AnimatedNumber, Badge, Button, Disclosure, Progress, Skeleton, fmt } from "./ui";
import { TraceChart } from "./TraceChart";
import { EightIndicators, PlanDetail } from "./PlanDetail";
import { Answer, ScenarioTable } from "./Answer";
import { MarkerViewer } from "./MarkerViewer";
import { Hero } from "./Hero";
import { area, bbox, sizesOf } from "../geometry";
import { sortSizes } from "../sizes";
import { setsTight } from "../sizeLabel";
import { AdvisorSlot } from "./AdvisorSlot";
import { fitSummary, useUx } from "../ux";
import { PatternDesk as OrderPreview } from "./PatternDesk";
import Present from "./Present";
import { maxOf, minOf } from "../safe";
import { planLabel } from "../planLabel";

/** The server writes 84.31%; the page shows 84,31%. */
const viNumbers = (s: string) => s.replace(/(\d)\.(\d+)(?=\s?(?:%|m\b|s\b|mm\b))/g, "$1,$2");
const ExportDialog = lazy(() => import("./ExportDialog"));
const AiLearning = lazy(() => import("./AiLearning"));

function LogList({ st, h = "h-[150px]" }: { st: JobState | null; h?: string }) {
  const ref = useRef<HTMLOListElement>(null);
  const n = st?.log.length ?? 0;
  useEffect(() => {
    const el = ref.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [n]);
  return (
    <ol
      ref={ref}
      className={clsx(
        "scroll-thin overflow-auto rounded border border-line bg-surface2 p-2 font-mono text-[12px] leading-relaxed",
        h,
      )}
      aria-label="Nhật ký"
      aria-live="polite"
    >
      {(st?.log ?? []).map((l, i, a) => (
        <li key={i} className={i === a.length - 1 ? "font-semibold text-fg" : "text-muted"}>
          <span>{fmt(l.t, 1)} s</span> {viNumbers(l.msg)}
        </li>
      ))}
      {!st && <li className="text-muted">Chờ máy chủ...</li>}
    </ol>
  );
}

function useStages(st: JobState | null) {
  const seen = useRef<{ id: string; list: { name: string; t: number }[] }>({
    id: "",
    list: [],
  });
  if (st) {
    if (seen.current.id !== st.job_id) seen.current = { id: st.job_id, list: [] };
    const l = seen.current.list;
    if (st.phase && l[l.length - 1]?.name !== st.phase) l.push({ name: st.phase, t: st.elapsed_s });
  }
  return seen.current.list;
}

/** Efficiency over time as a bare line (no axes): the full chart lives behind the log disclosure. */
function Spark({ trace }: { trace: JobState["trace"] }) {
  if (trace.length < 2)
    return (
      <svg width="200" height="48" aria-hidden>
        <path
          d="M2 40 C 60 36, 110 22, 198 10"
          fill="none"
          stroke="currentColor"
          strokeOpacity=".25"
          strokeWidth="2"
          strokeDasharray="3 5"
        />
      </svg>
    );
  const lo = minOf(trace.map((t) => t.efficiency)),
    hi = maxOf(trace.map((t) => t.efficiency)),
    t1 = trace[trace.length - 1].t || 1;
  const pts = trace.map(
    (t) => [2 + (t.t / t1) * 192, 44 - ((t.efficiency - lo) / Math.max(0.01, hi - lo)) * 38] as const,
  );
  const [lx, ly] = pts[pts.length - 1];
  return (
    <svg width="200" height="48" aria-hidden>
      <polyline
        points={pts.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(" ")}
        fill="none"
        stroke="var(--thread)"
        strokeWidth="2"
        strokeLinejoin="round"
        strokeLinecap="round"
      />
      <circle cx={lx} cy={ly} r="3.5" fill="var(--thread)" />
    </svg>
  );
}

/** "8 phút 05 giây" */
const clock = (s: number) => {
  const t = Math.max(0, Math.round(s));
  return t < 60 ? `${t} giây` : `${Math.floor(t / 60)} phút ${String(t % 60).padStart(2, "0")} giây`;
};

function RunPanel({
  st,
  stopping,
  onStop,
  total,
}: {
  st: JobState | null;
  stopping: boolean;
  onStop: () => void;
  total: number;
}) {
  const pct = st?.progress ?? 0;
  const elapsed = st?.elapsed_s ?? 0;
  const stages = useStages(st);
  const best = st?.trace.length ? st.trace[st.trace.length - 1].efficiency : null;
  const pv = st?.preview;
  const { input } = useApp();
  // fabric follows from the efficiency: area of all pieces / (cloth width x efficiency)
  const pieceArea = useMemo(
    () =>
      input ? input.pieces.reduce((a, q) => a + area(q.vertices) * q.quantity * (input.order[q.size] ?? 0), 0) : 0,
    [input],
  );
  const fabric = (pct: number | null | undefined) => (pct && input ? pieceArea / input.W / pct / 10 : null); // mm2 / mm / (pct / 100) / 1000 = m
  const fabNow = fabric(best);
  const fab0 = fabric(st?.trace[0]?.efficiency);
  const saved = fabNow != null && fab0 != null ? Math.max(0, fab0 - fabNow) : null;
  const limit = st?.time_budget_s ?? total;
  const left = limit - elapsed;
  useEffect(() => {
    const old = document.title;
    return () => {
      document.title = old;
    };
  }, []);
  useEffect(() => {
    if (st) document.title = `${best != null ? fmt(best) + "%" : "Đang giác"} · còn ${clock(left)} · Nếp`;
  }, [st, best, left]);
  const hasPv = !!(pv && input && pv.placements.length > 0);
  const lastLog = st?.log.length ? st.log[st.log.length - 1] : null;
  const last = lastLog?.msg ?? null;
  return (
    <div className="nep-rise space-y-3" data-testid="run-panel" role="status" aria-live="off">
      <div className="flex flex-wrap items-center gap-x-6 gap-y-2 px-1">
        <ol
          className="flex min-w-0 flex-1 flex-wrap items-center gap-x-1 gap-y-1 text-[13.5px]"
          aria-label="Các bước đang chạy"
        >
          {stages.length === 0 && (
            <li className="flex items-center gap-2 font-semibold">
              <Loader2 size={16} className="nep-spin text-accent" />
              Đang gửi yêu cầu...
            </li>
          )}
          {stages.map((g, i) => {
            const cur = i === stages.length - 1;
            return (
              <li
                key={g.name}
                className={clsx("nep-rise flex items-center gap-1.5", cur ? "font-semibold text-fg" : "text-muted")}
              >
                {i > 0 && <ChevronRight size={14} className="text-line-strong" aria-hidden />}
                {cur ? (
                  <Loader2 size={15} className="nep-spin text-accent" aria-hidden />
                ) : (
                  <Check size={14} className="text-good" aria-hidden />
                )}
                {g.name}
              </li>
            );
          })}
        </ol>
        <div className="num text-[13px] text-muted">
          {stopping ? (
            "Đang chốt kết quả tốt nhất"
          ) : left > 1 ? (
            <>
              Còn tối đa{" "}
              <b className="text-fg" data-testid="time-left">
                {clock(left)}
              </b>
            </>
          ) : (
            "Đang hoàn tất"
          )}
        </div>
        <Button
          variant="danger"
          onClick={onStop}
          disabled={!st}
          loading={stopping}
          data-testid="stop"
          icon={<Square size={13} fill="currentColor" />}
        >
          {stopping ? "Đang dừng..." : "Dừng, giữ kết quả tốt nhất"}
        </Button>
      </div>
      <Progress value={pct} label="Tiến độ tính" />
      <Hero
        label={best == null ? "Hiệu suất của sơ đồ đầu tiên" : "Hiệu suất tốt nhất của cả đơn"}
        figure={
          best == null ? (
            pv ? (
              <AnimatedNumber value={pv.efficiency} decimals={2} suffix="%" />
            ) : (
              <Skeleton className="h-14 w-56 !bg-white/10" />
            )
          ) : (
            <AnimatedNumber value={best} decimals={2} suffix="%" />
          )
        }
        stats={[
          {
            label: "Vải cần cho đơn này",
            value:
              fabNow == null ? (
                <span className="opacity-60">đang tính</span>
              ) : (
                <>
                  <AnimatedNumber value={fabNow} decimals={1} />
                  <small>m</small>
                </>
              ),
          },
          {
            label: "Đã bớt so với lúc đầu",
            value:
              saved == null ? (
                <span className="opacity-60">đang tính</span>
              ) : (
                <>
                  <AnimatedNumber value={saved} decimals={1} />
                  <small>m</small>
                </>
              ),
          },
          {
            label: "Hiệu suất theo thời gian",
            value: <Spark trace={st?.trace ?? []} />,
          },
        ]}
      >
        <div className="hero-body-head">
          <h3>Sơ đồ đang giác</h3>
          {hasPv && (
            <span>
              {sortSizes(Object.keys(pv!.counts))
                .filter((sz) => pv!.counts[sz] > 0)
                .map((sz) => setsTight(sz, pv!.counts[sz]))
                .join(" · ")}{" "}
              · dài <b>{fmt(pv!.length_mm / 1000)} m</b> · hiệu suất <b>{fmt(pv!.efficiency)}%</b>
            </span>
          )}
        </div>
        {hasPv ? (
          <div data-testid="preview" className="vt-marker-target">
            <MarkerViewer
              className="h-[clamp(280px,46vh,520px)]"
              placements={pv!.placements}
              W={input!.W}
              length={pv!.length_mm}
              colorBy="size"
              labels
              live
              compact
              presentation
              animateChanges
              fitKey={Object.entries(pv!.counts).join()}
            />
          </div>
        ) : (
          <div
            className="relative grid h-[clamp(280px,46vh,520px)] place-items-center overflow-hidden"
            data-testid="preview-wait"
          >
            <PieceGhosts input={input!} />
            <div className="relative rounded-md bg-white/85 px-5 py-3 text-center">
              <div className="mx-auto mb-2 h-9 w-9 rounded-full border-2 border-line-strong border-t-accent nep-spin" />
              <div className="text-[14px] font-semibold">{stages[stages.length - 1]?.name || "Đang chuẩn bị"}...</div>
              <div className="mt-0.5 max-w-sm text-[13px] text-muted">
                {last || "Sơ đồ đầu tiên sẽ hiện ở đây ngay khi máy chủ giác xong."}
              </div>
            </div>
          </div>
        )}
      </Hero>
      <div className="last-event" aria-live="polite">
        <i aria-hidden />
        {lastLog ? (
          <>
            <b className="num">{fmt(lastLog.t, 1)} s</b>
            <span className="min-w-0 truncate">{viNumbers(lastLog.msg)}</span>
          </>
        ) : (
          <span>Chờ máy chủ...</span>
        )}
      </div>
      <Disclosure title="Nhật ký và đường hiệu suất" summary={st ? `${st.log.length} dòng` : undefined}>
        <div className="grid gap-4 pb-2 pt-3 lg:grid-cols-2">
          <div>
            <div className="h-sec mb-1">Hiệu suất theo thời gian</div>
            <TraceChart trace={st?.trace ?? []} total={Math.min(total, Math.max(elapsed, 10))} />
          </div>
          <div>
            <div className="h-sec mb-1">Nhật ký</div>
            <LogList st={st} h="h-[150px]" />
          </div>
        </div>
      </Disclosure>
    </div>
  );
}

/** Faint outlines of the order's real pieces (smallest size, one set) shown before the first live preview. */
function PieceGhosts({ input }: { input: NonNullable<ReturnType<typeof useApp>["input"]> }) {
  const sizes = sizesOf(input).filter((k) => input.order[k] > 0);
  const size = sizes[0];
  const ps = input.pieces.filter((q) => q.size === size).slice(0, 24);
  const cols = Math.min(6, Math.max(3, Math.ceil(Math.sqrt(ps.length * 1.8))));
  const rows = Math.ceil(ps.length / cols) || 1;
  const cw = 100 / cols,
    ch = 100 / rows;
  return (
    <svg
      className="absolute inset-0 h-full w-full text-accent"
      viewBox="0 0 100 100"
      preserveAspectRatio="xMidYMid meet"
      aria-hidden
    >
      {ps.map((q, i) => {
        const b = bbox(q.vertices);
        const w = b.x1 - b.x0 || 1,
          h = b.y1 - b.y0 || 1;
        const k = Math.min((cw * 0.78) / w, (ch * 0.78) / h);
        const ox = (i % cols) * cw + (cw - w * k) / 2,
          oy = Math.floor(i / cols) * ch + (ch - h * k) / 2;
        return (
          <polygon
            key={i}
            className="ghost-piece"
            style={{ animationDelay: `${i * 40}ms` }}
            points={q.vertices
              .map(([x, y]) => `${(ox + (x - b.x0) * k).toFixed(2)},${(oy + (b.y1 - y) * k).toFixed(2)}`)
              .join(" ")}
            fill="currentColor"
            fillOpacity=".07"
            stroke="currentColor"
            strokeOpacity=".3"
            strokeWidth=".35"
            strokeLinejoin="round"
          />
        );
      })}
    </svg>
  );
}

function Compare({
  plans,
  selectedId,
  onSelect,
  edited,
}: {
  plans: Plan[];
  selectedId: string | null;
  onSelect: (id: string) => void;
  edited: Set<string>;
}) {
  const minFab = minOf(plans.map((p) => p.metrics.total_fabric_m));
  return (
    <div className="card overflow-x-auto" data-testid="compare">
      <table className="tbl">
        <thead>
          <tr>
            <th>Phương án</th>
            <th className="text-right">Hiệu suất (%)</th>
            <th className="text-right">Tổng vải (m)</th>
            <th title="So với phương án ít vải nhất" className="text-right">
              Chênh lệch (m)
            </th>
            <th className="text-right">Sơ đồ</th>
            <th className="text-right">Bàn trải</th>
            <th className="text-right">Định mức (m/sp)</th>
            <th className="text-right">Vải thừa (m)</th>
            <th>Vừa bàn cắt</th>
            <th>Hợp lệ</th>
          </tr>
        </thead>
        <tbody>
          {plans.map((p) => {
            const f = fitSummary(p);
            const d = p.metrics.total_fabric_m - minFab;
            return (
              <tr
                key={p.id}
                onClick={() => onSelect(p.id)}
                tabIndex={0}
                onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), onSelect(p.id))}
                data-testid="plan-row"
                aria-selected={p.id === selectedId}
                className={clsx(
                  "cursor-pointer",
                  p.id === selectedId ? "bg-accent-soft" : "hover:bg-surface2",
                  p.recommended && "shadow-[inset_3px_0_0_var(--good)]",
                )}
              >
                <td>
                  <span className="font-semibold">{planLabel(p, plans)}</span>{" "}
                  {p.recommended && <Badge kind="good">Đề xuất</Badge>}{" "}
                  {edited.has(p.id) && <Badge kind="warn">Đã chỉnh</Badge>}
                </td>
                <td className="num text-right font-semibold">
                  {fmt(p.metrics.efficiency)}
                  <div className="efficiency-bar">
                    <div
                      style={{
                        width: Math.max(0, Math.min(100, p.metrics.efficiency)) + "%",
                      }}
                    />
                  </div>
                </td>
                <td className="num text-right">{fmt(p.metrics.total_fabric_m)}</td>
                <td className="num text-right">
                  {d === 0 ? <span className="text-good">ít nhất</span> : <>+{fmt(d)}</>}
                </td>
                <td className="num text-right">{p.metrics.n_markers}</td>
                <td className="num text-right">{p.metrics.n_spreads}</td>
                <td className="num text-right">{fmt(p.metrics.consumption_avg_m, 4)}</td>
                <td className="num text-right">{fmt(p.metrics.waste_m)}</td>
                <td className="whitespace-nowrap">
                  {f.table == null ? (
                    "–"
                  ) : f.ok ? (
                    <span className="inline-flex items-center gap-1 text-good">
                      <Check size={14} />
                      Vừa
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 text-bad">
                      <X size={14} />
                      {f.bad.length} sơ đồ vượt
                    </span>
                  )}
                </td>
                <td className="whitespace-nowrap">
                  {p.validation.ok ? (
                    <span className="inline-flex items-center gap-1 text-good">
                      <Check size={14} />
                      Hợp lệ
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 text-bad">
                      <X size={14} />
                      {p.validation.errors.length} lỗi
                    </span>
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

export function PlanTab() {
  const { input, planJob, plans, selectedId, setSelectedId, edited, settings, limitErrors } = useApp();
  const { rerunWithLimit } = useUx();
  const st = planJob.state;
  const running = planJob.busy;
  const [showLog, setShowLog] = useState(false);
  const [exporting, setExporting] = useState(false);
  useEffect(() => {
    if (plans.length && !plans.some((p) => p.id === selectedId))
      setSelectedId((plans.find((p) => p.recommended) ?? plans[0]).id);
  }, [plans, selectedId, setSelectedId]);
  const sel = useMemo(() => plans.find((p) => p.id === selectedId) ?? null, [plans, selectedId]);
  const done = st && !running;
  const failed = st && (st.status === "error" || st.status === "infeasible");
  const typed = (["max_length", "max_sets", "max_layers"] as const).filter((k) => !settings.limits[k].auto);
  const LABEL = {
    max_length: "chiều dài bàn cắt",
    max_sets: "số bộ tối đa",
    max_layers: "số lớp tối đa",
  };
  void limitErrors;
  // the pattern pieces stay one click away after (and during) a run
  const [desk, setDesk] = useState(false);
  const jobId = planJob.jobId;
  const started = !!(st || running);
  useEffect(() => {
    setDesk(false);
  }, [jobId]);
  useEffect(() => {
    const on = () => setDesk(true);
    window.addEventListener("view:desk", on);
    return () => window.removeEventListener("view:desk", on);
  }, []);
  const early = st?.status === "infeasible" && st.outcome === "stopped"; // stopped before the first plan: nothing is wrong with the order or the limits
  const tabs =
    input && started ? (
      <div className="desk-nav view-nav" role="group" aria-label="Nội dung hiển thị">
        <button aria-pressed={!desk} onClick={() => setDesk(false)} data-testid="view-result">
          {running ? "Đang tính" : "Kết quả"}
        </button>
        <button aria-pressed={desk} onClick={() => setDesk(true)} data-testid="view-desk">
          Bộ rập
        </button>
      </div>
    ) : null;
  if (desk && tabs)
    return (
      <div className="space-y-4">
        {tabs}
        <div className="nep-fade">
          <OrderPreview />
        </div>
      </div>
    );
  return (
    <div className="space-y-4">
      {tabs}
      {input && !st && !running && !planJob.error && <OrderPreview />}
      {planJob.reconnecting && (
        <div
          className="rounded border border-warn/50 bg-warn-soft p-2 text-[13px] text-warn"
          role="status"
          data-testid="reconnecting"
        >
          <Loader2 size={13} className="mr-1.5 inline animate-spin" />
          {LOST_TEXT}. Lượt tính vẫn chạy trên máy chủ, sẽ nối lại khi có mạng.
        </div>
      )}
      {planJob.error && (
        <div className="rounded border border-bad/50 bg-bad-soft p-3 text-[13px] text-bad" role="alert">
          <b>Lỗi:</b> {planJob.error}
        </div>
      )}
      {failed && (
        <div
          className="rounded border border-bad/50 bg-bad-soft p-3 text-[13.5px]"
          role="alert"
          data-testid="job-error"
        >
          <div className="font-semibold text-bad">
            {early
              ? "Đã dừng, chưa có kết quả"
              : st.status === "infeasible"
                ? "Không có phương án khả thi"
                : "Lỗi khi tính"}
          </div>
          <div className="mt-1 text-bad">{st.error || "Không rõ nguyên nhân."}</div>
          {st.status === "infeasible" && !early && !/lớn hơn khổ vải/.test(st.error ?? "") && (
            <div className="mt-2 text-fg" data-testid="limits-hint">
              Gợi ý: nới giới hạn, hoặc đổi chế độ chiều hướng.
              {typed.length > 0 && (
                <span className="no-print mt-2 flex flex-wrap gap-2">
                  {typed.map((k) => (
                    <button key={k} className="btn btn-sm" onClick={() => rerunWithLimit(k, null)}>
                      Để phần mềm đề xuất {LABEL[k]} rồi tính lại
                    </button>
                  ))}
                </span>
              )}
            </div>
          )}
        </div>
      )}
      {running && st?.status === "queued" && (
        <div className="card p-3 text-[14px]" role="status" data-testid="queued">
          <Loader2 size={15} className="mr-2 inline animate-spin text-accent" />
          Đang xếp hàng
          {st.ahead != null ? `, còn ${st.ahead} lượt tính trước` : ""}. Máy chủ tính lần lượt từng yêu cầu; bấm Dừng để
          hủy.
          <button className="btn btn-danger btn-sm ml-3" onClick={() => planJob.stop()}>
            Hủy
          </button>
        </div>
      )}
      {running && st?.status !== "queued" && (
        <RunPanel st={st} stopping={planJob.stopping} onStop={() => planJob.stop()} total={settings.timeBudget * 60} />
      )}
      {done && !failed && st && (
        <div
          className="-mb-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-[13px] text-muted"
          data-testid="run-panel"
        >
          <Check size={15} className="text-good" />
          <span>
            {st.phase}: tính {fmt(st.elapsed_s, 1)} s, {plans.length} phương án.
          </span>
          <button
            className="inline-flex items-center gap-0.5 text-accent underline"
            onClick={() => setShowLog(!showLog)}
          >
            {showLog ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
            Nhật ký
          </button>
          {sel && (
            <>
              <button
                className="btn btn-sm btn-primary ml-auto"
                onClick={() => setExporting(true)}
                data-testid="export-open"
              >
                <Download size={15} />
                Xuất sơ đồ
              </button>
              <Present plan={sel} />
            </>
          )}
        </div>
      )}
      {exporting && sel && (
        <Suspense fallback={null}>
          <ExportDialog plan={sel} onClose={() => setExporting(false)} />
        </Suspense>
      )}
      {done && showLog && st && (
        <div className="card grid gap-3 p-3 md:grid-cols-2">
          <TraceChart trace={st.trace} />
          <LogList st={st} />
        </div>
      )}
      {sel && !running && <Answer plan={sel} />}
      {sel && !running && st && <FoundAt trace={st.trace} />}
      {sel && !running && <PlanInsights plan={sel} />}
      {sel && !running && <EightIndicators plan={sel} />}
      {plans.length > 0 && (
        <div>
          <div className="flex flex-wrap items-center gap-3">
            {done && plans.length < 3 && (
              <Badge kind="warn">
                <AlertTriangle size={12} />
                Chỉ có {plans.length} phương án (đề yêu cầu tối thiểu 3)
              </Badge>
            )}
          </div>
          {running && (
            <details className="compare-details quiet-more">
              <summary>Phương án tạm thời (đang cập nhật)</summary>
              <Compare plans={plans} selectedId={selectedId} onSelect={setSelectedId} edited={edited} />
            </details>
          )}
        </div>
      )}
      {sel && !running && (
        <section className="space-y-2" aria-labelledby="more-h" data-testid="more">
          <h3 id="more-h" className="text-[15px] font-semibold">
            Phân tích thêm
          </h3>
          <div className="more-group">
            <CostCard plan={sel} />
            {st?.decisions?.items?.length ? (
              <Suspense fallback={null}>
                <AiLearning st={st} />
              </Suspense>
            ) : null}
            <div className="more-row">
              <Disclosure title="Bảng số liệu chi tiết" summary="so sánh mọi phương án trong một bảng">
                <div className="pt-2">
                  <Compare plans={plans} selectedId={selectedId} onSelect={setSelectedId} edited={edited} />
                </div>
              </Disclosure>
            </div>
            <AdvisorSlot />
          </div>
        </section>
      )}
      {!running && <ScenarioTable />}
      {sel && !running && (
        <div key={sel.id} className="nep-fade">
          <PlanDetail plan={sel} />
        </div>
      )}
    </div>
  );
}
