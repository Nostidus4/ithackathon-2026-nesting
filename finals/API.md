# API contract (server FastAPI, port 8700; web app served from finals/web/dist at "/")
All lengths mm unless the name says otherwise. `Input` = exam JSON {W, order, pieces}. Sizes: S,M,L,XL. Coordinates: x along the cloth, y across (0..W), origin bottom-left.

GET  /api/samples                 -> [{name, W, order}]
GET  /api/samples/{name}          -> Input
POST /api/validate  {input, result, mode, limits, piece_rot?} -> Validation
POST /api/jobs      JobRequest    -> {job_id}
GET  /api/jobs/{id}               -> JobState (poll every ~1 s)
POST /api/jobs/{id}/stop          -> JobState   (stop early, keep the best result so far; status goes to "done")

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
Errors: POST /api/jobs and /api/validate answer 400 with a Vietnamese `detail` for malformed bodies (HTTP 422 for non-JSON); GET/stop on an unknown id answers 404 (the server may have restarted: jobs are kept in memory only).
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
