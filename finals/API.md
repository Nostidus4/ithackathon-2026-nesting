# API contract (server FastAPI, port 8700; web app served from finals/web/dist at "/")
Interactive docs (OpenAPI): `/api/docs`, schema `/api/openapi.json`. Configuration: environment variables, see `server/settings.py` and README.
All lengths mm unless the name says otherwise. `Input` = exam JSON {W, order, pieces}. Sizes: S,M,L,XL. Coordinates: x along the cloth, y across (0..W), origin bottom-left.

GET  /api/samples                 -> [{name, W, order}]
GET  /api/samples/{name}          -> Input
POST /api/validate  {input, result, mode, limits, piece_rot?} -> Validation
POST /api/jobs      JobRequest    -> {job_id}
GET  /api/jobs/{id}               -> JobState (poll every ~1 s)
POST /api/jobs/{id}/stop          -> JobState   (stop early, keep the best result so far; status goes to "done")
GET  /api/jobs?limit=20           -> JobSummary[]  (history of everybody, newest first, no geometry; 403 unless CUTPLAN_PUBLIC_HISTORY=1; the server keeps the last 100 jobs)
GET  /api/jobs/{id}/export?plan=P1 -> result file (exam 3.2: {markers, placements}); plan defaults to the recommended one
GET  /api/health                  -> {status: "ok"|"degraded", version, engine_present, cores, queue_length, running, max_queued, stored_jobs, uptime_s}
JobSummary = {job_id, name, kind, status, outcome, settings: {mode, limits, time_budget_s}, efficiency (%) | null, total_fabric_m | null, n_markers | null, elapsed_s, created_at, finished_at}   // times: unix seconds

JobRequest = {
  kind: "plan" | "marker" | "renest",
  input: Input, name: string,
  mode: "one_way" | "per_set" | "free",
  piece_rot?: [{size, id, angle: 0|180}],      // free mode only; pieces not listed are chosen by the software
  limits: {max_layers: int|null, max_sets: int|null, max_length: number|null},   // null = software proposes
  time_budget_s: number,
  counts?: {S:int,...} | null,                  // kind=marker: sets per size on the marker; null = software proposes
  placements?: Placement[],                     // kind=renest: current marker layout, all pieces
  locked?: int[]                                // kind=renest: indices into placements that must not move
}
JobState = {
  job_id, kind, status: "queued"|"running"|"done"|"error"|"infeasible", error?: string,
  phase: string (Vietnamese, for display), progress: 0..1, elapsed_s,
  log: [{t, msg}],                              // Vietnamese messages
  trace: [{t, efficiency}],                     // best whole-order efficiency (%) over time
  plans: Plan[],                                // best first; may be non-empty while running; kind=marker/renest: exactly one plan with one marker
  ahead: int,                                   // while status="queued": jobs that run before this one (the running job counts); else 0. The server runs one job at a time, in arrival order
  preview: {counts, length_mm, efficiency (%), placements: Placement[]} | null,   // the marker improved most recently (kind=plan: the size mix the planner just improved; marker/renest: the best layout so far); refreshed at most once per second
  mixes: [{counts, sets, length_mm, efficiency (%), mm_per_set, chosen: bool}] | null   // kind=marker with counts=null only: every size mix nested in this run (real numbers from the exploration), best efficiency first
}
Stop on a queued job cancels it at once (status "error", error "Đã hủy trước khi bắt đầu tính."). Stop on a running job keeps the best result so far (status "done"), or "infeasible" when nothing valid exists yet.
kind=renest: `placements` may lack pieces the user deleted; for every set_id present the software places the missing pieces itself (appended past the right end, then packed by the engine). Pieces in `locked` keep their exact coordinates. Sets whose pieces were all deleted are dropped.
Errors (all `detail` strings are Vietnamese):
- 400 malformed body or value out of bounds, e.g. "Dữ liệu không hợp lệ. input.W: phải lớn hơn 0"; an extra `errors: [{loc, type}]` lists the fields. 422 when the body is not JSON. 413 body over 8 MB.
- 404 unknown job id (never created, or older than the last 100 jobs). 429 queue full or too many active jobs for one client (default 3 queued/running per client, 12 waiting in total): show `detail` and retry later.
- Bounds: W <= 20000 mm; sizes S/M/L/XL only; order <= 1,000,000 per size; <= 400 piece entries, <= 2000 vertices each, quantity 1..200; max_layers <= 10000, max_sets <= 1000; counts <= 1000 per size; time_budget_s 5..900 (server setting); <= 6000 placements for renest.
Jobs are saved in SQLite (`finals/var/jobs.db`): after a restart GET /api/jobs/{id} still returns finished jobs. A job that was queued or running during the restart is reported with `interrupted: true`, `outcome: "interrupted"`: status "done" with the last best marker as the plan (kinds marker and renest, when one was saved), otherwise status "error" with a message.
Queue: one optimisation runs at a time on the whole machine, the others wait in arrival order. While queued, `ahead` (running job counts), `queue_position` (1 = next), `queue_length` and `wait_estimate_s` are filled. A running job saved every ~5 s; engine processes are killed on stop and on server shutdown.
Optional fields added to JobState (existing clients can ignore them): `outcome` ("completed"|"stopped"|"cancelled"|"interrupted"), `interrupted`, `queue_position`, `queue_length`, `wait_estimate_s`, `time_budget_s`.
Plan = {
  id, name, description, recommended: bool,
  markers: [{marker_id, counts: {S,M,L,XL}, spreads: int[], layers: int, length_mm, efficiency (%), placements: Placement[]}],
  metrics: {n_markers, n_spreads, total_fabric_m, efficiency (%), consumption_avg_m, consumption_by_size: {S: m,...}, waste_m, time_min},
  suggested: {max_layers, max_sets, max_length}, // values used; entries typed by the user are echoed
  suggested_source: {max_layers: "user"|"auto", max_sets: ..., max_length: ...},
  validation: Validation
}
Placement = {marker_id, set_id, size, piece_id, vertices: [[x,y],...], rotation: 0|180}   // `rotation` is extra; strip it from the exported file
Validation = {ok: bool, errors: [{code, message (Vietnamese), marker_id?, set_id?, piece_index?}], max_overlap_mm, max_outside_mm}
Exported result file (exam section 3.2/3.3) = {markers:[{marker_id, spreads}], placements:[{marker_id,set_id,size,piece_id,vertices}]}

