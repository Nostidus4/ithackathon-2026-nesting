import type { Drawable } from "../types";

/** Camera: k = zoom relative to "fit" (1 = whole fabric visible), (cx, cy) = world point at the canvas centre (mm). */
export interface View { k: number; cx: number; cy: number }
export const homeView = (L: number, W: number): View => ({ k: 1, cx: L / 2, cy: W / 2 });
export const MIN_K = 0.85, MAX_K = 60;

export interface RenderOpts {
  view: View;
  colorBy: "kit" | "type";
  theme: "light" | "dark";
  /** Kit hovered/selected: every other kit is dimmed. */
  highlightKit: number | null;
  showBlocks: boolean;
  /** Diff overlay: draw only outlines in `outlineColor`, no fill, no fabric. */
  outlineOnly?: boolean;
  outlineColor?: string;
  /** Per-kit alpha multiplier (used by "first n kits" fallback replay). */
  kitAlpha?: (kit: number) => number;
  hoverItem?: number | null;
  /** One kit filled with the signal colour (e.g. "the 19th kit"). */
  accentKit?: number | null;
  /** Negative print: pieces solid ink on white, no outlines (waste becomes the figure). */
  negative?: boolean;
  /** Skip strokes (cheaper) while the camera is moving. */
  fast?: boolean;
}

/**
 * Renderer contract. Canvas 2D implements it today (canvas2d.ts); a three.js renderer
 * can implement the same interface for the 3D final round without touching any UI code.
 */
export interface LayoutRenderer {
  readonly kind: string;
  setDrawable(d: Drawable | null): void;
  resize(cssW: number, cssH: number, dpr: number): void;
  render(o: RenderOpts): void;
  /** Index into drawable.items under the CSS-pixel point, or null. */
  hitTest(px: number, py: number, view: View): number | null;
  toWorld(px: number, py: number, view: View): { x: number; y: number };
  /** px per mm at the given view. */
  scale(view: View): number;
  /** New view with zoom k2 such that the world point under CSS pixel (px,py) stays put. */
  zoomAt(view: View, px: number, py: number, k2: number): View;
  panBy(view: View, dxPx: number, dyPx: number): View;
  dispose(): void;
}

export function clampView(v: View): View {
  return { k: Math.min(MAX_K, Math.max(MIN_K, v.k)), cx: v.cx, cy: v.cy };
}
