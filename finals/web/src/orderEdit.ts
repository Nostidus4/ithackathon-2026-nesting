/** Pure rules for editing the order table (size names and quantities). Piece shapes and W are never touched. */
import { parseNum } from "./numParse";
import { SizeError, sizeKey, sizeName } from "./sizes";

export const MAX_QTY = 1_000_000; // same as MAX_ORDER_PER_SIZE in server/schemas.py

type OrderLike = { W?: number; order: Record<string, number>; pieces: { size: string }[] };

/** A typed quantity: whole number from 0 to MAX_QTY. */
export function checkQty(text: string): { value: number } | { error: string } {
  const r = parseNum(text, { integer: true, min: 0, max: MAX_QTY });
  if ("empty" in r && r.empty) return { error: "Nhập số lượng, ví dụ 60." };
  if ("error" in r) return { error: r.error === "Phải là số nguyên." ? "Phải là số nguyên, không có phần lẻ." : r.error };
  return { value: r.value };
}

/** A typed size name, checked against the other names of the order. */
export function checkName(text: string, others: string[]): { value: string } | { error: string } {
  let n: string;
  try {
    n = sizeName(text);
  } catch (e) {
    if (e instanceof SizeError) return { error: e.message };
    throw e;
  }
  if (n.includes("|")) return { error: "Tên cỡ không được có dấu |." };
  const k = sizeKey(n);
  if (others.some((o) => o === n || sizeKey(o) === k)) return { error: "Trùng tên với một cỡ khác." };
  return { value: n };
}

/** Rename one size in the order and in all its pieces; the row keeps its place. */
export function renameSize<T extends OrderLike>(input: T, from: string, to: string): T {
  if (from === to) return input;
  const order: Record<string, number> = {};
  for (const [k, v] of Object.entries(input.order)) order[k === from ? to : k] = v;
  return { ...input, order, pieces: input.pieces.map((p) => (p.size === from ? { ...p, size: to } : p)) };
}

/** Set the quantity of one size. Returns an error when no size would be left to cut. */
export function setQty<T extends OrderLike>(input: T, size: string, q: number): { input: T } | { error: string } {
  const order = { ...input.order, [size]: q };
  if (!Object.values(order).some((v) => v > 0)) return { error: "Phải có ít nhất một cỡ lớn hơn 0." };
  return { input: { ...input, order } };
}

/** Old name -> new name, by row position (a rename never reorders rows). */
export function renamesBetween(a: OrderLike, b: OrderLike): Record<string, string> {
  const x = Object.keys(a.order),
    y = Object.keys(b.order);
  const m: Record<string, string> = {};
  x.forEach((k, i) => {
    if (y[i] !== undefined && y[i] !== k) m[k] = y[i];
  });
  return m;
}

/** Size-specific settings keys "size|piece id": follow the renamed sizes. */
export function remapRotKeys<V>(rot: Record<string, V>, map: Record<string, string>): Record<string, V> {
  const out: Record<string, V> = {};
  for (const [k, v] of Object.entries(rot)) {
    const i = k.indexOf("|");
    const s = k.slice(0, i);
    out[Object.hasOwn(map, s) ? map[s] + k.slice(i) : k] = v;
  }
  return out;
}

/** Does the order differ from the loaded file (names or quantities)? */
export const differs = (a: OrderLike, b: OrderLike | null) =>
  !!b && JSON.stringify(Object.entries(a.order)) !== JSON.stringify(Object.entries(b.order));
