# API contract (server FastAPI, port 8700; web app served from finals/web/dist at "/")
Interactive docs (OpenAPI): `/api/docs`, schema `/api/openapi.json`. Configuration: environment variables, see `server/settings.py` and README.
All lengths mm unless the name says otherwise. `Input` = exam JSON {W, order, pieces}. Sizes: any names, 1 to 12 per order (see "Size names" below). Coordinates: x along the cloth, y across (0..W), origin bottom-left.

GET  /api/samples                 -> [{name, W, order, thumbs:[{id, vertices}]}]   (thumbs: rough outlines for the list only)
GET  /api/samples/{name}          -> Input
POST /api/validate  {input, result, mode, limits, piece_rot?} -> Validation
POST /api/jobs      JobRequest    -> {job_id}
GET  /api/jobs/{id}               -> JobState (poll every ~1 s)
POST /api/jobs/{id}/stop          -> JobState   (stop early, keep the best result so far; status goes to "done")
GET  /api/jobs?limit=20&offset=0&order_id=&kind= -> JobSummary[]  (history of THIS browser's workspace, newest first, no geometry; total in header X-Total-Count)
GET  /api/jobs/{id}/export?plan=P1 -> result file (exam 3.2: {markers, placements}); plan defaults to the recommended one
GET  /api/health                  -> {status: "ok"|"degraded", version, engine_present, cores, queue_length, running, max_queued, stored_jobs, uptime_s}
JobSummary = {job_id, name, kind, status, outcome, settings: {mode, limits, time_budget_s}, efficiency (%) | null, total_fabric_m | null, n_markers | null, elapsed_s, created_at, finished_at, order_id, order_name, parent_job_id}   // times: unix seconds

JobRequest = {
  kind: "plan" | "marker" | "renest",
  input: Input, name: string,
  mode: "one_way" | "per_set" | "free",
  piece_rot?: [{size, id, angle: 0|180}],      // free mode only; pieces not listed are chosen by the software
  limits: {max_layers: int|null, max_sets: int|null, max_length: number|null},   // null = software proposes
  time_budget_s: number,
  counts?: {<size>:int,...} | null,                  // kind=marker: sets per size on the marker; null = software proposes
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
  decisions?: {items: [{t, kind: "fresh"|"merge"|"cont"|"end", mix: {size: sets}, predicted, sd, actual, better, before, after}], counts: {kind: n}, cap}   // kind=plan, finished jobs only; kept in memory for the last 30 finished plan jobs, not in the database: absent after a restart or for old runs. Real log of the online model (Bayesian regression, planner.Model):
                                                // fresh: predicted/sd = its posterior mean and sd of the utilisation (0..1) for that mix just before the engine ran, actual = utilisation of the layout it gave (null: cut or failed), better = the layout was kept.
                                                // merge/cont/end: before/after = marker length in mm before and after (after null: nothing found). `items` keeps the last `cap` jobs, `counts` counts all of them. Nothing is smoothed or filtered.
}
Stop on a queued job cancels it at once (status "error", error "Đã hủy trước khi bắt đầu tính."). Stop on a running job keeps the best result so far (status "done"), or "infeasible" when nothing valid exists yet.
kind=renest: `placements` may lack pieces the user deleted; for every set_id present the software places the missing pieces itself (appended past the right end, then packed by the engine). Pieces in `locked` keep their exact coordinates. Sets whose pieces were all deleted are dropped.
Size names (any file): `order` and `pieces` may spell sizes as letters (S, M, 2XL), numbers (41, "41.5", also JSON numbers in `pieces[].size`) or other text ("Free size", "38-40"), 1 to 12 sizes. The same size may be written differently in `order` and `pieces` and in the other fields that carry sizes (`counts`, `piece_rot[].size`, `placements[].size`, the result file given to /api/validate): "41" = 41 = "Size 41" = "41.0", "M" = "m" = "Size M", "XXL" = "2XL" = "xx-large"; a number is never matched with a letter. The server reads each size by its key (rules in `server/sizes.py`, shared cases `tests/size_cases.json`) and from then on uses ONE name per size, the one written in `order`; that name is in every response (`counts`, `consumption_by_size`, `placements[].size`, export file, orders, shared view). Sizes only the pieces have keep the first spelling. Two spellings of one size in `order` -> 400 "...hai cách ghi của cùng một cỡ..."; more than 12 sizes -> 400 "...Tối đa 12 cỡ."; a size in `counts`, `piece_rot`, `placements` that the input does not have -> 400 "Cỡ «X» không có trong dữ liệu đầu vào (các cỡ có: ...)"; ordered size without pieces -> 400 "cỡ X có trong đơn hàng nhưng không có rập". `markers[].counts` has every size of the order (value 0 where the marker has none), small to large (letters from small to large, then numbers ascending, then other names). The /api/validate endpoint accepts a result whose size spelling differs from the input's and still rejects a size the input does not have. Plan names: `plans.mix_text` writes "2S + 1L + 1XL" for capital-letter names of up to 4 letters and "2x41 + 1x42", "3xFree size", "1x2XL" otherwise.
Errors (all `detail` strings are Vietnamese):
- 400 malformed body or value out of bounds, e.g. "Dữ liệu không hợp lệ. input.W: phải lớn hơn 0"; an extra `errors: [{loc, type}]` lists the fields. 422 when the body is not JSON. 413 body over 8 MB.
- 404 unknown job id, or an id that belongs to another browser (never distinguishable), or older than the retention (30 days / 50 jobs). 429 queue full or too many active jobs for one client (default 6 queued/running per browser, 8 per network address, 12 waiting in total): show `detail` and retry later.
- Bounds: W <= 20000 mm; size names: any text up to 24 characters or number, at most 12 sizes with a quantity > 0; order <= 1,000,000 per size; <= 400 piece entries, <= 2000 vertices each, quantity 1..200; max_layers <= 10000, max_sets <= 1000; counts <= 1000 per size; time_budget_s 5..570 (server setting); <= 6000 placements for renest.
Jobs are saved in SQLite (`finals/var/jobs.db`, design and limits in DATABASE.md): after a restart GET /api/jobs/{id} still returns finished jobs of the same browser. A job that was queued or running during the restart is reported with `interrupted: true`, `outcome: "interrupted"`: status "done" with the last best marker as the plan (kinds marker and renest, when one was saved), otherwise status "error" with a message.
Queue: one optimisation runs at a time on the whole machine, the others wait in arrival order. While queued, `ahead` (running job counts), `queue_position` (1 = next), `queue_length` and `wait_estimate_s` are filled. A running job saved every ~5 s; engine processes are killed on stop and on server shutdown.
Optional fields added to JobState (existing clients can ignore them): `outcome` ("completed"|"stopped"|"cancelled"|"interrupted"), `interrupted`, `queue_position`, `queue_length`, `wait_estimate_s`, `time_budget_s`.
Plan = {
  id, name, description, recommended: bool,
  markers: [{marker_id, counts: {<size>: int, ...}, spreads: int[], layers: int, length_mm, efficiency (%), placements: Placement[]}],
  metrics: {n_markers, n_spreads, total_fabric_m, efficiency (%), consumption_avg_m, consumption_by_size: {<size>: m,...}, waste_m, time_min},
  suggested: {max_layers, max_sets, max_length}, // values used; entries typed by the user are echoed
  suggested_source: {max_layers: "user"|"auto", max_sets: ..., max_length: ...},
  validation: Validation
}
Placement = {marker_id, set_id, size, piece_id, vertices: [[x,y],...], rotation: 0|180}   // `rotation` is extra; strip it from the exported file
Validation = {ok: bool, errors: [{code, message (Vietnamese), marker_id?, set_id?, piece_index?}], max_overlap_mm, max_outside_mm}
Exported result file (exam section 3.2/3.3) = {markers:[{marker_id, spreads}], placements:[{marker_id,set_id,size,piece_id,vertices}]}

## Workspaces (privacy) and saved data
No accounts. `POST /api/jobs` answers with `Set-Cookie: cp_workspace=<random>; HttpOnly; SameSite=Lax` when the browser has none; every later request of that browser (`fetch` same-origin sends it by itself) sees only its own jobs, orders and plans. Without a cookie: lists are empty and ids answer 404. A client that does not keep cookies (curl without a jar) cannot poll its job: use a cookie jar. Repeating an order always computes again; stored results are history only (dates in `created_at`, never served instead of a run).
`JobRequest.parent_job_id` (optional) links a job to the one it continues (for example the re-nest of a plan). `JobState.saved` is false when the disk refused the write (the job still computes and is readable from memory).

    GET    /api/orders?limit&offset            -> [{order_id, name, W, order:{<size>: qty}, created_at, last_used, n_jobs, best_efficiency}]   (X-Total-Count)
    GET    /api/orders/{id}                    -> same + jobs: JobSummary[]   (the order history drawer)
    GET    /api/orders/{id}/input              -> Input (reload the order into the app)
    GET    /api/orders/{id}/compare?limit&all  -> {order, plans: [{job_id, job_name, job_kind, job_created_at, settings, code, name, source, recommended, valid, parent_code, note, shared, n_markers, n_spreads, total_fabric_m, efficiency, consumption_avg_m, consumption_by_size, waste_m, time_min}]}   best plan per job + saved versions; valid first, least fabric first
    PATCH  /api/orders/{id} {name} ; DELETE /api/orders/{id} (409 while a job of it runs)
    PATCH  /api/jobs/{id} {name} ; DELETE /api/jobs/{id} (204; 409 while queued/running)
    GET    /api/jobs/{id}/plans                -> plan rows without geometry, algorithm plans and saved versions
    GET    /api/jobs/{id}/plans/{code}         -> Plan + {job_id, source: "algorithm"|"edited", valid, parent_code, note, shared, created_at}
    POST   /api/jobs/{id}/plans/{code}/versions {markers: [{marker_id, placements: Placement[]}], name?, note?}   -> 201 Plan (code "V1", "V2"...)
    PATCH  /api/jobs/{id}/plans/{code} {name?, note?} ; DELETE (only saved versions; 409 for algorithm plans)
    POST   /api/jobs/{id}/plans/{code}/share   -> 201 {token, path: "/api/shared/<token>", plan}   (new link replaces the old)   ;   DELETE .../share -> 204 (revoke)
    GET    /api/shared/{token}                 -> {plan, order: {name, W, order}, job: {kind, mode, limits, created_at}}   no cookie needed, read-only, one plan
    GET    /api/me                             -> {has_workspace, stored: {orders, jobs, plans, bytes}, saving, limits: {retention_days, max_jobs, max_bytes, max_active_jobs}}
    DELETE /api/me                             -> {deleted: {...}}  everything of this browser, running jobs stopped; the cookie is cleared
    GET    /api/jobs/{id}/export?plan=V1       also works for saved versions

Saving a version: send only the geometry of the markers you changed (others are kept from the parent plan). The server validates independently and recomputes length, efficiency and all metrics (numbers from the client are ignored). An invalid layout is saved too, with `validation.ok = false` and the error list, so work in progress is not lost; the edited versions never appear in `JobState.plans`.
Example: `POST /api/jobs/a1b2c3d4e5f6/plans/P1/versions` with `{"markers":[{"marker_id":2,"placements":[{"set_id":1,"size":"S","piece_id":"R1","vertices":[[0,0],[60,0],[60,80],[0,80]]}]}],"note":"dời tay"}` answers 201 `{"id":"V1","name":"Bản chỉnh tay từ P1","source":"edited","valid":true,"parent_code":"P1","note":"dời tay","markers":[...],"metrics":{"efficiency":86.12,"total_fabric_m":41.3,...},"validation":{"ok":true,"errors":[],...},...}`.
Limits: 429 for too many active jobs per browser (6, `CUTPLAN_MAX_PER_WORKSPACE`) or per address (8, `CUTPLAN_MAX_PER_CLIENT`), more than 10 submissions a minute, more than 300 new browsers an hour from one address, or stored data over 20 MB (delete old jobs).

Client address and proxies: limits per address use the TCP peer address. `X-Forwarded-For` is believed **only** when the peer is listed in `CUTPLAN_TRUSTED_PROXIES` (comma-separated IPs or CIDR ranges; default empty = never), because otherwise any client could write a new fake address in each request and dodge every limit. Behind a reverse proxy (nginx, Caddy, a cloud load balancer, Docker with a published port through a proxy) set it to the proxy's address, for example `CUTPLAN_TRUSTED_PROXIES=127.0.0.1` or `10.0.0.0/8`; otherwise everybody shares the proxy's address and its quota. The right-most entry that is not itself a trusted proxy is used.

Unwatched jobs: a job nobody has asked about (`GET /api/jobs/{id}`) for 45 s (`CUTPLAN_ORPHAN_S`; 0 = off) is stopped as if "stop" was pressed (a running job keeps its best result, a waiting one is cancelled), so a closed tab does not hold the queue until the end of its budget. A poll with `?bg=1` (the page is in a background tab, whose timers the browser slows down) allows 180 s (`CUTPLAN_ORPHAN_HIDDEN_S`). A page reload or a short network loss resumes the same job. Scripts that start a job and look at it later should poll at least every 30 s.
## kind = "table_curve" (table length advisor)
Request = a plan request (`input`, `mode`, `piece_rot`, `limits`) with `kind: "table_curve"` and two optional fields: `lengths: number[]` (mm, up to 12; omitted = 5 to 7 lengths chosen automatically: where 1, 2, 3 sets of the largest size start to fit, the current table and a few around it, never below what one set needs) and `from_job_id` (a finished job; its table length is the current one). `limits.max_length` = the current table. `time_budget_s` defaults to 150 for this kind (the current length and the lengths where 1 to 3 sets start to fit get double time). One job in the normal queue; stoppable (`POST .../stop`), the points already computed stay.
While running and when done, `state.curve` holds (points appear one by one, `pending_mm` are lengths still to compute, they have no value):
```
curve = {current_mm, current_source: "user"|"job"|"auto", min_single_set_mm, thresholds: [{sets, length_mm, measured}], noise_points: 1.0,
         points: [{length_mm, status: "ok"|"infeasible", efficiency (%), fabric_m, longest_marker_mm, n_markers, n_spreads, valid (independent validator),
                   source: "measured"|"floor"|"none", note?}],
         pending_mm: number[], running_mm: number|null, reference_job: {job_id, efficiency, fabric_m, max_length_mm}|null, done: bool,
         recommendation: {text (Vietnamese, rules), worth_changing, recommended_mm, best_mm, delta_points, delta_fabric_m, noise_points, disclaimer}}
```
`source: "measured"` = the planner ran with this length; `"floor"` = guaranteed value re-solved from markers of other runs (stopped early). A length below one set (`status: "infeasible"`) has no value. Efficiency never decreases with length (markers are carried over). A point is a real plan checked by the validator, but it can sit about 1 to 3 points below a dedicated run with the whole budget (measured, see issue #53): treat it as a lower bound. Differences under 1 point are not a verdict (two runs of one cell differed by 0.9): `recommendation` never calls a smaller gain worthwhile, and `disclaimer` (show it) says each value is a guaranteed minimum from a short run. The finished curve is stored in table `job_curves` (migration 0003) and comes back after a restart; `GET /api/jobs?kind=table_curve` lists these jobs. `plans` holds the plan at the current length when it was computed.
