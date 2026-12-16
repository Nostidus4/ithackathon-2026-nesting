import type { DefGeom, Drawable } from "../types";
import { kitPalette, typeColors } from "../lib/data";
import { MAX_K, MIN_K, type LayoutRenderer, type RenderOpts, type View } from "./renderer";

const LOD_TOL = [0, 2, 5, 12, 30]; // mm

function rdp(pts: number[], tol: number): number[] {
  const n = pts.length / 2;
  if (n <= 5 || tol <= 0) return pts;
  const keep = new Uint8Array(n);
  keep[0] = 1; keep[n - 1] = 1;
  const stack: [number, number][] = [[0, n - 1]];
  while (stack.length) {
    const [a, b] = stack.pop()!;
    const ax = pts[2 * a], ay = pts[2 * a + 1], dx = pts[2 * b] - ax, dy = pts[2 * b + 1] - ay;
    const len = Math.hypot(dx, dy) || 1e-9;
    let md = 0, mi = -1;
    for (let i = a + 1; i < b; i++) {
      const d = Math.abs((pts[2 * i] - ax) * dy - (pts[2 * i + 1] - ay) * dx) / len;
      if (d > md) { md = d; mi = i; }
    }
    if (md > tol && mi >= 0) { keep[mi] = 1; stack.push([a, mi], [mi, b]); }
  }
  const out: number[] = [];
  for (let i = 0; i < n; i++) if (keep[i]) out.push(pts[2 * i], pts[2 * i + 1]);
  return out.length >= 6 ? out : pts;
}

interface DefPaths { lods: (Path2D | null)[]; simp: (number[] | null)[] }