## kind = "table_curve" (table length advisor)
Request = a plan request (`input`, `mode`, `piece_rot`, `limits`) with `kind: "table_curve"` and two optional fields: `lengths: number[]` (mm, up to 12; omitted = 5 to 7 lengths chosen automatically: where 1, 2, 3 sets of the largest size start to fit, the current table and a few around it, never below what one set needs) and `from_job_id` (a finished job; its table length is the current one). `limits.max_length` = the current table. `time_budget_s` defaults to 75 for this kind. One job in the normal queue; stoppable (`POST .../stop`), the points already computed stay.
While running and when done, `state.curve` holds (points appear one by one, `pending_mm` are lengths still to compute, they have no value):
```
curve = {current_mm, current_source: "user"|"job"|"auto", min_single_set_mm, thresholds: [{sets, length_mm, measured}], noise_points: 0.3,
         points: [{length_mm, status: "ok"|"infeasible", efficiency (%), fabric_m, longest_marker_mm, n_markers, n_spreads, valid (independent validator),
                   source: "measured"|"floor"|"none", note?}],
         pending_mm: number[], running_mm: number|null, reference_job: {job_id, efficiency, fabric_m, max_length_mm}|null, done: bool,
         recommendation: {text (Vietnamese, rules), worth_changing, recommended_mm, best_mm, delta_points, delta_fabric_m, noise_points}}
```
`source: "measured"` = the planner ran with this length; `"floor"` = guaranteed value re-solved from markers of other runs (stopped early). A length below one set (`status: "infeasible"`) has no value. Efficiency never decreases with length (markers are carried over). A point is a real plan checked by the validator, but it can sit about 1 to 3 points below a dedicated run with the whole budget (measured, see issue #53): treat it as a lower bound. Differences under 0.3 points are noise. `plans` holds the plan at the current length when it was computed.
