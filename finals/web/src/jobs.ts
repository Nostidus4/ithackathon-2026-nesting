import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api";
import { navigate } from "./nav";
import type { JobRequest, JobState } from "./types";

const TERMINAL = new Set(["done", "error", "infeasible"]);
export const isTerminal = (s: JobState | null) => !!s && TERMINAL.has(s.status);

/** Poll a job until it reaches a terminal state (about 1 s interval). */
export async function runJob(req: JobRequest | string, onState: (s: JobState) => void, cancelled: () => boolean, onId?: (id: string) => void): Promise<JobState> {
  const job_id = typeof req === "string" ? req : (await api.startJob(req)).job_id; onId?.(job_id);   // a string = attach to a job that is already running
  let fails = 0; let delay = typeof req === "string" ? 0 : 350;
  for (;;) {
    await new Promise((r) => setTimeout(r, delay)); delay = 1000;
    if (cancelled()) throw new Error("cancelled");
    try {
      const s = await api.job(job_id); fails = 0; onState(s); if (TERMINAL.has(s.status)) return s;
    } catch (e) { if (++fails >= 4) throw e; }
  }
}

export interface JobHandle {
  state: JobState | null; error: string | null; busy: boolean; stopping: boolean;
  start: (req: JobRequest) => Promise<JobState | null>; attach: (id: string) => Promise<JobState | null>; jobId: () => string | null; stop: () => Promise<void>; reset: () => void; load: (s: JobState) => void;
}
/** Keep unchanged parts of a polled state as the same objects, so memoised children do not re-render every second. */
const sig = (p: { id: string; metrics: { total_fabric_m: number; efficiency: number }; markers: { length_mm: number; efficiency: number; placements: unknown[] }[] }) =>
  p.id + "|" + p.metrics.total_fabric_m + "|" + p.metrics.efficiency + "|" + p.markers.map((m) => m.length_mm + ":" + m.efficiency + ":" + m.placements.length).join(",");
export function share(prev: JobState | null, next: JobState): JobState {
  if (!prev || prev.job_id !== next.job_id) return next;
  const old = new Map(prev.plans.map((p) => [sig(p), p]));
  const plans = next.plans.map((p) => old.get(sig(p)) ?? p);
  const pv = next.preview && prev.preview && next.preview.length_mm === prev.preview.length_mm && next.preview.efficiency === prev.preview.efficiency && next.preview.placements.length === prev.preview.placements.length ? prev.preview : next.preview;
  return { ...next, plans: plans.every((p, i) => p === prev.plans[i]) && plans.length === prev.plans.length ? prev.plans : plans, preview: pv };
}

export function useJob(): JobHandle {
  const [state, setState] = useState<JobState | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false); const [stopping, setStopping] = useState(false);
  const token = useRef(0); const jobId = useRef<string | null>(null); const busyRef = useRef(false);
  useEffect(() => () => { token.current++; }, []);
  const start = useCallback(async (req: JobRequest | string) => {
    const old = jobId.current; const was = busyRef.current; if (old && was) void api.stop(old).catch(() => {});   // a new run replaces the one in progress: free the server
    const my = ++token.current; setState(null); setError(null); setBusy(true); busyRef.current = true; setStopping(false); jobId.current = null;
    try {
      const s = await runJob(req, (st) => { if (token.current === my) setState((prev) => share(prev, st)); }, () => token.current !== my, (id) => { jobId.current = id; });
      if (token.current === my) { busyRef.current = false; if (s && (s as JobState).status === "done") navigate(() => setBusy(false), "forward", "marker"); else setBusy(false); }
      return s;
    } catch (e) {
      if (token.current === my) { if ((e as Error).message !== "cancelled") setError((e as Error).message); setBusy(false); busyRef.current = false; }
      return null;
    }
  }, []);
  const stop = useCallback(async () => {
    if (!jobId.current) return; setStopping(true);
    try { const s = await api.stop(jobId.current); setState(s); } catch (e) { setError((e as Error).message); }
  }, []);
  const reset = useCallback(() => { if (busyRef.current && jobId.current) void api.stop(jobId.current).catch(() => {});
    token.current++; busyRef.current = false; jobId.current = null; setState(null); setError(null); setBusy(false); setStopping(false); }, []);
  const load = useCallback((s: JobState) => { token.current++; jobId.current = s.job_id; busyRef.current = false; setState(s); setError(null); setBusy(false); setStopping(false); }, []);
  const attach = useCallback((id: string) => start(id as unknown as JobRequest), [start]);
  const getId = useCallback(() => jobId.current, []);
  return { state, error, busy, stopping, start, attach, jobId: getId, stop, reset, load };
}
