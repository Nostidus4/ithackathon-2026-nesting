import { useEffect, useMemo, useRef, useState } from "react";
import { AlertTriangle, Check, ChevronDown, ChevronRight, Loader2, Square, X } from "lucide-react";
import clsx from "clsx";
import { useApp } from "../store";
import { api } from "../api";
import { checkInput } from "../inputCheck";
import type { JobState, Plan, SampleInfo } from "../types";
import { Badge, fmt, fmtInt } from "./ui";
import { TraceChart } from "./TraceChart";
import { PlanDetail } from "./PlanDetail";
import { Answer, ScenarioTable } from "./Answer";
import { MarkerViewer } from "./MarkerViewer";
import { fitSummary, useUx } from "../ux";
import { sum } from "../metrics";

function LogList({ st, h = "h-[150px]" }: { st: JobState | null; h?: string }) {
  const ref = useRef<HTMLOListElement>(null); const n = st?.log.length ?? 0;
  useEffect(() => { const el = ref.current; if (el) el.scrollTop = el.scrollHeight; }, [n]);
  return (
    <ol ref={ref} className={clsx("scroll-thin overflow-auto rounded border border-line bg-surface2 p-2 font-mono text-[12px] leading-relaxed", h)} aria-label="Nhật ký" aria-live="polite">
      {(st?.log ?? []).map((l, i, a) => <li key={i} className={i === a.length - 1 ? "font-semibold text-fg" : "text-muted"}><span>[{l.t.toFixed(1)}s]</span> {l.msg}</li>)}
      {!st && <li className="text-muted">Chờ máy chủ...</li>}
    </ol>);
}

function RunPanel({ st, stopping, onStop, total, plansSoFar }: { st: JobState | null; stopping: boolean; onStop: () => void; total: number; plansSoFar: number }) {
  const pct = Math.round((st?.progress ?? 0) * 100); const elapsed = st?.elapsed_s ?? 0;
  const best = st?.trace.length ? st.trace[st.trace.length - 1].efficiency : null; const pv = st?.preview;
  const { input } = useApp();
  return (
    <div className="card p-3" data-testid="run-panel" role="status" aria-live="off">
      <div className="mb-2 flex flex-wrap items-center gap-x-5 gap-y-2">
        <div className="flex items-center gap-2 text-[15px] font-semibold"><Loader2 size={17} className="animate-spin text-accent" />{st?.phase || "Đang gửi yêu cầu..."}</div>
        <div className="num text-[13px] text-muted">Đã chạy <b className="text-fg">{fmt(elapsed, 0)} s</b>, tối đa {fmtInt(total)} s ({pct}%)</div>
        <button className="btn btn-danger ml-auto" onClick={onStop} disabled={stopping || !st} data-testid="stop"><Square size={13} fill="currentColor" />{stopping ? "Đang dừng..." : "Dừng, giữ kết quả tốt nhất"}</button>
      </div>
      <div className="mb-3 h-2 w-full overflow-hidden rounded bg-line" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}><div className="h-full bg-accent transition-all duration-500" style={{ width: `${pct}%` }} /></div>
      <div className="mb-2 flex flex-wrap items-end gap-x-8 gap-y-1">
        <div><div className="h-sec">Hiệu suất tốt nhất hiện có</div><div className="num text-[38px] font-semibold leading-tight">{best == null ? "–" : fmt(best)}<span className="ml-1 text-[16px] font-normal text-muted">%</span></div></div>
        <div><div className="h-sec">Phương án đã có</div><div className="num text-[38px] font-semibold leading-tight">{plansSoFar}</div></div>
      </div>
      {pv && input && pv.placements.length > 0 && (
        <div className="mb-3" data-testid="preview">
          <div className="mb-1 flex flex-wrap items-baseline justify-between gap-2"><span className="h-sec">Sơ đồ đang giác (bản tạm, cập nhật theo thời gian)</span>
            <span className="num text-[13px] text-muted">{Object.entries(pv.counts).filter(([, n]) => n > 0).map(([s, n]) => `${s} x${n}`).join(" · ")} · dài <b className="text-fg">{fmt(pv.length_mm / 1000)} m</b> · hiệu suất sơ đồ này <b className="text-fg">{fmt(pv.efficiency)}%</b></span></div>
          <MarkerViewer className="h-[clamp(240px,calc(100vh-420px),520px)]" placements={pv.placements} W={input.W} length={pv.length_mm} colorBy="size" labels live compact fitKey={Math.round(pv.length_mm / 200)} />
        </div>)}
      <div className="grid gap-4 lg:grid-cols-2">
        <div><div className="h-sec mb-1">Hiệu suất theo thời gian</div><TraceChart trace={st?.trace ?? []} total={Math.min(total, Math.max(elapsed, 10))} /></div>
        <div><div className="h-sec mb-1">Nhật ký</div><LogList st={st} h="h-[130px]" /></div>
      </div>
    </div>
  );
}

