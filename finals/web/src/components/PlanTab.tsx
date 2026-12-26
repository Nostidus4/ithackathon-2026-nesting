import { useEffect, useMemo } from "react";
import { AlertTriangle, Check, Loader2, Play, Square, X } from "lucide-react";
import clsx from "clsx";
import { useApp } from "../store";
import type { JobState, Plan } from "../types";
import { Badge, fmt } from "./ui";
import { TraceChart } from "./TraceChart";
import { PlanDetail } from "./PlanDetail";

function RunPanel({ st, stopping, onStop, total }: { st: JobState | null; stopping: boolean; onStop: () => void; total: number }) {
  const pct = Math.round((st?.progress ?? 0) * 100); const running = !st || st.status === "running" || st.status === "queued";
  return (
    <div className="card p-3" data-testid="run-panel">
      <div className="mb-2 flex flex-wrap items-center gap-3">
        <div className="flex items-center gap-2 text-[14px] font-semibold">{running ? <Loader2 size={16} className="animate-spin text-accent" /> : st && (st.status === "error" || st.status === "infeasible") ? <X size={16} className="text-bad" /> : <Check size={16} className="text-good" />}{st?.phase || "Đang gửi yêu cầu..."}</div>
        <div className="num text-[13px] text-muted">Đã chạy <b className="text-fg">{fmt(st?.elapsed_s ?? 0, 1)} s</b> / tối đa {total} s</div>
        <div className="ml-auto">{running && <button className="btn btn-danger" onClick={onStop} disabled={stopping || !st} data-testid="stop"><Square size={13} fill="currentColor" />{stopping ? "Đang dừng..." : "Dừng và lấy kết quả tốt nhất"}</button>}</div>
      </div>
      <div className="mb-3 h-1.5 w-full overflow-hidden rounded bg-line"><div className="h-full bg-accent transition-all duration-500" style={{ width: `${pct}%` }} /></div>
      <div className="grid gap-3 md:grid-cols-2">
        <div><div className="h-sec mb-1">Hiệu suất tốt nhất theo thời gian</div><TraceChart trace={st?.trace ?? []} total={Math.min(total, Math.max(st?.elapsed_s ?? 1, 10))} /></div>
        <div><div className="h-sec mb-1">Nhật ký</div>
          <ol className="scroll-thin h-[150px] overflow-auto rounded border border-line bg-surface2 p-2 font-mono text-[12px] leading-relaxed" aria-label="Nhật ký">
            {(st?.log ?? []).map((l, i) => <li key={i}><span className="text-muted">[{l.t.toFixed(1)}s]</span> {l.msg}</li>)}
            {!st && <li className="text-muted">Chờ máy chủ...</li>}
          </ol></div>
      </div>
    </div>
  );
}

function Compare({ plans, selectedId, onSelect, edited }: { plans: Plan[]; selectedId: string | null; onSelect: (id: string) => void; edited: Set<string> }) {
  return (
    <div className="card overflow-x-auto" data-testid="compare">
      <table className="tbl">
        <thead><tr><th>Phương án</th><th className="text-right">Hiệu suất (%)</th><th className="text-right">Tổng vải (m)</th><th className="text-right">Sơ đồ</th><th className="text-right">Bàn trải</th><th className="text-right">Định mức (m/sp)</th><th className="text-right">Vải thừa (m)</th><th>Hợp lệ</th></tr></thead>
        <tbody>
          {plans.map((p) => (
            <tr key={p.id} onClick={() => onSelect(p.id)} tabIndex={0} onKeyDown={(e) => e.key === "Enter" && onSelect(p.id)} data-testid="plan-row"
              className={clsx("cursor-pointer", p.id === selectedId ? "bg-accent-soft" : "hover:bg-surface2", p.recommended && "shadow-[inset_3px_0_0_var(--good)]")}>
              <td><span className="font-semibold">{p.name}</span> {p.recommended && <Badge kind="good">Đề xuất</Badge>} {edited.has(p.id) && <Badge kind="warn">Đã chỉnh</Badge>}</td>
              <td className="num text-right font-semibold">{fmt(p.metrics.efficiency)}</td><td className="num text-right">{fmt(p.metrics.total_fabric_m)}</td>
              <td className="num text-right">{p.metrics.n_markers}</td><td className="num text-right">{p.metrics.n_spreads}</td><td className="num text-right">{fmt(p.metrics.consumption_avg_m, 4)}</td><td className="num text-right">{fmt(p.metrics.waste_m)}</td>
              <td>{p.validation.ok ? <span className="inline-flex items-center gap-1 text-good"><Check size={14} />Hợp lệ</span> : <span className="inline-flex items-center gap-1 text-bad"><X size={14} />{p.validation.errors.length} lỗi</span>}</td>
            </tr>))}
        </tbody>
      </table>
    </div>
  );
}

