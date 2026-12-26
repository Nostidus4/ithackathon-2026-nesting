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

// A lighter palette for the read-only presentation. Editor warning colors stay unchanged.
const studioFills: Record<string, string> = { S: "#b7d9ff", M: "#ffe19a", L: "#c2e5b5", XL: "#e7c4e2" };
export const studioColor = (size: string) => studioFills[size] ?? sizeColor(size);
