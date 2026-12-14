export interface Res { n: number; wall: number | null; valid: boolean; ub: number; commits?: [number, number][]; wall_ext?: number | null; sleep_affected?: boolean; min_gap?: number | null }
export interface Method { key: string; label: string; family: string; desc: string; source: string; run?: string; results: Record<string, Res> }
export interface DatasetInfo { key: string; label: string; instances: string[] }
export interface InstInfo { dataset: string; UB: number; A_set: number; n_types: number; per_kit: number; L: number; W: number; circles: number; desc?: string; note?: string }
export interface CircleRow { name: string; circle_share: number | null; regime: string | null; ub_area: number; ub_offset: number | null; hex_n: number | null; shelf_n: number | null; n: number; pieces_per_kit: number | null; oracle_n: number | null }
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
  compare_present: boolean; warnings: string[]; chosen_baselines: Record<string, string>;
}
export interface PieceDef { id: string; q: number; area: number; v?: number[]; r?: number }
export interface LayoutRun { n: number; wall: number | null; wall_ext?: number | null; sleep?: boolean; valid: boolean; kits_in_file: number; pl: number[][]; blocks?: { xmax: number; tail: number; rho: number; blocks: number[][] } }
export interface LayoutDoc { set: string; L: number; W: number; A_set: number; UB: number; pieces: PieceDef[]; runs: Record<string, LayoutRun> }
/** Generic drawable: one def per type (centered path / circle) and items referencing a def. */
export interface Drawable {
  L: number; W: number;
  defs: { id: string; d?: string; r?: number; area: number }[];
  items: { kit: number; type: number; x: number; y: number; deg: number; label?: string }[];
  blocks?: number[][]; xmax: number;
}