export function PlanTab() {
  const { input, buildRequest, planJob, plans, selectedId, setSelectedId, edited, limitErrors, settings } = useApp();
  const st = planJob.state; const running = planJob.busy;
  useEffect(() => { if (plans.length && !plans.some((p) => p.id === selectedId)) setSelectedId((plans.find((p) => p.recommended) ?? plans[0]).id); }, [plans, selectedId, setSelectedId]);
  const sel = useMemo(() => plans.find((p) => p.id === selectedId) ?? null, [plans, selectedId]);
  const blocked = !input ? "Hãy nạp dữ liệu đầu vào ở cột bên trái." : Object.keys(limitErrors).length ? "Giá trị giới hạn nhập chưa hợp lệ." : null;
  const run = () => { const r = buildRequest("plan"); if (r) { setSelectedId(null); void planJob.start(r); } };
  const done = st && !running;
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <button className="btn btn-primary !px-4 !py-2 text-[14px]" onClick={run} disabled={!!blocked || running} data-testid="run"><Play size={15} fill="currentColor" />Lập kế hoạch cắt</button>
        {blocked && <span className="text-[13px] text-muted">{blocked}</span>}
        {!blocked && !st && !running && <span className="text-[13px] text-muted">Thời gian tối đa {settings.timeBudget} phút. Phần mềm sẽ đề xuất tối thiểu 3 phương án và chọn phương án hiệu suất cao nhất.</span>}
      </div>
      {planJob.error && <div className="rounded border border-bad/50 bg-bad-soft p-3 text-[13px] text-bad" role="alert"><b>Lỗi:</b> {planJob.error}</div>}
      {st && (st.status === "error" || st.status === "infeasible") && (
        <div className="rounded border border-bad/50 bg-bad-soft p-3 text-[13px] text-bad" role="alert" data-testid="job-error"><b>{st.status === "infeasible" ? "Không có phương án khả thi: " : "Lỗi khi tính: "}</b>{st.error || "Không rõ nguyên nhân."}
          {st.status === "infeasible" && <div className="mt-1 text-muted">Thử nới giới hạn (chiều dài bàn cắt, số bộ, số lớp) hoặc chuyển chế độ chiều hướng.</div>}</div>)}
      {(running || st) && <RunPanel st={st} stopping={planJob.stopping} onStop={() => planJob.stop()} total={settings.timeBudget * 60} />}
      {plans.length > 0 && (
        <>
          <div>
            <div className="mb-1.5 flex items-center gap-2"><h2 className="h-sec">{running ? "Phương án tạm thời (đang cập nhật)" : "So sánh phương án"}</h2>
              {done && plans.length < 3 && <Badge kind="warn"><AlertTriangle size={12} />Chỉ có {plans.length} phương án (đề yêu cầu tối thiểu 3)</Badge>}</div>
            <Compare plans={plans} selectedId={selectedId} onSelect={setSelectedId} edited={edited} />
          </div>
          {sel && <PlanDetail plan={sel} key={sel.id} />}
        </>
      )}
      {!st && !running && !planJob.error && (
        <div className="card flex flex-col items-center gap-1 px-6 py-14 text-center text-muted"><div className="text-[15px] font-medium text-fg">Chưa có kế hoạch cắt</div><div className="max-w-md text-[13px]">Chọn bộ dữ liệu, chiều hướng giác và giới hạn ở cột bên trái, rồi bấm Lập kế hoạch cắt.</div></div>)}
    </div>
  );
}
