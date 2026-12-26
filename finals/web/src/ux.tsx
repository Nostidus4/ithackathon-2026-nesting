import { flushSync } from "react-dom";
import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { useApp } from "./store";
import type { JobState, MarkerT, Plan, Settings } from "./types";

/** Table (bàn cắt) length that applies to a plan: the typed value, otherwise the value the software proposed. */
export function tableOf(plan: Plan): { mm: number | null; kind: "user" | "auto" } {
  return { mm: plan.suggested.max_length, kind: plan.suggested_source.max_length };
}
export const fits = (m: MarkerT, mm: number | null) => mm == null || m.length_mm <= mm + 0.5;
export function fitSummary(plan: Plan) {
  const t = tableOf(plan); const longest = plan.markers.reduce((a, m) => (m.length_mm > a.length_mm ? m : a), plan.markers[0]);
  const bad = plan.markers.filter((m) => !fits(m, t.mm));
  return { table: t.mm, kind: t.kind, longest, margin: t.mm == null || !longest ? null : t.mm - longest.length_mm, bad, ok: bad.length === 0 };
}
/* ---------- navigation transitions (shared helper) ----------
   navigate(update, dir) runs a state update inside a View Transition when the browser has them:
   the main area (view-transition-name: nep-main) fades and slides a little, forward or back, and
   named elements (nep-eff, nep-marker) morph. Without the API the update runs at once and the
   pane gets a plain CSS enter animation (html[data-nav]). A new call interrupts the one before. */
export type NavDir = "forward" | "back";
type VT = { finished: Promise<void>; skipTransition(): void };
let current: VT | null = null;
export function navigate(update: () => void, dir: NavDir = "forward") {
  const root = document.documentElement; const doc = document as Document & { startViewTransition?: (cb: () => void) => VT };
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  root.dataset.nav = reduce ? "fade" : dir;
  current?.skipTransition();
  if (!doc.startViewTransition) { update(); root.dataset.navPane = String(Date.now()); window.setTimeout(() => { delete root.dataset.navPane; }, 400); return; }
  const t = doc.startViewTransition(() => { flushSync(update); }); current = t;
  void t.finished.finally(() => { if (current === t) { current = null; delete root.dataset.nav; } });
}
export const clock = (t: number) => new Date(t).toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit", second: "2-digit" });

export interface Scenario { id: string; n: number; at: number; settings: Settings; job: JobState; best: Plan }
type LimitKey = "max_layers" | "max_sets" | "max_length";
interface Ux {
  scenarios: Scenario[]; openScenario: (s: Scenario) => void; activeScenario: string | null;
  startPlan: () => void; rerunWithLimit: (k: LimitKey, value: number | null) => void;
}
const C = createContext<Ux>(null as unknown as Ux);
export const useUx = () => useContext(C);

export function UxProvider({ children }: { children: ReactNode }) {
  const { input, buildRequest, planJob, plans, setEdit, setSelectedId, settings, patchSettings, runKey } = useApp();
  const [scenarios, setScenarios] = useState<Scenario[]>([]);
  const [pending, setPending] = useState(false); const [active, setActive] = useState<string | null>(null);
  const settingsAtStart = useRef<Settings>(settings); const recorded = useRef(new Set<string>());
  const plansRef = useRef(plans); plansRef.current = plans;

  useEffect(() => { setScenarios([]); setActive(null); recorded.current = new Set(); }, [runKey]);

  const startPlan = useCallback(() => {
    const r = buildRequest("plan"); if (!r) return;
    for (const p of plansRef.current) setEdit(p.id, null);
    settingsAtStart.current = settings; setActive(null); setSelectedId(null); void planJob.start(r);
  }, [buildRequest, planJob, setEdit, setSelectedId, settings]);

  const rerunWithLimit = useCallback((k: LimitKey, value: number | null) => {
    patchSettings({ limits: { ...settings.limits, [k]: value == null ? { auto: true, value: "" } : { auto: false, value: String(value) } } }); setPending(true);
  }, [patchSettings, settings.limits]);
  useEffect(() => { if (pending && !planJob.busy) { setPending(false); startPlan(); } });

  const st = planJob.state;
  useEffect(() => {
    if (!st || st.kind !== "plan" || st.status !== "done" || !st.plans.length || recorded.current.has(st.job_id)) return;
    recorded.current.add(st.job_id);
    const best = st.plans.find((p) => p.recommended) ?? st.plans[0];
    setScenarios((a) => [...a, { id: st.job_id, n: a.length + 1, at: Date.now(), settings: settingsAtStart.current, job: st, best }]); setActive(st.job_id);
  }, [st]);

  const openScenario = useCallback((s: Scenario) => {
    for (const p of plansRef.current) setEdit(p.id, null);
    patchSettings(s.settings); planJob.load(s.job); setSelectedId(null); setActive(s.id);
  }, [patchSettings, planJob, setEdit, setSelectedId]);

  useEffect(() => {
    const base = "Giác sơ đồ và lập kế hoạch cắt"; if (!input) { document.title = base; return; }
    document.title = planJob.busy && st ? `${Math.round((st.progress ?? 0) * 100)}% · ${base}` : base;
  }, [planJob.busy, st, input]);

  return <C.Provider value={{ scenarios, openScenario, activeScenario: active, startPlan, rerunWithLimit }}>{children}</C.Provider>;
}
