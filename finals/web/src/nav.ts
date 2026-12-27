import { flushSync } from "react-dom";

/* ---------- navigation transitions (shared helper) ----------
   navigate(update, dir) runs a state update inside a View Transition when the browser has them:
   the main area (view-transition-name: nep-main) fades and slides a little, forward or back, and
   named elements (nep-eff, nep-marker) morph. Without the API the update runs at once and the
   pane gets a plain CSS enter animation (html[data-nav]). A new call interrupts the one before. */
export type NavDir = "forward" | "back";
type VT = { finished: Promise<void>; skipTransition(): void };
let current: VT | null = null;
/** `shared` names which elements morph between the old and the new view ("thumb" or "marker"); see the html[data-vt] rules in index.css. */
export function navigate(update: () => void, dir: NavDir = "forward", shared?: "thumb" | "marker") {
  const root = document.documentElement;
  const doc = document as Document & { startViewTransition?: (cb: () => void) => VT };
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  root.dataset.nav = reduce ? "fade" : dir;
  if (shared && !reduce) root.dataset.vt = shared;
  else delete root.dataset.vt;
  current?.skipTransition();
  if (!doc.startViewTransition) {
    update();
    root.dataset.navPane = String(Date.now());
    window.setTimeout(() => {
      delete root.dataset.navPane;
    }, 400);
    return;
  }
  const t = doc.startViewTransition(() => {
    flushSync(update);
  });
  current = t;
  void t.finished.finally(() => {
    if (current === t) {
      current = null;
      delete root.dataset.nav;
      delete root.dataset.vt;
      document.querySelectorAll("[data-picked]").forEach((e) => e.removeAttribute("data-picked"));
    }
  });
}
