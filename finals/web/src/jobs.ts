import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api";
import { navigate } from "./nav";
import { ApiError, transient } from "./errors";
import type { JobRequest, JobState } from "./types";

const TERMINAL = new Set(["done", "error", "infeasible"]);
export const isTerminal = (s: JobState | null) => !!s && TERMINAL.has(s.status);

/** Poll a job until it reaches a terminal state (about 1 s interval). */
export const GIVE_UP_AFTER_MS = 60_000; // how long polling keeps trying while the server cannot be reached
export const retryDelay = (fails: number) => Math.min(1000 * 1.6 ** Math.max(0, fails - 1), 8000); // 1 s, 1.6 s, 2.6 s ... at most 8 s
export const LOST_TEXT = "Mất kết nối, đang thử lại";
export async function runJob(
  req: JobRequest | string,
  onState: (s: JobState) => void,
  cancelled: () => boolean,
  onId?: (id: string) => void,
  onLink?: (lost: boolean) => void,
): Promise<JobState> {
  const job_id = typeof req === "string" ? req : (await api.startJob(req)).job_id;
  onId?.(job_id); // a string = attach to a job that is already running
  let fails = 0;
  let since = 0;
  let delay = typeof req === "string" ? 0 : 200;
  let moving = false;
  for (;;) {
    await new Promise((r) => setTimeout(r, delay));
    delay = moving ? 1000 : 300; // quick answers until the first marker is on the screen
    if (cancelled()) throw new Error("cancelled");
    try {
      const s = await api.job(job_id, document.hidden);
      if (fails) onLink?.(false);
      fails = 0;
      moving = !!s.preview || s.elapsed_s > 20 || s.status === "queued";
      onState(s);
      if (TERMINAL.has(s.status)) return s;
    } catch (e) {
      // an answer that will not change (the job was deleted, bad request) ends the wait; a lost connection or a busy server is retried, same job
      if (e instanceof ApiError && e.status === 404)
        throw new ApiError(
          "Lượt tính này không còn trên máy chủ. Có thể nó đã bị xóa từ một tab khác, hoặc bạn đã bấm «Xóa dữ liệu của tôi».",
          404,
        );
      if (!transient(e)) throw e;
      if (!fails) since = Date.now();
      fails++;
      onLink?.(true);
      if (Date.now() - since > GIVE_UP_AFTER_MS)
        throw new Error(
          "Mất kết nối với máy chủ hơn 1 phút. Lượt tính có thể vẫn đang chạy trên máy chủ; hãy tải lại trang để nối lại.",
        );
      delay = retryDelay(fails);
    }
  }
}

/** Ask the server to stop a job nobody wants any more; a lost connection is retried a few times (the server also stops jobs nobody polls). */
export function stopQuietly(id: string, tries = 4) {
  api.stop(id).catch((e) => {
    if (tries > 1 && transient(e)) window.setTimeout(() => stopQuietly(id, tries - 1), 2000);
  });
}

export interface JobHandle {
  state: JobState | null;
  error: string | null;
  busy: boolean;
  stopping: boolean;
  reconnecting: boolean;
  start: (req: JobRequest) => Promise<JobState | null>;
  attach: (id: string) => Promise<JobState | null>;
  jobId: () => string | null;
  stop: () => Promise<void>;
  reset: () => void;
  load: (s: JobState) => void;
}
/** Keep unchanged parts of a polled state as the same objects, so memoised children do not re-render every second. */
const sig = (p: {
  id: string;
  metrics: { total_fabric_m: number; efficiency: number };
  markers: { length_mm: number; efficiency: number; placements: unknown[] }[];
}) =>
  p.id +
  "|" +
  p.metrics.total_fabric_m +
  "|" +
  p.metrics.efficiency +
  "|" +
  p.markers.map((m) => m.length_mm + ":" + m.efficiency + ":" + m.placements.length).join(",");
export function share(prev: JobState | null, next: JobState): JobState {
  if (!prev || prev.job_id !== next.job_id) return next;
  const old = new Map(prev.plans.map((p) => [sig(p), p]));
  const plans = next.plans.map((p) => old.get(sig(p)) ?? p);
  const pv =
    next.preview &&
    prev.preview &&
    next.preview.length_mm === prev.preview.length_mm &&
    next.preview.efficiency === prev.preview.efficiency &&
    next.preview.placements.length === prev.preview.placements.length
      ? prev.preview
      : next.preview;
  return {
    ...next,
    plans: plans.every((p, i) => p === prev.plans[i]) && plans.length === prev.plans.length ? prev.plans : plans,
    preview: pv,
  };
}

export function useJob(): JobHandle {
  const [state, setState] = useState<JobState | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [stopping, setStopping] = useState(false);
  const [reconnecting, setReconnecting] = useState(false);
  const token = useRef(0);
  const jobId = useRef<string | null>(null);
  const busyRef = useRef(false);
  useEffect(
    () => () => {
      token.current++;
    },
    [],
  );
  const start = useCallback(async (req: JobRequest | string) => {
    const old = jobId.current;
    const was = busyRef.current;
    if (old && was) stopQuietly(old); // a new run replaces the one in progress: free the server
    const my = ++token.current;
    setReconnecting(false);
    setState(null);
    setError(null);
    setBusy(true);
    busyRef.current = true;
    setStopping(false);
    jobId.current = null;
    try {
      const s = await runJob(
        req,
        (st) => {
          if (token.current === my) setState((prev) => share(prev, st));
        },
        () => token.current !== my,
        (id) => {
          jobId.current = id;
        },
        (lost) => {
          if (token.current === my) setReconnecting(lost);
        },
      );
      if (token.current === my) {
        busyRef.current = false;
        setReconnecting(false);
        if (s && (s as JobState).status === "done") navigate(() => setBusy(false), "forward", "marker");
        else setBusy(false);
      }
      return s;
    } catch (e) {
      if (token.current === my) {
        if ((e as Error).message !== "cancelled") setError((e as Error).message);
        setBusy(false);
        setReconnecting(false);
        busyRef.current = false;
      }
      return null;
    }
  }, []);
  const stop = useCallback(async () => {
    if (!jobId.current) return;
    setStopping(true);
    try {
      const s = await api.stop(jobId.current);
      setState(s);
    } catch (e) {
      setError((e as Error).message);
    }
  }, []);
  const reset = useCallback(() => {
    if (busyRef.current && jobId.current) stopQuietly(jobId.current);
    setReconnecting(false);
    token.current++;
    busyRef.current = false;
    jobId.current = null;
    setState(null);
    setError(null);
    setBusy(false);
    setStopping(false);
  }, []);
  const load = useCallback((s: JobState) => {
    token.current++;
    jobId.current = s.job_id;
    busyRef.current = false;
    setState(s);
    setError(null);
    setBusy(false);
    setStopping(false);
  }, []);
  const attach = useCallback((id: string) => start(id as unknown as JobRequest), [start]);
  const getId = useCallback(() => jobId.current, []);
  return { state, error, busy, stopping, reconnecting, start, attach, jobId: getId, stop, reset, load };
}
