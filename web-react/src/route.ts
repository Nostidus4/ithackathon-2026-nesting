import { useEffect, useState } from "react";

export interface Route { page: string; q: URLSearchParams }
export function parseHash(): Route {
  const h = window.location.hash.replace(/^#\/?/, "");
  const [p, qs] = h.split("?");
  return { page: p || "overview", q: new URLSearchParams(qs || "") };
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
