import { ApiError, NO_CONNECTION, errorOf } from "./errors";
import { localizeValidation } from "./numParse";
import type { Input, JobRequest, JobState, SampleInfo, Validation, ResultFile, Mode, Limits, PieceRot } from "./types";

async function j<T>(r: Response): Promise<T> {
  if (!r.ok) throw await errorOf(r);
  return r.json() as Promise<T>;
}
const post = (url: string, body?: unknown) =>
  fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
const wrap = async <T>(p: Promise<Response>): Promise<T> => {
  try {
    return await j<T>(await p);
  } catch (e) {
    if (e instanceof TypeError || (e instanceof DOMException && (e.name === "TimeoutError" || e.name === "AbortError")))
      throw new ApiError(NO_CONNECTION, 0);
    throw e;
  }
};
const POLL_TIMEOUT_MS = 15_000; // an answer that never comes counts as a lost connection, so the page says so and tries again
export const api = {
  // index.html starts this request before any script runs (window.__samples); use it once, then fetch normally
  samples: () => {
    const w = window as unknown as { __samples?: Promise<Response> };
    const early = w.__samples;
    w.__samples = undefined;
    return wrap<SampleInfo[]>(early ?? fetch("/api/samples"));
  },
  sample: (name: string) => wrap<Input>(fetch("/api/samples/" + encodeURIComponent(name))),
  validate: (b: { input: Input; result: ResultFile; mode: Mode; limits: Limits; piece_rot?: PieceRot[] }) =>
    wrap<Validation>(post("/api/validate", b)).then(localizeValidation),
  // one start at a time per browser: the first one creates the session cookie, and two tabs starting together would otherwise get one each and lose a job
  startJob: (b: JobRequest) => {
    const go = () => wrap<{ job_id: string }>(post("/api/jobs", b));
    return navigator.locks
      ? (navigator.locks.request("cutplan-start", go) as unknown as Promise<{ job_id: string }>)
      : go();
  },
  job: (id: string, hidden = false) =>
    wrap<JobState>(
      fetch("/api/jobs/" + id + (hidden ? "?bg=1" : ""), { signal: AbortSignal.timeout(POLL_TIMEOUT_MS) }),
    ).then(localizeValidation),
  stop: (id: string) => wrap<JobState>(post(`/api/jobs/${id}/stop`)).then(localizeValidation),
};
