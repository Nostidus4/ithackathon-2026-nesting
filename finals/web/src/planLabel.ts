import type { Plan } from "./types";
import { maxOf } from "./safe";

const longest = (p: Plan) => Math.max(maxOf(p.markers.map((m) => m.length_mm)), 0);

/** The server calls every non-best plan "Phương án thay thế". Say what really differs from the best one, and only when it is true. */
export function planLabel(p: Plan, plans: Plan[]): string {
  const n = p.name.replace(/\bP(\d+)\b/g, "Phương án $1");
  if (p.name !== "Phương án thay thế" || plans.length < 2) return n;
  const best = plans.find((q) => q.recommended) ?? plans[0];
  if (best.id === p.id) return n;
  const a = p.metrics,
    b = best.metrics;
  if (a.n_markers < b.n_markers) return "Ít sơ đồ hơn";
  if (a.n_spreads < b.n_spreads) return "Ít bàn trải hơn";
  if (longest(p) < longest(best) - 1) return "Sơ đồ dài nhất ngắn hơn";
  if (a.total_fabric_m < b.total_fabric_m - 0.005) return "Ít vải hơn";
  if (a.n_markers > b.n_markers) return "Nhiều sơ đồ hơn";
  if (a.n_spreads > b.n_spreads) return "Nhiều bàn trải hơn";
  if (longest(p) > longest(best) + 1) return "Sơ đồ dài nhất dài hơn";
  return n;
}
