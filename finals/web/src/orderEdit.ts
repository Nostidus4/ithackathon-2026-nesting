/** Pure rules for editing the order table (size names and quantities). Piece shapes and W are never touched. */
import { parseNum } from "./numParse";
import { SizeError, sizeKey, sizeName, sortSizes } from "./sizes";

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

/** Old name -> new name. Paired through the pieces, whose sequence never changes: object keys cannot be used, JavaScript moves names like "39" to the front. */
export function renamesBetween(a: OrderLike, b: OrderLike): Record<string, string> {
  const m: Record<string, string> = {};
  a.pieces.forEach((p, i) => {
    const to = b.pieces[i]?.size;
    if (to !== undefined && to !== p.size) m[p.size] = to;
  });
  return m;
}

/** Rows of the table in the sequence of the loaded file, each with the name it had there. */
export function orderRows(input: OrderLike, original: OrderLike | null): { size: string; was: string }[] {
  const base = original ?? input;
  const map = renamesBetween(base, input);
  const rows = Object.keys(base.order)
    .map((was) => ({ was, size: Object.hasOwn(map, was) ? map[was] : was }))
    .filter((r) => Object.hasOwn(input.order, r.size));
  const seen = new Set(rows.map((r) => r.size));
  for (const s of Object.keys(input.order)) if (!seen.has(s)) rows.push({ size: s, was: "" }); // a size without pieces, renamed
  return rows;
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
  !!b &&
  (Object.keys(a.order).length !== Object.keys(b.order).length ||
    Object.keys(a.order).some((k) => !Object.hasOwn(b.order, k) || a.order[k] !== b.order[k]));

export type SizeStyle = "letters" | "numbers" | "mixed";

/** How the sizes are named: S/M/L..., 39/40/41..., or something else. */
export function styleOf(names: string[]): SizeStyle {
  const keys = names.map(sizeKey);
  if (keys.length && keys.every((k) => /^\d+(\.\d+)?$/.test(k))) return "numbers";
  if (keys.length && keys.every((k) => /^(S|M|L|\d+X[SL])$/.test(k))) return "letters";
  return "mixed";
}

/** Names for n sizes from small to large: S M L XL XXL 3XL...; from six sizes on they start at XS. */
export function letterNames(n: number): string[] {
  const all = ["XS", "S", "M", "L", "XL", "XXL", "3XL", "4XL", "5XL", "6XL", "7XL", "8XL", "9XL"];
  const from = n >= 6 ? 0 : 1;
  return all.slice(from, from + n);
}

/** Rename every size at once, small to large. The names of the file come back when the file already uses that style. */
export function restyle<T extends OrderLike>(input: T, original: OrderLike | null, style: "letters" | "numbers", first?: number): T {
  const rows = orderRows(input, original).filter((r) => r.was || !original);
  const olds = sortSizes(rows.map((r) => r.was));
  const names =
    first === undefined && styleOf(olds) === style
      ? olds
      : style === "letters"
        ? letterNames(olds.length)
        : olds.map((_, i) => String((first ?? 39) + i));
  if (names.length < olds.length) return input;
  const map: Record<string, string> = {};
  for (const r of rows) map[r.size] = names[olds.indexOf(r.was)];
  const to = (s: string) => (Object.hasOwn(map, s) ? map[s] : s);
  return {
    ...input,
    order: Object.fromEntries(Object.entries(input.order).map(([k, v]) => [to(k), v])),
    pieces: input.pieces.map((p) => ({ ...p, size: to(p.size) })),
  };
}
