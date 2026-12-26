export const SIZE_COLOR: Record<string, string> = { S: "#4f81b5", M: "#d49a3a", L: "#58986a", XL: "#b4606c" };
const EXTRA = ["#7a8a99", "#8d7bb0", "#4f9a9a"];
export function sizeColor(size: string): string {
  if (SIZE_COLOR[size]) return SIZE_COLOR[size];
  let h = 0; for (const c of size) h = (h * 31 + c.charCodeAt(0)) >>> 0; return EXTRA[h % EXTRA.length];
}
const SET_PALETTE = ["#4f81b5", "#d49a3a", "#58986a", "#b4606c", "#7a8a99", "#4f9a9a", "#a8804f", "#6f8f3f", "#c07a4a", "#5d7fa0", "#9a6a8a", "#7f9a5a"];
export const setColor = (set_id: number) => SET_PALETTE[(set_id - 1 + SET_PALETTE.length * 100) % SET_PALETTE.length];
