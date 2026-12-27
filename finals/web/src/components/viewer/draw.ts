import { centroid, pointInPoly, type BBox } from "../../geometry";
import { setInk, sizeInk, sizePattern, wash } from "../../colors";
import { niceStep } from "../../exporters";
import type { PieceAnim, View, ViewerProps } from "./types";

export const RULER_T = 22,
  RULER_L = 44,
  DIM_B = 40;
export const fmtM = (mm: number) =>
  (mm / 1000).toLocaleString("vi-VN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const ease = (k: number) => 1 - Math.pow(1 - k, 3);

/** everything the drawing functions read (and the few things they cache/clear), passed explicitly instead of closed over */
export interface DrawEnv {
  q: ViewerProps;
  size: { w: number; h: number; dpr: number };
  view: View;
  boxes: BBox[];
  pats: Record<string, CanvasPattern | null>;
  hatch: { current: CanvasPattern | null };
  pa: PieceAnim | null;
  flash: { current: { idx: number; t0: number } | null };
  hover: number | null;
}

export const patternFor = (env: DrawEnv, ctx: CanvasRenderingContext2D, sz: string) => {
  const kind = sizePattern(sz);
  if (kind === "none") return null;
  if (env.pats[kind] === undefined) {
    const pc = document.createElement("canvas");
    pc.width = pc.height = 8;
    const g = pc.getContext("2d")!;
    g.strokeStyle = "rgba(15,26,34,.55)";
    g.fillStyle = "rgba(15,26,34,.6)";
    g.lineWidth = 1;
    if (kind === "lines") {
      g.beginPath();
      g.moveTo(0, 2.5);
      g.lineTo(8, 2.5);
      g.moveTo(0, 6.5);
      g.lineTo(8, 6.5);
      g.stroke();
    } else if (kind === "dots") {
      g.beginPath();
      g.arc(2, 2, 1.1, 0, 7);
      g.arc(6, 6, 1.1, 0, 7);
      g.fill();
    } else {
      g.beginPath();
      g.moveTo(0.5, 0);
      g.lineTo(0.5, 8);
      g.moveTo(0, 0.5);
      g.lineTo(8, 0.5);
      g.stroke();
    }
    env.pats[kind] = ctx.createPattern(pc, "repeat");
  }
  return env.pats[kind];
};

const extCache = new WeakMap<object, [number, number]>();
const xExtent = (boxes: { x0: number }[]): [number, number] => {
  let r = extCache.get(boxes);
  if (!r) {
    let lo = Infinity,
      hi = -Infinity;
    for (const b of boxes) if (b) (lo = Math.min(lo, b.x0)), (hi = Math.max(hi, b.x0));
    r = [isFinite(lo) ? lo : 0, isFinite(hi) ? hi : 1];
    extCache.set(boxes, r);
  }
  return r;
};

/** per-piece animation offset (world mm) and opacity at time `now` */
export const animFor = (env: DrawEnv, i: number, now: number): { ox: number; oy: number; a: number } => {
  const a = env.pa;
  if (!a) return { ox: 0, oy: 0, a: 1 };
  const k = Math.min(1, (now - a.t0) / a.dur);
  if (a.kind === "appear") {
    // pieces are laid left to right: each fades in over 45% of the time, starting by its place along the width
    const ext = xExtent(env.boxes);
    const x = env.boxes[i] ? (env.boxes[i].x0 - ext[0]) / Math.max(1e-6, ext[1] - ext[0]) : 0;
    const kk = Math.max(0, Math.min(1, (k - x * 0.55) / 0.45));
    const e = ease(kk);
    return { ox: -(1 - e) * 12, oy: 0, a: e };
  }
  const f = a.from?.get(a.keys[i]);
  if (!f) return { ox: 0, oy: 0, a: ease(k) };
  const e = 1 - ease(k);
  return { ox: f[0] * e, oy: f[1] * e, a: 1 };
};

export const pathOf = (
  ctx: CanvasRenderingContext2D,
  v: [number, number][],
  sx: (x: number) => number,
  sy: (y: number) => number,
  ox: number,
  oy: number,
) => {
  ctx.beginPath();
  for (let k = 0; k < v.length; k++) {
    const X = sx(v[k][0] + ox),
      Y = sy(v[k][1] + oy);
    if (k) ctx.lineTo(X, Y);
    else ctx.moveTo(X, Y);
  }
  ctx.closePath();
};

/** the expensive static layer: cloth, pieces (except those being dragged), labels, limit lines, rulers */
export const drawBase = (env: DrawEnv, ctx: CanvasRenderingContext2D, now: number) => {
  const q = env.q;
  const { w, h, dpr } = env.size;
  const { s, tx, ty } = env.view;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);
  const background = "#f7f9fc";
  ctx.fillStyle = background;
  ctx.fillRect(0, 0, w, h);
  const sx = (x: number) => tx + x * s,
    sy = (y: number) => ty + (q.W - y) * s;
  const L = Math.max(q.length, 1);
  ctx.fillStyle = "#fff";
  ctx.fillRect(sx(0), sy(q.W), L * s, q.W * s);
  const vx0 = (RULER_L - tx) / s,
    vx1 = (w - tx) / s,
    vy0 = q.W - (h - ty) / s,
    vy1 = q.W - (RULER_T - ty) / s;
  if (!env.hatch.current) {
    const pc = document.createElement("canvas");
    pc.width = pc.height = 8;
    const g = pc.getContext("2d")!;
    g.strokeStyle = "rgba(20,30,40,.55)";
    g.lineWidth = 1.2;
    g.beginPath();
    g.moveTo(-1, 9);
    g.lineTo(9, -1);
    g.moveTo(-1, 5);
    g.lineTo(5, -1);
    g.moveTo(3, 9);
    g.lineTo(9, 3);
    g.stroke();
    env.hatch.current = ctx.createPattern(pc, "repeat");
  }
  const bxs = env.boxes;
  const off = q.dragOffset;
  const sel = q.selected;
  const moving = (i: number) => !!(off && sel && sel.has(i));
  ctx.lineJoin = "round";
  const live = !!env.pa;
  const line = Math.max(0.9, Math.min(2.2, s * 5.5)); // about 5 mm of cloth, thinner when zoomed out
  for (let i = 0; i < q.placements.length; i++) {
    if (moving(i)) continue;
    const pl = q.placements[i];
    const b = bxs[i];
    const an = live ? animFor(env, i, now) : { ox: 0, oy: 0, a: 1 };
    const ox = an.ox,
      oy = an.oy;
    if (b.x1 + ox < vx0 || b.x0 + ox > vx1 || b.y1 + oy < vy0 || b.y0 + oy > vy1) continue;
    pathOf(ctx, pl.vertices, sx, sy, ox, oy);
    const col = q.colorBy === "set" ? setInk(pl.set_id) : sizeInk(pl.size);
    const muted = q.highlightSize && q.highlightSize !== pl.size;
    ctx.globalAlpha = an.a;
    ctx.fillStyle = muted ? "#fafbfd" : wash(col);
    ctx.fill();
    if (!muted && q.colorBy === "size" && q.patterns) {
      const pt = patternFor(env, ctx, pl.size);
      if (pt) {
        ctx.fillStyle = pt;
        ctx.fill();
      }
    }
    if (q.locked?.has(i) && env.hatch.current) {
      ctx.fillStyle = env.hatch.current;
      ctx.fill();
    }
    ctx.lineWidth = line;
    ctx.strokeStyle = muted ? "#d7dee8" : col;
    ctx.stroke();
    ctx.globalAlpha = 1;
  }
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  for (let i = 0; i < q.placements.length; i++) {
    if (moving(i)) continue;
    const b = bxs[i];
    const bw = (b.x1 - b.x0) * s,
      bh = (b.y1 - b.y0) * s;
    if (bw < 26 || bh < 12) continue;
    const an = live ? animFor(env, i, now) : { ox: 0, oy: 0, a: 1 };
    const ox = an.ox,
      oy = an.oy;
    if (b.x1 + ox < vx0 || b.x0 + ox > vx1 || b.y1 + oy < vy0 || b.y0 + oy > vy1) continue;
    ctx.globalAlpha = an.a;
    const pl = q.placements[i];
    const c = centroid(pl.vertices);
    const cx = sx(c[0] + ox),
      cy = sy(c[1] + oy);
    if (q.presentation) {
      if (!q.labels || bw < 66 || bh < 32 || (q.highlightSize && q.highlightSize !== pl.size)) {
        ctx.globalAlpha = 1;
        continue;
      }
      const label = pl.size + "  ·  " + pl.piece_id;
      ctx.font = "600 " + (bh > 65 ? 14 : 12) + "px 'Inter Variable', system-ui, sans-serif";
      const half = ctx.measureText(label).width / 2 + 5;
      if (
        half * 2 > bw ||
        ![-half, 0, half].every((dx) => [-10, 10].every((dy) => pointInPoly(c[0] + dx / s, c[1] + dy / s, pl.vertices)))
      ) {
        ctx.globalAlpha = 1;
        continue;
      }
      if (q.patterns) {
        ctx.fillStyle = "#ffffffdf";
        ctx.fillRect(cx - half, cy - 10, half * 2, 20);
      }
      ctx.fillStyle = "#102341";
      ctx.fillText(label, cx, cy);
      ctx.globalAlpha = 1;
      continue;
    }
    const L2 = Math.min(bw * 0.4, Math.max(34, Math.min(bw, bh) * 0.35));
    const dirR = (pl.rotation ?? 0) === 0;
    const ink = q.colorBy === "set" ? setInk(pl.set_id) : sizeInk(pl.size);
    ctx.strokeStyle = ink;
    ctx.fillStyle = ink;
    ctx.lineWidth = 1.2;
    const ay = cy + (q.labels && bh > 30 ? 8 : 0);
    ctx.beginPath();
    ctx.moveTo(cx - L2 / 2, ay);
    ctx.lineTo(cx + L2 / 2, ay);
    ctx.stroke();
    const hx = dirR ? cx + L2 / 2 : cx - L2 / 2,
      d = dirR ? -1 : 1;
    ctx.beginPath();
    ctx.moveTo(hx, ay);
    ctx.lineTo(hx + d * 5, ay - 3);
    ctx.lineTo(hx + d * 5, ay + 3);
    ctx.closePath();
    ctx.fill();
    if (q.labels && bh > 34 && bw > 52) {
      const cand =
        bw > 150
          ? [`${pl.size} · ${pl.piece_id} · bộ ${pl.set_id}`, `${pl.size} · ${pl.piece_id}`, pl.piece_id]
          : [`${pl.size} · ${pl.piece_id}`, pl.piece_id];
      let txt = "";
      let fs = 10;
      const maxFs = Math.min(17, bh / 3.2);
      for (const cd of cand) {
        ctx.font = "700 10px 'Inter Variable', system-ui, sans-serif";
        const f = Math.min(maxFs, ((bw * 0.88) / ctx.measureText(cd).width) * 10);
        if (f >= (cd === pl.piece_id ? 8 : 10)) {
          txt = cd;
          fs = f;
          break;
        }
      }
      if (txt) {
        ctx.font = `700 ${fs.toFixed(1)}px 'Inter Variable', system-ui, sans-serif`;
        ctx.lineWidth = 3;
        ctx.strokeStyle = "rgba(255,255,255,.85)";
        ctx.strokeText(txt, cx, cy - 4);
        ctx.fillStyle = "#0e151b";
        ctx.fillText(txt, cx, cy - 4);
      }
    }
    ctx.globalAlpha = 1;
  }
  // padlocks: the lock state is visible at a glance
  if (q.locked && q.locked.size) {
    for (const i of q.locked) {
      const b = bxs[i];
      if (!b || moving(i)) continue;
      const bw = (b.x1 - b.x0) * s;
      if (bw < 16) continue;
      if (b.x1 < vx0 || b.x0 > vx1 || b.y1 < vy0 || b.y0 > vy1) continue;
      const X = sx(b.x0) + 4,
        Y = sy(b.y1) + 4,
        u = Math.min(1.25, Math.max(0.8, bw / 70));
      ctx.save();
      ctx.translate(X, Y);
      ctx.scale(u, u);
      ctx.fillStyle = "#0f1a22";
      ctx.strokeStyle = "#0f1a22";
      ctx.lineWidth = 1.6;
      ctx.beginPath();
      ctx.arc(6, 5, 3.6, Math.PI, 0);
      ctx.stroke();
      ctx.fillRect(1.5, 5.5, 9, 7);
      ctx.fillStyle = "#fff";
      ctx.fillRect(5.2, 7.6, 1.6, 3);
      ctx.restore();
    }
  }
  ctx.lineWidth = q.presentation ? 1 : 1.5;
  ctx.strokeStyle = q.presentation ? "#9daabb" : "#16202a";
  ctx.strokeRect(sx(0), sy(q.W), L * s, q.W * s);
  const yb = sy(0) + 16;
  const dim = (x0: number, x1: number, y: number, label: string, col: string) => {
    ctx.strokeStyle = col;
    ctx.lineWidth = 1.3;
    ctx.setLineDash([]);
    ctx.beginPath();
    ctx.moveTo(x0, y);
    ctx.lineTo(x1, y);
    ctx.moveTo(x0, y - 5);
    ctx.lineTo(x0, y + 5);
    ctx.moveTo(x1, y - 5);
    ctx.lineTo(x1, y + 5);
    ctx.stroke();
    ctx.font = "600 12px 'Inter Variable', system-ui, sans-serif";
    ctx.textBaseline = "middle";
    ctx.textAlign = "center";
    const tw = ctx.measureText(label).width;
    const cxm = Math.max(RULER_L + tw / 2 + 6, Math.min((x0 + x1) / 2, w - tw / 2 - 6));
    ctx.fillStyle = background;
    ctx.fillRect(cxm - tw / 2 - 3, y - 8, tw + 6, 16);
    ctx.fillStyle = col;
    ctx.fillText(label, cxm, y);
  };
  if (!q.presentation) dim(sx(0), sx(L), yb, `Sơ đồ dài ${fmtM(L)} m`, "#16202a");
  if (q.limitLength && q.limitLength > 0) {
    const T = q.limitLength;
    const fits = L <= T + 0.5;
    const col = fits ? "#1b6f47" : "#b3261e";
    if (fits && T > L) {
      ctx.fillStyle = "rgba(27,111,71,.10)";
      ctx.fillRect(sx(L), sy(q.W), (T - L) * s, q.W * s);
    }
    ctx.setLineDash([7, 4]);
    ctx.lineWidth = 2;
    ctx.strokeStyle = col;
    ctx.beginPath();
    ctx.moveTo(sx(T), sy(q.W) - 8);
    ctx.lineTo(sx(T), sy(0) + 8);
    ctx.stroke();
    ctx.setLineDash([]);
    const longT =
      `Bàn cắt ${fmtM(T)} m${q.limitKind === "user" ? " (bạn nhập)" : " (đề xuất)"}` +
      (fits ? ` · còn dư ${fmtM(T - L)} m, sơ đồ vừa bàn` : ` · vượt ${fmtM(L - T)} m, KHÔNG vừa`);
    const shortT = `Bàn cắt ${fmtM(T)} m` + (fits ? ` · dư ${fmtM(T - L)} m` : ` · vượt ${fmtM(L - T)} m`);
    ctx.font = "600 12px 'Inter Variable', system-ui, sans-serif"; // same font as dim(): pick the text that fits between the two ends
    const room = Math.max(0, Math.min(w, sx(T)) - Math.max(RULER_L, sx(0))) - 24;
    dim(sx(0), sx(T), yb + 22, ctx.measureText(longT).width < room ? longT : shortT, col);
  }
  ctx.fillStyle = "#f8f9fa";
  ctx.fillRect(0, 0, w, RULER_T);
  ctx.fillRect(0, 0, RULER_L, h);
  ctx.strokeStyle = "#b9c0c7";
  ctx.lineWidth = 1;
  ctx.beginPath();
  ctx.moveTo(0, RULER_T + 0.5);
  ctx.lineTo(w, RULER_T + 0.5);
  ctx.moveTo(RULER_L + 0.5, 0);
  ctx.lineTo(RULER_L + 0.5, h);
  ctx.stroke();
  ctx.fillStyle = "#3a4651";
  ctx.font = "10.5px 'JetBrains Mono Variable', monospace";
  ctx.textBaseline = "middle";
  const stepX = niceStep(Math.max(1, 90 / s), 1);
  ctx.textAlign = "left";
  for (let x = Math.ceil(Math.max(0, vx0) / stepX) * stepX; x <= vx1 && x <= L + stepX; x += stepX) {
    const X = sx(x);
    if (X < RULER_L) continue;
    ctx.beginPath();
    ctx.moveTo(X + 0.5, RULER_T - 6);
    ctx.lineTo(X + 0.5, RULER_T);
    ctx.stroke();
    ctx.fillText(String(Math.round(x)), X + 3, RULER_T / 2 - 1);
  }
  const stepY = niceStep(Math.max(1, 46 / s), 1);
  ctx.textAlign = "right";
  for (let y = 0; y <= q.W + 1e-6; y += stepY) {
    const Y = sy(y);
    if (Y < RULER_T || Y > h) continue;
    ctx.beginPath();
    ctx.moveTo(RULER_L - 6, Y + 0.5);
    ctx.lineTo(RULER_L, Y + 0.5);
    ctx.stroke();
    ctx.fillText(String(Math.round(y)), RULER_L - 8, Y);
  }
  ctx.textAlign = "center";
  ctx.fillStyle = "#5d6874";
  ctx.fillText("mm", RULER_L / 2, RULER_T / 2);
};

