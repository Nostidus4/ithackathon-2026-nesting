export interface Res { n: number; wall: number | null; valid: boolean; ub: number; commits?: [number, number][]; wall_ext?: number | null; sleep_affected?: boolean; min_gap?: number | null }
export type Role = "kas" | "rival" | "base";
export interface Method {
  key: string; label: string; family: string; desc: string; source: string; run?: string; results: Record<string, Res>;
  role: Role; short_label: string; emphasis: "primary" | "secondary" | "floor"; description: string; group: string;
}
export interface DatasetInfo { key: string; label: string; instances: string[] }
export interface InstInfo {
  dataset: string; UB: number; A_set: number; n_types: number; per_kit: number; L: number; W: number; circles: number; desc?: string; note?: string;
  n_pieces: number; max_pieces: number; thumb?: string; thumb_run?: string;
}
export interface CircleRow { name: string; circle_share: number | null; regime: string | null; ub_area: number; ub_offset: number | null; hex_n: number | null; shelf_n: number | null; n: number; pieces_per_kit: number | null; oracle_n: number | null }
export interface FairRow { T: number; paired: number; of: number; complete: boolean; kas_nub: number; sparrow_nub: number; wins: number; ties: number; losses: number; mean_dn: number; wall_max_kas: number | null; wall_max_sparrow: number | null; sparrow_no_feasible: number }
export interface FairCompare { source: string; protocol: string; n_rows: number; postcheck: boolean; by_T: FairRow[] }
export interface Story {
  headline: { kas_key: string; rival_key: string; base_key: string | null; kas_nub: number; rival_nub: number; base_nub: number | null; kas_seed1_nub: number | null; shelf_nub: number | null; n_instances: number; set: string };
  vs_rival: { wins: number; ties: number; losses: number; mean_dn: number | null; n: number };
  invalid_total: number; runs_total: number; wall_max_mini: number | null; sleep_affected_runs: number; n_instances_total: number;
  hero_instance: string | null; hero_runs: Record<string, { n: number; nub: number; wall: number | null }>; hero_ub: number | null;
  fairness_note: string; fair_compare_available: boolean;
  sources: { headline: string; vs_rival: string; invalid: string; files: Record<string, string> };
}
export interface ReplayManifestEntry { n_snapshots: number; t_max: number; n_max: number; time_budget: number | null; source: string }
export interface Summary {
  generated: string; fabric: { L: number; W: number };
  datasets: DatasetInfo[]; instances: Record<string, InstInfo>; methods: Method[];
  headline: { kas: string; sparrow: string; baselines: string[] };
  analysis: {
    loss: { anatomy_pts?: Record<string, number>; excess_rho_pts?: Record<string, number>; gain_model?: number[][] };
    elasticity: { delta: number; sum_n: number; mean_nub: number; pts: number }[];
    elasticity_head: string; tables_head: string; circles: CircleRow[]; blocks_source: string;
    composition?: { P: number; clear: number; free: number; tail_pts: number; rounding: number } | null;
  };
  compare_present: boolean; fair_compare: FairCompare | null; story: Story; replay: Record<string, ReplayManifestEntry>;
  warnings: string[]; chosen_baselines: Record<string, string>;
}
export interface PieceDef { id: string; q: number; area: number; v?: number[]; r?: number }
export interface LayoutRun { n: number; wall: number | null; wall_ext?: number | null; sleep?: boolean; valid: boolean; kits_in_file: number; pl: number[][]; blocks?: { xmax: number; tail: number; rho: number; blocks: number[][] } }
export interface LayoutDoc { set: string; L: number; W: number; A_set: number; UB: number; pieces: PieceDef[]; runs: Record<string, LayoutRun> }
export interface ReplaySnapshot { seq: number; t: number; n: number; source: string; pl: number[][]; blocks?: [number, number, number, boolean][] }
export interface ReplayDoc { set: string; instance: string; time_budget: number | null; L: number; W: number; A_set: number; UB: number; pieces: PieceDef[]; snapshots: ReplaySnapshot[]; fixture?: boolean }

/** Geometry of one piece type, centred on the mean of its vertices. pts is interleaved x,y (empty for circles). */
export interface DefGeom { id: string; area: number; r?: number; pts: number[]; rad: number }
/** One placed piece. th in radians (CCW, y up). a = alpha 0..1 (default 1). */
export interface Item { kit: number; type: number; x: number; y: number; th: number; a?: number; label?: string }
/** Renderer-agnostic scene description: Canvas 2D now, three.js later. */
export interface Drawable {
  L: number; W: number; defs: DefGeom[]; items: Item[];
  blocks?: number[][]; xmax: number;
}
