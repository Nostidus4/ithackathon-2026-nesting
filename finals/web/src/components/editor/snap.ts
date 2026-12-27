import type { BBox } from "../../geometry";

export interface Guide {
  x?: number;
  y?: number;
}

/** Snap a drag offset (world mm) to the cloth edges and to the edges of other pieces within 8 screen pixels. */
export function snapDelta(
  boxes: BBox[],
  dragSel: Set<number>,
  W: number,
  enabled: boolean,
  dx: number,
  dy: number,
  scale: number,
): { d: [number, number]; g: Guide[] } {
  if (!enabled || dragSel.size === 0) return { d: [dx, dy], g: [] };
  const th = 8 / scale;
  let sb: BBox | null = null;
  for (const i of dragSel) {
    const b = boxes[i];
    sb = sb
      ? { x0: Math.min(sb.x0, b.x0), y0: Math.min(sb.y0, b.y0), x1: Math.max(sb.x1, b.x1), y1: Math.max(sb.y1, b.y1) }
      : { ...b };
  }
  if (!sb) return { d: [dx, dy], g: [] };
  const m = { x0: sb.x0 + dx, x1: sb.x1 + dx, y0: sb.y0 + dy, y1: sb.y1 + dy };
  let bx = th,
    by = th,
    rx = dx,
    ry = dy;
  let gx: number | undefined, gy: number | undefined;
  const tryX = (d: number, line: number) => {
    if (Math.abs(d) < Math.abs(bx)) {
      bx = d;
      rx = dx + d;
      gx = line;
    }
  };
  const tryY = (d: number, line: number) => {
    if (Math.abs(d) < Math.abs(by)) {
      by = d;
      ry = dy + d;
      gy = line;
    }
  };
  tryX(-m.x0, 0);
  tryY(-m.y0, 0);
  tryY(W - m.y1, W);
  for (let i = 0; i < boxes.length; i++) {
    if (dragSel.has(i)) continue;
    const o = boxes[i];
    if (o.y1 > m.y0 - th && o.y0 < m.y1 + th) {
      tryX(o.x1 - m.x0, o.x1);
      tryX(o.x0 - m.x1, o.x0);
      tryX(o.x0 - m.x0, o.x0);
      tryX(o.x1 - m.x1, o.x1);
    }
    if (o.x1 > m.x0 - th && o.x0 < m.x1 + th) {
      tryY(o.y1 - m.y0, o.y1);
      tryY(o.y0 - m.y1, o.y0);
      tryY(o.y0 - m.y0, o.y0);
      tryY(o.y1 - m.y1, o.y1);
    }
  }
  const okx = Math.abs(bx) < th,
    oky = Math.abs(by) < th;
  const g: Guide[] = [];
  if (okx && gx !== undefined) g.push({ x: gx });
  if (oky && gy !== undefined) g.push({ y: gy });
  return { d: [okx ? rx : dx, oky ? ry : dy], g };
}
