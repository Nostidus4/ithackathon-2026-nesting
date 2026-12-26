// Colour-blind-safe size colours (Okabe-Ito based). Size is also encoded by a fill pattern and by the size letter in labels.
export const SIZE_COLOR: Record<string, string> = { S: "#56B4E9", M: "#F0B323", L: "#009E73", XL: "#CC79A7" };
export const SIZE_PATTERN: Record<string, "none" | "lines" | "dots" | "grid"> = { S: "none", M: "lines", L: "dots", XL: "grid" };
const EXTRA = ["#7a8a99", "#0072B2", "#D55E00"];
export function sizeColor(size: string): string {
  if (SIZE_COLOR[size]) return SIZE_COLOR[size];
  let h = 0; for (const c of size) h = (h * 31 + c.charCodeAt(0)) >>> 0; return EXTRA[h % EXTRA.length];
}
export function sizePattern(size: string): "none" | "lines" | "dots" | "grid" { return SIZE_PATTERN[size] ?? "none"; }
const SET_PALETTE = ["#56B4E9", "#F0B323", "#009E73", "#CC79A7", "#0072B2", "#D55E00", "#7a8a99", "#8fbf4a", "#b88a4f", "#5d7fa0", "#9a6a8a", "#4f9a9a"];
export const setColor = (set_id: number) => SET_PALETTE[(set_id - 1 + SET_PALETTE.length * 100) % SET_PALETTE.length];

// Pieces are drawn as a pale wash with a strong outline of the same hue. These are the outline colours: the size colours, darkened
// until a thin line reads well on white. TINT is the opacity of the wash.
export const TINT = 0.15;
const SIZE_INK: Record<string, string> = { S: "#2350DC", M: "#C27803", L: "#0A8F63", XL: "#B83B82" };
const darken = (hex: string, k = 0.72) => "#" + [1, 3, 5].map((i) => Math.round(parseInt(hex.slice(i, i + 2), 16) * k).toString(16).padStart(2, "0")).join("");
export const sizeInk = (size: string) => SIZE_INK[size] ?? darken(sizeColor(size), 0.85);
const SET_INK = SET_PALETTE.map((c) => darken(c));
export const setInk = (set_id: number) => SET_INK[(set_id - 1 + SET_INK.length * 100) % SET_INK.length];
/** "#rrggbb" laid over white with opacity a: an opaque colour, so stacked shapes do not add up. */
export const wash = (hex: string, a = TINT) => "#" + [1, 3, 5].map((i) => Math.round(255 - (255 - parseInt(hex.slice(i, i + 2), 16)) * a).toString(16).padStart(2, "0")).join("");
