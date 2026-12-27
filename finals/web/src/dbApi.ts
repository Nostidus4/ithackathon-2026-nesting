import { ApiError, NO_CONNECTION, errorOf } from "./errors";
import { localizeValidation } from "./numParse";
import type { Input, Placement, Plan, Validation } from "./types";

/** Saved history of this browser (anonymous workspace in a cookie). Same-origin fetches send the cookie by themselves. */
export interface OrderRow {
  order_id: number;
  name: string;
  W: number;
  order: Record<string, number>;
  created_at: number;
  last_used: number;
  n_jobs: number;
  best_efficiency: number | null;
}
export interface JobRow {
  job_id: string;
  name: string;
  kind: string;
  status: string;
  outcome: string | null;
  settings: {
    mode: string;
    limits: { max_layers: number | null; max_sets: number | null; max_length: number | null };
    time_budget_s: number;
  };
  efficiency: number | null;
  total_fabric_m: number | null;
  n_markers: number | null;
  elapsed_s: number;
  created_at: number;
  finished_at: number | null;
  order_id: number;
  order_name: string;
  parent_job_id: string | null;
}
export interface OrderDetail extends OrderRow {
  jobs: JobRow[];
}
export interface PlanRow {
  job_id: string;
  code: string;
  name: string;
  source: "algorithm" | "edited";
  recommended: boolean;
  valid: boolean;
  parent_code: string | null;
  note: string | null;
  shared: boolean;
  created_at: number;
  n_markers: number;
  n_spreads: number;
  total_fabric_m: number;
  efficiency: number;
  consumption_avg_m: number;
  waste_m: number;
  time_min: number;
}
export interface CompareRow extends PlanRow {
  job_name: string;
  job_kind: string;
  job_created_at: number;
  settings: JobRow["settings"];
}
export type SavedPlan = Plan & {
  job_id: string;
  source: "algorithm" | "edited";
  valid: boolean;
  parent_code: string | null;
  note: string | null;
  shared: boolean;
  created_at: number;
};
export interface Shared {
  plan: Plan & { note?: string | null; source?: string };
  order: { name: string; W: number; order: Record<string, number> };
  job: { kind: string; mode: string; limits: JobRow["settings"]["limits"]; created_at: number };
}
export interface Me {
  has_workspace: boolean;
  stored: { orders: number; jobs: number; plans: number; bytes: number };
  saving: boolean;
  limits: { retention_days: number; max_jobs: number; max_bytes: number; max_active_jobs: number };
}

async function call<T>(url: string, init?: RequestInit): Promise<T> {
  let r: Response;
  try {
    r = await fetch(url, init);
  } catch {
    throw new ApiError(NO_CONNECTION, 0);
  }
  if (!r.ok) throw await errorOf(r);
  if (r.status === 204) return undefined as T;
  return r.json() as Promise<T>;
}
const send = (method: string, body?: unknown): RequestInit => ({
  method,
  headers: body === undefined ? undefined : { "Content-Type": "application/json" },
  body: body === undefined ? undefined : JSON.stringify(body),
});
const enc = encodeURIComponent;

export const dbApi = {
  orders: () => call<OrderRow[]>("/api/orders?limit=100"),
  order: (id: number) => call<OrderDetail>("/api/orders/" + id),
  orderInput: (id: number) => call<Input>(`/api/orders/${id}/input`),
  compare: (id: number) => call<{ order: OrderRow; plans: CompareRow[] }>(`/api/orders/${id}/compare?limit=30`),
  renameOrder: (id: number, name: string) => call<OrderRow>("/api/orders/" + id, send("PATCH", { name })),
  deleteOrder: (id: number) => call<void>("/api/orders/" + id, send("DELETE")),
  renameJob: (id: string, name: string) => call<JobRow>("/api/jobs/" + id, send("PATCH", { name })),
  deleteJob: (id: string) => call<void>("/api/jobs/" + id, send("DELETE")),
  jobPlans: (id: string) => call<PlanRow[]>(`/api/jobs/${id}/plans`),
  jobPlan: (id: string, code: string) => call<SavedPlan>(`/api/jobs/${id}/plans/${enc(code)}`).then(localizeValidation),
  saveVersion: (
    id: string,
    code: string,
    b: { markers: { marker_id: number; placements: Placement[] }[]; name?: string; note?: string },
  ) =>
    call<SavedPlan & { validation: Validation }>(`/api/jobs/${id}/plans/${enc(code)}/versions`, send("POST", b)).then(
      localizeValidation,
    ),
  editPlan: (id: string, code: string, b: { name?: string; note?: string }) =>
    call<PlanRow>(`/api/jobs/${id}/plans/${enc(code)}`, send("PATCH", b)),
  deletePlan: (id: string, code: string) => call<void>(`/api/jobs/${id}/plans/${enc(code)}`, send("DELETE")),
  share: (id: string, code: string) =>
    call<{ token: string; path: string }>(`/api/jobs/${id}/plans/${enc(code)}/share`, send("POST")),
  unshare: (id: string, code: string) => call<void>(`/api/jobs/${id}/plans/${enc(code)}/share`, send("DELETE")),
  shared: (token: string) => call<Shared>("/api/shared/" + enc(token)).then(localizeValidation),
  me: () => call<Me>("/api/me"),
  deleteMe: () => call<unknown>("/api/me", send("DELETE")),
};

export const fmtDate = (t: number | null | undefined) =>
  t
    ? new Date(t * 1000).toLocaleString("vi-VN", {
        day: "2-digit",
        month: "2-digit",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      })
    : "–";
export const fmtBytes = (b: number) =>
  b < 1024 ? `${b} B` : b < 1048576 ? `${(b / 1024).toFixed(0)} KB` : `${(b / 1048576).toFixed(1)} MB`;
export const KIND_VN: Record<string, string> = { plan: "Kế hoạch", marker: "Giác theo cỡ", renest: "Giác lại" };
export const MODE_VN: Record<string, string> = { one_way: "Tất cả 1 chiều", per_set: "Mỗi bộ 1 chiều", free: "Tự do" };
