export type SizeName = string;
/** Only for the empty form: an order with no sizes of its own. */
export const DEFAULT_SIZES = ["S", "M", "L", "XL"] as const;
export type Pt = [number, number];

export interface InPiece {
  id: string;
  size: SizeName;
  quantity: number;
  vertices: Pt[];
}
export interface Input {
  W: number;
  order: Record<SizeName, number>;
  pieces: InPiece[];
}
export interface SampleInfo {
  name: string;
  W: number;
  order: Record<SizeName, number>;
  thumbs?: { id: string; vertices: [number, number][] }[];
}

export type Mode = "one_way" | "per_set" | "free";
export type Angle = 0 | 180;
export interface PieceRot {
  size: SizeName;
  id: string;
  angle: Angle;
}
export interface Limits {
  max_layers: number | null;
  max_sets: number | null;
  max_length: number | null;
}

export interface Placement {
  marker_id: number;
  set_id: number;
  size: SizeName;
  piece_id: string;
  vertices: Pt[];
  rotation?: Angle;
}
export interface MarkerT {
  marker_id: number;
  counts: Record<SizeName, number>;
  spreads: number[];
  layers: number;
  length_mm: number;
  efficiency: number;
  placements: Placement[];
}
export interface Metrics {
  n_markers: number;
  n_spreads: number;
  total_fabric_m: number;
  efficiency: number;
  consumption_avg_m: number;
  consumption_by_size: Record<SizeName, number>;
  waste_m: number;
  time_min: number;
}
export type LimitSource = "user" | "auto";
export interface ValidationError {
  code: string;
  message: string;
  marker_id?: number;
  set_id?: number;
  piece_index?: number;
}
export interface Validation {
  ok: boolean;
  errors: ValidationError[];
  max_overlap_mm: number;
  max_outside_mm: number;
}
export interface Plan {
  id: string;
  name: string;
  description: string;
  recommended: boolean;
  markers: MarkerT[];
  metrics: Metrics;
  suggested: { max_layers: number | null; max_sets: number | null; max_length: number | null };
  suggested_source: { max_layers: LimitSource; max_sets: LimitSource; max_length: LimitSource };
  validation: Validation;
}
export type JobKind = "plan" | "marker" | "renest" | "table_curve";
export interface JobRequest {
  kind: JobKind;
  input: Input;
  name: string;
  mode: Mode;
  piece_rot?: PieceRot[];
  limits: Limits;
  time_budget_s: number;
  from_job_id?: string;
  lengths?: number[];
  counts?: Record<SizeName, number> | null;
  placements?: Placement[];
  locked?: number[];
}
export interface Mix {
  counts: Record<SizeName, number>;
  sets: number;
  length_mm: number;
  efficiency: number;
  mm_per_set: number;
  chosen: boolean;
}
/** What the planner's online model predicted before each job and what came out (server: Planner.decisions_report). */
export interface Decision {
  t: number;
  kind: "fresh" | "merge" | "cont" | "end";
  mix: Record<SizeName, number>;
  predicted: number | null;
  sd: number | null;
  actual: number | null;
  better: boolean | null;
  before: number | null;
  after: number | null;
}
export interface Decisions {
  items: Decision[];
  counts: Record<string, number>;
  cap: number;
}
export interface JobState {
  job_id: string;
  kind: JobKind;
  status: "queued" | "running" | "done" | "error" | "infeasible";
  error?: string;
  outcome?: string | null;
  phase: string;
  progress: number;
  elapsed_s: number;
  log: { t: number; msg: string }[];
  trace: { t: number; efficiency: number }[];
  plans: Plan[];
  ahead?: number;
  mixes?: Mix[] | null;
  curve?: import("./components/TableAdvisor").TableCurve | null;
  time_budget_s?: number;
  decisions?: Decisions | null;
  preview?: { counts: Record<SizeName, number>; length_mm: number; efficiency: number; placements: Placement[] } | null;
}
export interface ResultFile {
  markers: { marker_id: number; spreads: number[] }[];
  placements: { marker_id: number; set_id: number; size: SizeName; piece_id: string; vertices: Pt[] }[];
}

export interface Settings {
  mode: Mode;
  pieceRot: Record<string, "auto" | 0 | 180>; // key size|id
  limits: { max_layers: LimitUI; max_sets: LimitUI; max_length: LimitUI };
  timeBudget: number; // minutes
}
export interface LimitUI {
  auto: boolean;
  value: string;
}
