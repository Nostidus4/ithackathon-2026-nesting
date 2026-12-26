/** Labels of a number of sets of a size that stay clear for any size name: "2 41" or "3S" can be read two ways when the name is a number. */
export const plainSize = (s: string) => /^[A-Za-z]{1,6}$/.test(s);
/** Tight places: letters keep "3S", other names read "41 ×3". */
export const setsTight = (s: string, n: number) => (plainSize(s) ? `${n}${s}` : `${s} ×${n}`);
/** Where there is room: "3 bộ S", "3 bộ cỡ 41". */
export const setsWide = (s: string, n: number) => (plainSize(s) ? `${n} bộ ${s}` : `${n} bộ cỡ ${s}`);
