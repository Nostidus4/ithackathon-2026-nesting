/** When the best plan of a run got better: points of the server's trace, for the line under the result. */
export type Point = { t: number; efficiency: number };

/** First result, the first within 1 point of the final one, and the moment the final one was found. */
export function milestones(trace: Point[]): { first: Point; near: Point | null; best: Point } | null {
  if (!trace.length) return null;
  const first = trace[0];
  let best = first;
  for (const p of trace) if (p.efficiency > best.efficiency) best = p;
  const near = trace.find((p) => p.efficiency >= best.efficiency - 1) ?? null;
  return { first, near: near && near.t > first.t && near.t < best.t ? near : null, best };
}

/** "3 phút 5 giây", for runs over a minute. */
export function minutes(t: number): string | null {
  const s = Math.round(t);
  return s < 60 ? null : `${Math.floor(s / 60)} phút ${s % 60} giây`;
}