/** cheap dynamic layer drawn over the cached base: dragged pieces, red conflicts, hover, selection, guides */
export const drawOverlay = (env: DrawEnv, ctx: CanvasRenderingContext2D, now: number) => {
  const q = env.q;
  const { w, dpr } = env.size;
  const { s, tx, ty } = env.view;
  void w;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  const sx = (x: number) => tx + x * s,
    sy = (y: number) => ty + (q.W - y) * s;
  const off = q.dragOffset;
  const sel = q.selected;
  const pl = q.placements;
  ctx.lineJoin = "round";
  ctx.save();
  ctx.beginPath();
  ctx.rect(RULER_L, RULER_T, env.size.w - RULER_L, env.size.h - RULER_T);
  ctx.clip();
  const an = (i: number) => (env.pa ? animFor(env, i, now) : { ox: 0, oy: 0, a: 1 });
  // conflicts
  const bad = new Set<number>();
  q.overlap?.forEach((i) => bad.add(i));
  q.outside?.forEach((i) => bad.add(i));
  for (const i of bad) {
    if (!pl[i]) continue;
    const mv = !!(off && sel?.has(i));
    const a = an(i);
    pathOf(ctx, pl[i].vertices, sx, sy, mv ? off![0] : a.ox, mv ? off![1] : a.oy);
    ctx.fillStyle = "rgba(214,69,69,.5)";
    ctx.fill();
    ctx.lineWidth = 1.8;
    ctx.strokeStyle = "#8b1111";
    ctx.stroke();
  }
  if (q.overlapPairs?.length) {
    for (const [i, j] of q.overlapPairs) {
      if (!pl[i] || !pl[j]) continue;
      const oi = off && sel?.has(i) ? off : null,
        oj = off && sel?.has(j) ? off : null;
      ctx.save();
      pathOf(ctx, pl[i].vertices, sx, sy, oi ? oi[0] : 0, oi ? oi[1] : 0);
      ctx.clip();
      pathOf(ctx, pl[j].vertices, sx, sy, oj ? oj[0] : 0, oj ? oj[1] : 0);
      ctx.fillStyle = "rgba(190,20,20,.85)";
      ctx.fill();
      ctx.restore();
    }
  }
  // dragged pieces (not in the base layer)
  if (off && sel) {
    for (const i of sel) {
      if (!pl[i]) continue;
      const b = env.boxes[i];
      ctx.setLineDash([4, 3]);
      pathOf(ctx, pl[i].vertices, sx, sy, 0, 0);
      ctx.lineWidth = 1;
      ctx.strokeStyle = "rgba(11,92,173,.55)";
      ctx.stroke();
      ctx.setLineDash([]);
      void b;
      pathOf(ctx, pl[i].vertices, sx, sy, off[0], off[1]);
      if (!bad.has(i)) {
        ctx.globalAlpha = 0.85;
        ctx.fillStyle = wash(q.colorBy === "set" ? setInk(pl[i].set_id) : sizeInk(pl[i].size), 0.28);
        ctx.fill();
        ctx.globalAlpha = 1;
      }
      ctx.lineWidth = 1.8;
      ctx.strokeStyle = q.colorBy === "set" ? setInk(pl[i].set_id) : sizeInk(pl[i].size);
      ctx.stroke();
    }
  }
  // hover
  const hv = env.hover;
  if (hv !== null && pl[hv] && !(off && sel?.has(hv))) {
    const a = an(hv);
    pathOf(ctx, pl[hv].vertices, sx, sy, a.ox, a.oy);
    ctx.fillStyle = "rgba(255,255,255,.35)";
    ctx.fill();
    ctx.lineWidth = 2;
    ctx.strokeStyle = "#0b5cad";
    ctx.stroke();
  }
  // selection outline
  if (sel)
    for (const i of sel) {
      if (!pl[i]) continue;
      pathOf(ctx, pl[i].vertices, sx, sy, off?.[0] || 0, off?.[1] || 0);
      ctx.lineWidth = 2.6;
      ctx.strokeStyle = "#0b5cad";
      ctx.stroke();
    }
  // flash on "go to piece"
  const f = env.flash.current;
  if (f && pl[f.idx]) {
    const k = (now - f.t0) / 1800;
    if (k < 1) {
      const pulse = 0.5 + 0.5 * Math.sin(k * Math.PI * 7);
      pathOf(ctx, pl[f.idx].vertices, sx, sy, 0, 0);
      ctx.lineWidth = 3 + 3 * pulse;
      ctx.strokeStyle = `rgba(214,69,69,${0.9 - k * 0.6})`;
      ctx.stroke();
    } else env.flash.current = null;
  }
  // snap guides
  if (q.guides?.length) {
    ctx.setLineDash([5, 4]);
    ctx.lineWidth = 1.2;
    ctx.strokeStyle = "#d4469c";
    for (const g of q.guides) {
      ctx.beginPath();
      if (g.x !== undefined) {
        ctx.moveTo(sx(g.x) + 0.5, RULER_T);
        ctx.lineTo(sx(g.x) + 0.5, env.size.h);
      }
      if (g.y !== undefined) {
        ctx.moveTo(RULER_L, sy(g.y) + 0.5);
        ctx.lineTo(env.size.w, sy(g.y) + 0.5);
      }
      ctx.stroke();
    }
    ctx.setLineDash([]);
  }
  ctx.restore();
};
