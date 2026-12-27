import { lazy, useCallback, useEffect, useRef, useState } from "react";
import { Ruler } from "lucide-react";
import { useApp } from "../store";
import { useJob } from "../jobs";
import { useUx } from "../ux";
import { Button } from "./ui";
import { Lazy, loaders } from "../lazy";
import type { JobRequest } from "../types";

const TableAdvisor = lazy(loaders.advisor);

/** "Bàn dài hơn có lợi không?": runs a table_curve job on demand and shows TableAdvisor (loaded on demand, too). */
export function AdvisorSlot() {
  const { buildRequest, planJob } = useApp();
  const { rerunWithLimit } = useUx();
  const job = useJob();
  const root = useRef<HTMLElement>(null);
  const [asked, setAsked] = useState(false);
  const from = planJob.state?.job_id;
  const ready = !!planJob.state && !planJob.busy && planJob.state.status === "done";
  const start = useCallback(() => {
    const req = buildRequest("table_curve", { time_budget_s: 150 });
    if (!req || !from) return;
    setAsked(true);
    void job.start({ ...req, from_job_id: from } as JobRequest);
  }, [buildRequest, from, job]);
  // a new plan makes the old curve stale
  useEffect(() => {
    setAsked(false);
    job.reset(); /* eslint-disable-next-line react-hooks/exhaustive-deps */
  }, [from]);
  // the sidebar's "Bàn dài hơn có lợi không?" link asks for the same thing
  useEffect(() => {
    const on = () => {
      if (!ready) return;
      if (!asked) start();
      root.current?.scrollIntoView({ behavior: "smooth", block: "center" });
    };
    window.addEventListener("advisor:start", on);
    return () => window.removeEventListener("advisor:start", on);
  });
  if (!ready) return null;
  const st = job.state;
  return (
    <section ref={root} id="advisor" className="card p-4" data-testid="advisor">
      {!asked ? (
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
          <div className="min-w-0 flex-1">
            <h3 className="text-[15px] font-semibold">Chiều dài bàn cắt</h3>
            <p className="text-[13px] text-muted">
              Xem hiệu suất thay đổi thế nào nếu bàn cắt dài hơn hoặc ngắn hơn bàn hiện tại. Phần mềm tính thêm vài độ
              dài, mất khoảng 1 đến 3 phút.
            </p>
          </div>
          <Button variant="secondary" icon={<Ruler size={15} />} onClick={start} data-testid="advisor-start">
            Bàn dài hơn có lợi không?
          </Button>
        </div>
      ) : (
        <Lazy fallback={<div className="h-48" />}>
          <TableAdvisor
            curve={st?.curve}
            running={job.busy}
            onStop={() => job.stop()}
            className="!border-0 !p-0 !shadow-none"
            onUseLength={(mm) => rerunWithLimit("max_length", mm)}
          />
          {(job.error || st?.status === "error" || st?.status === "infeasible") && (
            <div role="alert" className="mt-2 flex flex-wrap items-center gap-3 text-[13px] text-bad">
              <span>{job.error || st?.error || "Chưa tính được. Bạn thử lại nhé."}</span>
              <Button size="sm" onClick={start}>
                Thử lại
              </Button>
            </div>
          )}
        </Lazy>
      )}
    </section>
  );
}
