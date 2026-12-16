import { useEffect, useState } from "react";

export interface Route { page: string; q: URLSearchParams }
// Old routes keep working: #/overview -> #/, #/analysis -> #/insights, #/upload -> #/try
const ALIAS: Record<string, string> = { overview: "", analysis: "insights", upload: "try", story: "", optimise: "compare", ai: "forecast", roi: "business" };
export function parseHash(): Route {
  const h = window.location.hash.replace(/^#\/?/, "");
  const [p0, qs] = h.split("?");
  const p = p0 in ALIAS ? ALIAS[p0] : p0;
  if (p !== p0) history.replaceState(null, "", `#/${p}${qs ? "?" + qs : ""}`);
  return { page: p, q: new URLSearchParams(qs || "") };
}
export function useRoute(): Route {
  const [r, setR] = useState(parseHash());
  useEffect(() => {
    const f = () => setR(parseHash());
    window.addEventListener("hashchange", f);
    return () => window.removeEventListener("hashchange", f);
  }, []);
  return r;
}
export function setQuery(page: string, q: Record<string, string>) {
  const sp = new URLSearchParams(q);
  history.replaceState(null, "", `#/${page}?${sp.toString()}`);
}
export function go(page: string, q?: Record<string, string>) {
  window.location.hash = `/${page}${q ? "?" + new URLSearchParams(q).toString() : ""}`;
}
export const href = (page: string, q?: Record<string, string>) => `#/${page}${q ? "?" + new URLSearchParams(q).toString() : ""}`;
