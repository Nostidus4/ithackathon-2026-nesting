import { lazy, Suspense, useEffect, useState, type ComponentType, type ReactNode } from "react";
import { Skeleton } from "./components/ui";

/* Code-split screens. Each loader is also used to prefetch (idle or on hover), so opening one is instant. */
export const loaders = {
  plan: () => import("./components/PlanTab").then((m) => ({ default: m.PlanTab })),
  ratio: () => import("./components/RatioTab").then((m) => ({ default: m.RatioTab })),
  check: () => import("./components/CheckTab").then((m) => ({ default: m.CheckTab })),
  report: () => import("./components/Report").then((m) => ({ default: m.Report })),
  assistant: () => import("./components/Assistant").then((m) => ({ default: m.Assistant })),
  present: () => import("./components/Present"),
  editor: () => import("./components/EditorModal"),
  advisor: () => import("./components/TableAdvisor"),
};
export type Chunk = keyof typeof loaders;
export const PlanTab = lazy(loaders.plan);
export const RatioTab = lazy(loaders.ratio);
export const CheckTab = lazy(loaders.check);
export const Report = lazy(loaders.report);
export const Assistant = lazy(loaders.assistant);

const done = new Set<Chunk>();
export function prefetch(...names: Chunk[]) {
  for (const n of names)
    if (!done.has(n)) {
      done.add(n);
      void loaders[n]();
    }
}
/** Warm the chunks the user will probably open next, when the browser is idle. */
export function prefetchIdle(...names: Chunk[]) {
  const run = () => {
    const w = window as Window & { requestIdleCallback?: (cb: () => void, o?: { timeout: number }) => number };
    if (w.requestIdleCallback) w.requestIdleCallback(() => prefetch(...names), { timeout: 3000 });
    else window.setTimeout(() => prefetch(...names), 800);
  };
  // never compete with the first paint and the sample list: start after load plus a short pause
  if (document.readyState === "complete") window.setTimeout(run, 1500);
  else window.addEventListener("load", () => window.setTimeout(run, 1500), { once: true });
}

/** Skeleton with the final layout, shown only if loading takes longer than ~150 ms (no flash). */
export function DelayedFallback({ children }: { children?: ReactNode }) {
  const [show, set] = useState(false);
  useEffect(() => {
    const t = window.setTimeout(() => set(true), 150);
    return () => window.clearTimeout(t);
  }, []);
  return show ? (
    <>
      {children ?? (
        <div className="space-y-3" aria-busy>
          <Skeleton className="h-24 w-full" />
          <Skeleton className="h-64 w-full" />
        </div>
      )}
    </>
  ) : null;
}
export function Lazy({ children, fallback }: { children: ReactNode; fallback?: ReactNode }) {
  return <Suspense fallback={<DelayedFallback>{fallback}</DelayedFallback>}>{children}</Suspense>;
}
export type { ComponentType };
