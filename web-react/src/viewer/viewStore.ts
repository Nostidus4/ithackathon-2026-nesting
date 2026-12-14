import { useRef } from "react";
import { clampView, homeView, type View } from "./renderer";

/** Tiny external store: the camera lives outside React so pan/zoom never re-renders the page (60 fps). */
export class ViewStore {
  private v: View; private subs = new Set<() => void>();
  constructor(public L: number, public W: number) { this.v = homeView(L, W); }
  get() { return this.v; }
  set(v: View) {
    const c = clampView(v);
    if (c.k === this.v.k && c.cx === this.v.cx && c.cy === this.v.cy) return;
    this.v = c; this.subs.forEach((f) => f());
  }
  home() { this.set(homeView(this.L, this.W)); }
  subscribe(f: () => void) { this.subs.add(f); return () => { this.subs.delete(f); }; }
}
export function useViewStore(L: number, W: number) {
  const r = useRef<ViewStore | null>(null);
  if (!r.current) r.current = new ViewStore(L, W);
  return r.current;
}
