import type { Input, JobRequest, JobState, SampleInfo, Validation, ResultFile, Mode, Limits, PieceRot } from "./types";

async function j<T>(r: Response): Promise<T> {
  if (!r.ok) {
    let msg = r.statusText; try { const b = await r.json(); msg = b.detail ? (typeof b.detail === "string" ? b.detail : JSON.stringify(b.detail)) : JSON.stringify(b); } catch { /* ignore */ }
    throw new Error(`Máy chủ trả lỗi ${r.status}: ${msg}`);
  }
  return r.json() as Promise<T>;
}
const post = (url: string, body?: unknown) => fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: body === undefined ? undefined : JSON.stringify(body) });
const wrap = async <T,>(p: Promise<Response>): Promise<T> => {
  try { return await j<T>(await p); } catch (e) {
    if (e instanceof TypeError) throw new Error("Không kết nối được máy chủ. Hãy kiểm tra máy chủ đã chạy chưa.");
    throw e;
  }
};
export const api = {
  // index.html starts this request before any script runs (window.__samples); use it once, then fetch normally
  samples: () => { const w = window as unknown as { __samples?: Promise<Response> }; const early = w.__samples; w.__samples = undefined; return wrap<SampleInfo[]>(early ?? fetch("/api/samples")); },
  sample: (name: string) => wrap<Input>(fetch("/api/samples/" + encodeURIComponent(name))),
  validate: (b: { input: Input; result: ResultFile; mode: Mode; limits: Limits; piece_rot?: PieceRot[] }) => wrap<Validation>(post("/api/validate", b)),
  startJob: (b: JobRequest) => wrap<{ job_id: string }>(post("/api/jobs", b)),
  job: (id: string) => wrap<JobState>(fetch("/api/jobs/" + id)),
  stop: (id: string) => wrap<JobState>(post(`/api/jobs/${id}/stop`)),
};