function Compare({ plans, selectedId, onSelect, edited }: { plans: Plan[]; selectedId: string | null; onSelect: (id: string) => void; edited: Set<string> }) {
  const minFab = Math.min(...plans.map((p) => p.metrics.total_fabric_m));
  return (
    <div className="card overflow-x-auto" data-testid="compare">
      <table className="tbl">
        <thead><tr><th>Phương án</th><th className="text-right">Hiệu suất (%)</th><th className="text-right">Tổng vải (m)</th><th className="text-right">Hơn phương án ít vải nhất (m)</th><th className="text-right">Sơ đồ</th><th className="text-right">Bàn trải</th><th className="text-right">Định mức (m/sp)</th><th className="text-right">Vải thừa (m)</th><th>Vừa bàn cắt</th><th>Hợp lệ</th></tr></thead>
        <tbody>
          {plans.map((p) => { const f = fitSummary(p); const d = p.metrics.total_fabric_m - minFab; return (
            <tr key={p.id} onClick={() => onSelect(p.id)} tabIndex={0} onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), onSelect(p.id))} data-testid="plan-row" aria-selected={p.id === selectedId}
              className={clsx("cursor-pointer", p.id === selectedId ? "bg-accent-soft" : "hover:bg-surface2", p.recommended && "shadow-[inset_3px_0_0_var(--good)]")}>
              <td><span className="font-semibold">{p.name}</span> {p.recommended && <Badge kind="good">Đề xuất</Badge>} {edited.has(p.id) && <Badge kind="warn">Đã chỉnh</Badge>}</td>
              <td className="num text-right font-semibold">{fmt(p.metrics.efficiency)}</td>
              <td className="num text-right">{fmt(p.metrics.total_fabric_m)}</td>
              <td className="num text-right">{d === 0 ? <span className="text-good">ít nhất</span> : <>+{fmt(d)}</>}</td>
              <td className="num text-right">{p.metrics.n_markers}</td><td className="num text-right">{p.metrics.n_spreads}</td><td className="num text-right">{fmt(p.metrics.consumption_avg_m, 4)}</td><td className="num text-right">{fmt(p.metrics.waste_m)}</td>
              <td className="whitespace-nowrap">{f.table == null ? "–" : f.ok ? <span className="inline-flex items-center gap-1 text-good"><Check size={14} />Vừa</span> : <span className="inline-flex items-center gap-1 text-bad"><X size={14} />{f.bad.length} sơ đồ vượt</span>}</td>
              <td className="whitespace-nowrap">{p.validation.ok ? <span className="inline-flex items-center gap-1 text-good"><Check size={14} />Hợp lệ</span> : <span className="inline-flex items-center gap-1 text-bad"><X size={14} />{p.validation.errors.length} lỗi</span>}</td>
            </tr>); })}
        </tbody>
      </table>
    </div>
  );
}

function QuickStart() {
  const { loadInput } = useApp(); const [samples, setSamples] = useState<SampleInfo[]>([]); const [err, setErr] = useState<string | null>(null);
  useEffect(() => { api.samples().then(setSamples).catch((e) => setErr(e.message)); }, []);
  const pick = async (n: string) => { try { const r = checkInput(await api.sample(n)); if (r.input) loadInput(r.input, n); else setErr(r.errors.join(" ")); } catch (e) { setErr((e as Error).message); } };
  const steps = ["Nạp dữ liệu: chọn bộ mẫu hoặc thả file JSON của bạn ở cột bên trái.", "Chọn chiều hướng giác. Số bộ, chiều dài bàn cắt và số lớp có thể để phần mềm đề xuất, hoặc tự nhập.", "Bấm Lập kế hoạch cắt. Kết quả có thể xem ngay, bấm Dừng bất kỳ lúc nào để giữ kết quả tốt nhất."];
  return (
    <div className="card max-w-[760px] p-5" data-testid="empty">
      <h2 className="text-[17px] font-semibold">Lập kế hoạch cắt trong ba bước</h2>
      <ol className="mt-3 space-y-2">{steps.map((s, i) => <li key={i} className="flex gap-3 text-[14px]"><span className="num flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent text-[12.5px] font-semibold text-white">{i + 1}</span><span>{s}</span></li>)}</ol>
      <div className="mt-4 border-t border-line pt-3">
        <div className="mb-1.5 text-[13px] text-muted">Muốn xem thử ngay, chọn một bộ dữ liệu mẫu:</div>
        <div className="flex flex-wrap gap-1.5">{samples.map((s) => <button key={s.name} className="btn" onClick={() => pick(s.name)}>{s.name}<span className="font-normal text-muted">khổ {s.W} mm, {fmtInt(sum(Object.values(s.order)))} sp</span></button>)}
          {samples.length === 0 && <span className="text-[13px] text-muted">{err ? "Không tải được danh sách mẫu: " + err : "Đang tải danh sách mẫu..."}</span>}</div>
      </div>
    </div>
  );
}