export class Canvas2DRenderer implements LayoutRenderer {
  readonly kind = "canvas2d";
  private ctx: CanvasRenderingContext2D;
  private d: Drawable | null = null;
  private w = 1; private h = 1; private dpr = 1;
  private paths: DefPaths[] = [];
  private css: Record<string, string> = {}; private cssTheme = "";
  private hatch: CanvasPattern | null = null;
  private PAD_X: number; private PAD_TOP: number; private RULER_H: number; private bare: boolean;
  /** bare = no ruler/labels and a 2 px margin (used by the minimap). */
  constructor(private canvas: HTMLCanvasElement, bare = false, private rulerOn = true) {
    this.bare = bare; this.PAD_X = bare ? 2 : 18; this.PAD_TOP = bare ? 2 : 18; this.RULER_H = bare || !rulerOn ? 0 : 30;
    const c = canvas.getContext("2d", { alpha: true });
    if (!c) throw new Error("Canvas 2D không khả dụng");
    this.ctx = c;
  }
  setDrawable(d: Drawable | null) {
    if (d?.defs !== this.d?.defs) this.paths = (d?.defs ?? []).map(() => ({ lods: LOD_TOL.map(() => null), simp: LOD_TOL.map(() => null) }));
    this.d = d;
  }
  resize(w: number, h: number, dpr: number) {
    this.w = Math.max(1, w); this.h = Math.max(1, h); this.dpr = dpr;
    this.canvas.width = Math.round(this.w * dpr); this.canvas.height = Math.round(this.h * dpr);
  }
  private tokens(theme: string) {
    if (this.cssTheme === theme) return this.css;
    const cs = getComputedStyle(document.documentElement);
    const g = (n: string) => cs.getPropertyValue(n).trim();
    this.css = { sheet: g("--sheet"), sheetLine: g("--sheet-line"), tail: g("--tail"), line: g("--piece-line"), kas: g("--kas"), muted: g("--muted"),
      blockA: g("--block-a"), text: g("--text"), surface: g("--surface"), rival: g("--rival-fill"), bg: g("--bg"), negInk: g("--neg-ink"), negSheet: g("--neg-sheet"), kasSoft: g("--kas-soft") };
    this.cssTheme = theme;
    // hatch pattern for the unused tail
    const pc = document.createElement("canvas"); pc.width = pc.height = 10;
    const px = pc.getContext("2d")!; px.strokeStyle = this.css.sheetLine; px.globalAlpha = 0.5; px.lineWidth = 1;
    px.beginPath(); px.moveTo(0, 10); px.lineTo(10, 0); px.stroke();
    this.hatch = this.ctx.createPattern(pc, "repeat");
    return this.css;
  }
  // ----- camera
  private fit() {
    const L = this.d?.L ?? 6000, W = this.d?.W ?? 1500;
    return Math.min((this.w - 2 * this.PAD_X) / L, (this.h - this.PAD_TOP - this.RULER_H - (this.bare ? 2 : this.rulerOn ? 8 : 18)) / W);
  }
  scale(v: View) { return this.fit() * v.k; }
  private origin(v: View) {
    const s = this.scale(v); const areaH = this.h - this.RULER_H;
    return { ox: this.w / 2 - v.cx * s, oy: areaH / 2 + this.PAD_TOP / 2 + v.cy * s, s };
  }
  toWorld(px: number, py: number, v: View) {
    const { ox, oy, s } = this.origin(v);
    return { x: (px - ox) / s, y: (oy - py) / s };
  }
  zoomAt(v: View, px: number, py: number, k2: number): View {
    const k = Math.min(MAX_K, Math.max(MIN_K, k2));
    const p = this.toWorld(px, py, v); const s2 = this.fit() * k; const c0 = (this.h - this.RULER_H) / 2 + this.PAD_TOP / 2;
    return { k, cx: p.x - (px - this.w / 2) / s2, cy: p.y - (c0 - py) / s2 };
  }
  panBy(v: View, dx: number, dy: number): View { const s = this.scale(v); return { k: v.k, cx: v.cx - dx / s, cy: v.cy + dy / s }; }
  // ----- geometry
  private path(di: number, sc: number): Path2D {
    const def = this.d!.defs[di]; const P = this.paths[di];
    const want = 0.8 / sc; let lod = 0;
    for (let i = 0; i < LOD_TOL.length; i++) if (LOD_TOL[i] <= want) lod = i;
    let p = P.lods[lod];
    if (!p) {
      p = new Path2D();
      if (def.r !== undefined) p.arc(0, 0, def.r, 0, Math.PI * 2);
      else {
        const pts = LOD_TOL[lod] ? rdp(def.pts, LOD_TOL[lod]) : def.pts;
        P.simp[lod] = pts;
        p.moveTo(pts[0], pts[1]);
        for (let i = 2; i < pts.length; i += 2) p.lineTo(pts[i], pts[i + 1]);
        p.closePath();
      }
      P.lods[lod] = p;
    }
    return p;
  }
  hitTest(px: number, py: number, v: View): number | null {
    if (!this.d) return null;
    const { x, y } = this.toWorld(px, py, v);
    const items = this.d.items, defs = this.d.defs;
    for (let i = items.length - 1; i >= 0; i--) {
      const it = items[i]; const def = defs[it.type];
      const dx = x - it.x, dy = y - it.y;
      if (dx * dx + dy * dy > def.rad * def.rad) continue;
      if (def.r !== undefined) return i;
      const c = Math.cos(it.th), s = Math.sin(it.th);
      const lx = c * dx + s * dy, ly = -s * dx + c * dy;
      if (inPoly(def, lx, ly)) return i;
    }
    return null;
  }
  // ----- drawing
  render(o: RenderOpts) {
    const ctx = this.ctx, d = this.d;
    ctx.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
    ctx.clearRect(0, 0, this.w, this.h);
    if (!d) return;
    const t = this.tokens(o.theme);
    const { ox, oy, s } = this.origin(o.view);
    const X = (x: number) => ox + x * s, Y = (y: number) => oy - y * s;
    const dark = o.theme === "dark";
    const kp = kitPalette(dark, this.bare), tc = typeColors(dark, d.defs.length);

    if (!o.outlineOnly) {
      // fabric
      ctx.fillStyle = o.negative ? t.negSheet : t.sheet; ctx.fillRect(X(0), Y(d.W), d.L * s, d.W * s);
      // blocks as alternating bands
      if (o.showBlocks && d.blocks && !this.bare) {
        d.blocks.forEach((b, i) => {
          if (i % 2 === 0) { ctx.fillStyle = t.blockA; ctx.fillRect(X(b[0]), Y(d.W), (b[1] - b[0]) * s, d.W * s); }
          const wpx = (b[1] - b[0]) * s;
          if (wpx > 34) { ctx.fillStyle = t.muted; ctx.font = "500 11px Archivo Variable, system-ui"; ctx.textAlign = "center"; ctx.fillText(`khối ${i + 1} · ${b[2]} bộ`, X((b[0] + b[1]) / 2), Y(d.W) - 5); }
        });
      }
      // unused tail
      if (d.xmax < d.L && !o.negative) { ctx.fillStyle = this.hatch ?? t.tail; ctx.fillRect(X(d.xmax), Y(d.W), (d.L - d.xmax) * s, d.W * s); }
    }

    // pieces
    const vx0 = (0 - ox) / s, vx1 = (this.w - ox) / s, vy1 = (oy - 0) / s, vy0 = (oy - this.h) / s;
    const dimOthers = o.highlightKit != null;
    ctx.lineJoin = "round";
    const lw = this.bare ? 0.4 : s < 0.15 ? 0.7 : 0.9;
    ctx.lineWidth = lw / s;
    const strokeOn = !o.fast || s > 0.4 || d.items.length < 1500;
    for (let i = 0; i < d.items.length; i++) {
      const it = d.items[i]; const def = d.defs[it.type];
      if (it.x + def.rad < vx0 || it.x - def.rad > vx1 || it.y + def.rad < vy0 || it.y - def.rad > vy1) continue;
      let a = it.a ?? 1;
      if (o.kitAlpha) a *= o.kitAlpha(it.kit);
      if (dimOthers && it.kit !== o.highlightKit) a *= 0.45;
      if (a <= 0.01) continue;
      const c = Math.cos(it.th), sn = Math.sin(it.th);
      ctx.setTransform(this.dpr * s * c, -this.dpr * s * sn, -this.dpr * s * sn, -this.dpr * s * c, this.dpr * X(it.x), this.dpr * Y(it.y));
      ctx.globalAlpha = a;
      const p = this.path(it.type, s);
      if (o.outlineOnly) { ctx.strokeStyle = o.outlineColor ?? t.rival; ctx.lineWidth = 1.6 / s; ctx.stroke(p); continue; }
      const acc = (o.accentKit != null && it.kit === o.accentKit) || (dimOthers && it.kit === o.highlightKit);
      if (o.negative) { ctx.fillStyle = acc ? t.kas : t.negInk; ctx.fill(p); }
      else {
        ctx.fillStyle = acc ? t.kas : o.colorBy === "kit" ? kp[it.kit % kp.length][it.type % 3] : tc[it.type];
        ctx.fill(p);
        if (strokeOn) { ctx.strokeStyle = t.line; ctx.lineWidth = lw / s; ctx.stroke(p); }
      }
      if (o.hoverItem === i) { ctx.strokeStyle = t.text; ctx.lineWidth = 2.5 / s; ctx.globalAlpha = 1; ctx.stroke(p); }
    }
    ctx.globalAlpha = 1;
    ctx.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);

