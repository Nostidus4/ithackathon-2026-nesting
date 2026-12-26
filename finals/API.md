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
  plans: Plan[]                                 // best first; may be non-empty while running; kind=marker/renest: exactly one plan with one marker
}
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
