import { useEffect, useState } from "react";
import { dataUrl } from "./data";

export interface CI { v: number; lo: number; hi: number }
/** kas vs sparrow at equal wall budget T on one instance (results/bench/compare/runs.jsonl). */
export interface FairInst { set: string; T: number; ub: number; k: number; s: number; wk: number | null; ws: number | null; mini: boolean }
export interface FairLayoutDoc { set: string; runs: Record<string, { n: number; pl: number[][]; src: string }> }
const fairCache = new Map<string, Promise<FairLayoutDoc>>();
export function loadFairLayout(set: string): Promise<FairLayoutDoc> {
  let p = fairCache.get(set);
  if (!p) { p = fetch(dataUrl(`fair/${set}.json`)).then((r) => { if (!r.ok) throw new Error(`fair ${set}: HTTP ${r.status}`); return r.json(); }); p.catch(() => fairCache.delete(set)); fairCache.set(set, p); }
  return p;
}
export interface Product {
  generated: string;
  eval200: { source: string; n_instances: number; sum_n: number; nub: number; nub_ci95: number[]; invalid: number; wall_max: number; time_budget: number; ram_peak_kb: number; ram_samples: number; ram_source: string; log_note: string; walls: number[]; nubs: number[] };
  forecast: {
    per_instance: { rows: { set: string; ub: number; actual: number; pred: number; pred_cont: number }[]; model: string; source: string; check: Record<string, number> };
    eval200: { feat_only: { exact: CI; mape: CI; mae_n: CI; infer_ms: number; feat_ms: number }; const: { exact: CI; mape: CI }; two_stage_2s: { exact: CI; mape: CI }; source: string };
    cv400: { metrics: Record<string, { exact: number; mape: number; mae_n: number; fab5: number }>; source: string; note: string };
    purchase: { rows: Record<string, { short: number; overbuy_pct: number; plan_exact: number }>; source: string };
    gating: { rows: Record<string, { coverage: number; acc: number; splithalf_cov: number; splithalf_acc: number }>; source: string };
    learning_curve: { curve: Record<string, { n: number; exact: number; exact_lo: number; exact_hi: number; mape: number }[]>; source: string };
    t_stop: number; t_full: number;
    fresh150: { status: "ready" | "pending"; note?: string; source?: string; result?: Record<string, any> };
  };
  business: {
    source: string; note_source: string;
    defaults: { V: number; P: number; s: number; cost_month: number; upfront: number; realisation: number; cash_cost_month: number };
    cost_parts: Record<string, number>;
    s_options: { value: number; label: string; vs: string }[];
    throughput: Record<string, { per_h: number; nub: number }>;
    marker_cost: { s100: number; s10: number };
    cloud: { usd_h: number; usd_176h: number; note: string };
    scenarios: { label: string; sav: number; net: number; roi: number; payback_days: number }[];
    formula: Record<string, string>;
    headline?: { vs: string; n_instances: number; n_excluded?: number; seeds: number; gain: number; saving: number; kas_runs: number; kas_invalid: number; kas_wall_max: number; source: string };
    savings_table: { kas: string; vs: string; vs_time: string; kind: string; gain: number; saving: number }[]; savings_source: string;
  };
  fresh150_kas: { source: string; n_instances: number; of: number; complete: boolean; sum_n: number; nub: number; nub_ci95: number[]; invalid: number; wall_max: number; time_budget: number; note: string; walls: number[]; nubs: number[] } | null;
  fair_T100: { T: number; paired: number; kas_nub: number; sparrow_nub: number; wins: number; ties: number; losses: number; wall_max_kas: number | null; wall_max_sparrow: number | null } | null;
  fair_T10: Product["fair_T100"];
  export: { files: string[]; roundtrip_mm: number; source: string };
  fair_rows: { source: string; rows: FairInst[] } | null;
  fair_layouts: string[];
  dev200_walls: { source: string; walls: number[]; nubs: number[]; invalid: number; n: number } | null;
  validity: {
    datasets: { key: string; label: string; n: number }[];
    mini30: { invalid_total: number; runs_total: number; wall_max: number | null };
    splits: { name: string; role: string }[];
    dataset_facts: Record<string, string | number>;
  };
}

let cache: Promise<Product> | null = null;
export function useProduct() {
  const [p, setP] = useState<Product | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    cache ??= fetch(dataUrl("product.json")).then((r) => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); });
    cache.then(setP).catch((e) => { cache = null; setErr(String(e)); });
  }, []);
  return { p, err };
}

/** vi-VN number: decimal comma, fixed digits. */
/** vi-VN number: decimal comma, thin-space thousands ("6 000"), fixed digits. */
export const vd = (x: number, d = 1) => (Number.isFinite(x) ? x.toLocaleString("vi-VN", { minimumFractionDigits: d, maximumFractionDigits: d }).replace(/\./g, "\u202f") : "–");
export const vp = (x: number, d = 1) => `${vd(100 * x, d)}%`;
/** money in triệu đồng */
export const vtr = (dong: number, d = 1) => `${vd(dong / 1e6, d)} triệu`;

/** ROI formulas of experiments/business/cost_model.py (product.business.formula). Returns days of payback (Infinity if never). */
export function roi(d: Product["business"]["defaults"], o: Partial<{ V: number; P: number; s: number; r: number; cost: number; up: number; cash: number }> = {}) {
  const V = o.V ?? d.V, P = o.P ?? d.P, s = o.s ?? d.s, r = o.r ?? d.realisation, cost = o.cost ?? d.cost_month, up = o.up ?? d.upfront, cash = o.cash ?? d.cash_cost_month;
  const sav = V * s * P * r, net = sav - cost, mCash = sav - cash;
  const payback = mCash > 0 ? up / (mCash / 30) : Infinity;
  return { V, P, s, r, cost, up, cash, sav, net, payback };
}
/** Exact unused tail (mm) of a layout, one decimal: L − xmax. */
export const tailMM = (L: number, xmax: number) => vd(Math.max(0, L - xmax), 1);
