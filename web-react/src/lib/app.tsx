import { createContext, useContext, useEffect, useState } from "react";
import type { Summary } from "../types";

export type Theme = "light" | "dark";
export interface AppCtx { s: Summary; theme: Theme; toggleTheme(): void; openEvidence(anchor?: string): void; openPalette(): void; reduceMotion: boolean }
export const Ctx = createContext<AppCtx>(null as unknown as AppCtx);
export const useApp = () => useContext(Ctx);

export function useThemeState(): [Theme, () => void] {
  const [t, setT] = useState<Theme>(() => (document.documentElement.dataset.theme === "dark" ? "dark" : "light"));
  useEffect(() => {
    document.documentElement.dataset.theme = t;
    try { localStorage.setItem("kas-theme", t); } catch { /* ignore */ }
  }, [t]);
  return [t, () => setT((x) => (x === "dark" ? "light" : "dark"))];
}
export function useReducedMotion() {
  const [r, setR] = useState(() => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false);
  useEffect(() => {
    const m = window.matchMedia?.("(prefers-reduced-motion: reduce)"); if (!m) return;
    const f = () => setR(m.matches); m.addEventListener("change", f); return () => m.removeEventListener("change", f);
  }, []);
  return r;
}
