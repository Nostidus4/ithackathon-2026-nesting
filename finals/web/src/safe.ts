/** Min / max of a list without spreading it into arguments (a very long list overflows the stack in `Math.max(...list)`). */
export function maxOf(a: readonly number[], empty = -Infinity): number {
  let m = empty,
    first = true;
  for (const v of a)
    if (first || v > m) {
      m = v;
      first = false;
    }
  return m;
}
export function minOf(a: readonly number[], empty = Infinity): number {
  let m = empty,
    first = true;
  for (const v of a)
    if (first || v < m) {
      m = v;
      first = false;
    }
  return m;
}