    if (!o.outlineOnly) {
      // fabric border + xmax line
      ctx.strokeStyle = t.sheetLine; ctx.lineWidth = 1; ctx.strokeRect(X(0) - .5, Y(d.W) - .5, d.L * s + 1, d.W * s + 1);
      ctx.strokeStyle = t.kas; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.moveTo(X(d.xmax), Y(d.W) - 6); ctx.lineTo(X(d.xmax), Y(0) + 6); ctx.stroke();
      if (!this.bare && this.rulerOn) this.ruler(o, s, ox);
    }
  }
  private ruler(o: RenderOpts, s: number, ox: number) {
    const ctx = this.ctx, t = this.css; const top = this.h - this.RULER_H;
    ctx.fillStyle = t.bg; ctx.fillRect(0, top, this.w, this.RULER_H);
    ctx.strokeStyle = t.text; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(0, top + 0.5); ctx.lineTo(this.w, top + 0.5); ctx.stroke();
    const steps = [10, 20, 50, 100, 200, 500, 1000, 2000]; let step = 1000;
    for (const st of steps) if (st * s >= 56) { step = st; break; }
    const x0 = Math.max(0, Math.floor((0 - ox) / s / step) * step), x1 = Math.min(this.d!.L, (this.w - ox) / s);
    ctx.fillStyle = t.text; ctx.font = "11px JetBrains Mono Variable, ui-monospace"; ctx.textAlign = "center"; ctx.strokeStyle = t.text;
    ctx.beginPath();
    for (let x = x0; x <= x1 + 1e-6; x += step) {
      const px = Math.round(ox + x * s) + 0.5;
      if (px < 0 || px > this.w) continue;
      ctx.moveTo(px, top); ctx.lineTo(px, top + 6);
      if (px > 14 && px < this.w - 20) ctx.fillText(String(x), px, top + 20);
    }
    ctx.stroke();
    ctx.textAlign = "right"; ctx.fillText("mm", this.w - 6, top + 20);
  }
  dispose() { this.d = null; }
}

function inPoly(def: DefGeom, x: number, y: number) {
  const p = def.pts; let inside = false;
  for (let i = 0, j = p.length - 2; i < p.length; j = i, i += 2) {
    const xi = p[i], yi = p[i + 1], xj = p[j], yj = p[j + 1];
    if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}
