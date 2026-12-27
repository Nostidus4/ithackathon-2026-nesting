/** Size names: the same rules as server/sizes.py (read its header). Both are checked with tests/size_cases.json. */
export const MAX_SIZES = 12,
  MAX_SIZE_LEN = 24;
const WORDS: Record<string, string> = {
  small: "S",
  medium: "M",
  large: "L",
  xsmall: "1XS",
  extrasmall: "1XS",
  xlarge: "1XL",
  extralarge: "1XL",
  xxlarge: "2XL",
  xxxlarge: "3XL",
};
export class SizeError extends Error {}

/** The name as shown: 41 -> "41"; text without the spaces around it. */
export function sizeName(x: unknown): string {
  if (typeof x !== "string" && !(typeof x === "number" && isFinite(x)))
    throw new SizeError("Tên cỡ phải là chữ hoặc số.");
  const s = String(x).normalize("NFC").split(/\s+/u).filter(Boolean).join(" ");
  if (!s) throw new SizeError("Tên cỡ đang để trống.");
  if ([...s].length > MAX_SIZE_LEN)
    throw new SizeError(`Tên cỡ «${[...s].slice(0, MAX_SIZE_LEN).join("")}...» dài quá ${MAX_SIZE_LEN} ký tự.`);
  if (/\p{C}/u.test(s)) throw new SizeError("Tên cỡ có ký tự không đọc được.");
  return s;
}
/** Equal for two spellings of one size. */
export function sizeKey(x: unknown): string {
  const s = sizeName(x)
    .normalize("NFKC")
    .toLowerCase()
    .replace(/^(?:size|sz|cỡ)[\s.:_-]*(?=\S)/u, "");
  if (/^\d+(?:[.,]\d+)?$/.test(s)) {
    const [a, b = ""] = s.replace(",", ".").split(".");
    const f = b.replace(/0+$/, "");
    return (a.replace(/^0+/, "") || "0") + (f ? "." + f : "");
  }
  const t = s.replace(/[\s._-]/gu, "");
  if (Object.hasOwn(WORDS, t)) return WORDS[t];
  const many = /^(x+)([sl])$/.exec(t);
  if (many) return `${many[1].length}X${many[2].toUpperCase()}`;
  const num = /^([1-9])x([sl])$/.exec(t);
  if (num) return `${num[1]}X${num[2].toUpperCase()}`;
  return t === "s" || t === "m" || t === "l" ? t.toUpperCase() : s;
}
type Key = [number, number, string[]];
function rank(x: string): Key {
  const k = sizeKey(x);
  if (k === "S" || k === "M" || k === "L") return [0, "SML".indexOf(k), []];
  const m = /^(\d)X([SL])$/.exec(k);
  if (m) return [0, m[2] === "S" ? -Number(m[1]) : 2 + Number(m[1]), []];
  return /^\d+(\.\d+)?$/.test(k) ? [1, Number(k), []] : [2, 0, k.match(/\d+|\D+/g) ?? []];
}
/** Letters from small to large, then numbers ascending, then other names (digits inside them compared as numbers). */
export function compareSizes(a: string, b: string): number {
  const x = rank(a),
    y = rank(b);
  if (x[0] !== y[0] || x[1] !== y[1]) return x[0] - y[0] || x[1] - y[1];
  for (let i = 0; i < Math.min(x[2].length, y[2].length); i++) {
    const p = x[2][i],
      q = y[2][i];
    if (p === q) continue;
    const dp = /^\d/.test(p),
      dq = /^\d/.test(q);
    if (dp !== dq) return dp ? -1 : 1;
    if (dp) {
      const d = Number(p) - Number(q);
      if (d) return d;
      continue;
    }
    return p < q ? -1 : 1;
  }
  return x[2].length - y[2].length;
}
export const sortSizes = (names: Iterable<string>) => [...names].sort(compareSizes);

/** One name per size everywhere: the pieces get the name used in `order`. */
export function unify<P extends { size: unknown }, T extends { order: Record<string, number>; pieces: P[] }>(
  raw: T,
): T {
  const names = new Map<string, string>();
  const qty = new Map<string, number>();
  for (const [k, q] of Object.entries(raw.order)) {
    const n = sizeName(k),
      key = sizeKey(n);
    if (names.has(key))
      throw new SizeError(
        `Đơn hàng ghi cỡ «${names.get(key)}» và «${n}» như hai cỡ, nhưng đây là hai cách ghi của cùng một cỡ. Hãy gộp lại thành một.`,
      );
    names.set(key, n);
    qty.set(n, q);
  }
  const used = [...qty.values()].filter(Boolean).length;
  if (used > MAX_SIZES) throw new SizeError(`Đơn hàng có ${used} cỡ, nhiều quá. Tối đa ${MAX_SIZES} cỡ.`);
  const pieces = raw.pieces.map((p) => {
    const key = sizeKey(p.size);
    if (!names.has(key)) names.set(key, sizeName(p.size));
    return { ...p, size: names.get(key)! };
  });
  return { ...raw, order: Object.fromEntries(sortSizes(qty.keys()).map((n) => [n, qty.get(n)!])), pieces };
}
