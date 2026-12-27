import type { Placement } from "../../types";

const ids = new WeakMap<object, number>();
let idCount = 0;
/** a stable numeric identity for an object (used to detect that placements/locked changed) */
export const idOf = (o: object | undefined | null) => {
  if (!o) return 0;
  let v = ids.get(o);
  if (!v) {
    v = ++idCount;
    ids.set(o, v);
  }
  return v;
};
const pkey = (q: Placement) => `${q.size}|${q.piece_id}|${q.set_id}`;
/** a size/piece/set key plus its n-th occurrence, so identical pieces keep their identity between two layouts */
export function keyed(pl: Placement[]) {
  const seen = new Map<string, number>();
  return pl.map((q) => {
    const k = pkey(q);
    const n = seen.get(k) ?? 0;
    seen.set(k, n + 1);
    return k + "#" + n;
  });
}
