import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api";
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
      const s = await runJob(req, (st) => { if (token.current === my) setState(st); }, () => token.current !== my, (id) => { jobId.current = id; });
      if (token.current === my) { setBusy(false); busyRef.current = false; }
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