export function PlanTab() {
  const { input, planJob, plans, selectedId, setSelectedId, edited, settings, limitErrors } = useApp(); const { rerunWithLimit } = useUx();
  const st = planJob.state; const running = planJob.busy; const [showLog, setShowLog] = useState(false);
  useEffect(() => { if (plans.length && !plans.some((p) => p.id === selectedId)) setSelectedId((plans.find((p) => p.recommended) ?? plans[0]).id); }, [plans, selectedId, setSelectedId]);
  const sel = useMemo(() => plans.find((p) => p.id === selectedId) ?? null, [plans, selectedId]);
  const done = st && !running; const failed = st && (st.status === "error" || st.status === "infeasible");
  const typed = (["max_length", "max_sets", "max_layers"] as const).filter((k) => !settings.limits[k].auto);
  const LABEL = { max_length: "chiều dài bàn cắt", max_sets: "số bộ tối đa", max_layers: "số lớp tối đa" };
  void limitErrors;
  return (
    <div className="space-y-4">
      {!input && !running && !st && <QuickStart />}
      {input && !st && !running && !planJob.error && (
        <div className="card max-w-[760px] p-5" data-testid="ready"><h2 className="text-[16px] font-semibold">Đã nạp dữ liệu, sẵn sàng tính</h2>
          <p className="mt-1 text-[13.5px] text-muted">Kiểm tra chiều hướng giác và giới hạn ở cột bên trái, rồi bấm <b className="text-fg">Lập kế hoạch cắt</b>. Thời gian tối đa {settings.timeBudget} phút; phần mềm đề xuất tối thiểu 3 phương án và chọn phương án hiệu suất cao nhất.</p></div>)}
      {planJob.error && <div className="rounded border border-bad/50 bg-bad-soft p-3 text-[13px] text-bad" role="alert"><b>Lỗi:</b> {planJob.error}</div>}
      {failed && (
        <div className="rounded border border-bad/50 bg-bad-soft p-3 text-[13.5px]" role="alert" data-testid="job-error">
          <div className="font-semibold text-bad">{st.status === "infeasible" ? "Không có phương án khả thi" : "Lỗi khi tính"}</div>
          <div className="mt-1 text-bad">{st.error || "Không rõ nguyên nhân."}</div>
          {st.status === "infeasible" && <div className="mt-2 text-fg">Gợi ý: nới giới hạn, hoặc đổi chế độ chiều hướng.{typed.length > 0 && <span className="no-print mt-2 flex flex-wrap gap-2">{typed.map((k) => <button key={k} className="btn btn-sm" onClick={() => rerunWithLimit(k, null)}>Để phần mềm đề xuất {LABEL[k]} rồi tính lại</button>)}</span>}</div>}
        </div>)}
      {running && st?.status === "queued" && <div className="card p-3 text-[14px]" role="status" data-testid="queued"><Loader2 size={15} className="mr-2 inline animate-spin text-accent" />Đang xếp hàng{st.ahead != null ? `, còn ${st.ahead} lượt tính trước` : ""}. Máy chủ tính lần lượt từng yêu cầu; bấm Dừng để hủy.<button className="btn btn-danger btn-sm ml-3" onClick={() => planJob.stop()}>Hủy</button></div>}
      {running && st?.status !== "queued" && <RunPanel st={st} stopping={planJob.stopping} onStop={() => planJob.stop()} total={settings.timeBudget * 60} plansSoFar={plans.length} />}
      {done && !failed && st && (
        <div className="flex flex-wrap items-center gap-3 text-[13px] text-muted" data-testid="run-panel">
          <Check size={15} className="text-good" /><span>{st.phase}: tính {fmt(st.elapsed_s, 1)} s, {plans.length} phương án.</span>
          <button className="inline-flex items-center gap-0.5 text-accent underline" onClick={() => setShowLog(!showLog)}>{showLog ? <ChevronDown size={14} /> : <ChevronRight size={14} />}Nhật ký và đồ thị</button>
        </div>)}
      {done && showLog && st && <div className="card grid gap-3 p-3 md:grid-cols-2"><TraceChart trace={st.trace} /><LogList st={st} /></div>}
      {sel && !running && <Answer plan={sel} />}
      {plans.length > 0 && (
        <div>
          <div className="mb-1.5 flex flex-wrap items-center gap-3"><h2 className="h-sec">{running ? "Phương án tạm thời (đang cập nhật)" : `So sánh ${plans.length} phương án`}</h2>
            {done && plans.length < 3 && <Badge kind="warn"><AlertTriangle size={12} />Chỉ có {plans.length} phương án (đề yêu cầu tối thiểu 3)</Badge>}
            </div>
          <Compare plans={plans} selectedId={selectedId} onSelect={setSelectedId} edited={edited} />
        </div>)}
      {!running && <ScenarioTable />}
      {sel && !running && <PlanDetail plan={sel} key={sel.id} />}
    </div>
  );
}
