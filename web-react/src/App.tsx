import { lazy, Suspense, useEffect, useMemo, useState } from "react";
import { useSummary, } from "./lib/data";
import { useRoute, go } from "./route";
import { Ctx, useReducedMotion, useThemeState } from "./lib/app";
import { OPT_ROUTES, OptimiseNav, Sidebar, TopBar } from "./components/TopBar";
import { EvidenceDrawer } from "./components/EvidenceDrawer";
import { CommandPalette } from "./components/CommandPalette";
import { TipProvider } from "./components/ui/tooltip";
import { Callout, Skeleton } from "./components/ui/misc";

const Overview = lazy(() => import("./pages/Overview"));
const Forecast = lazy(() => import("./pages/Forecast"));
const Business = lazy(() => import("./pages/Business"));
const Verify = lazy(() => import("./pages/Verify"));
const Compare = lazy(() => import("./pages/Compare"));
const Viewer = lazy(() => import("./pages/Viewer"));
const Insights = lazy(() => import("./pages/Insights"));
const Try = lazy(() => import("./pages/Try"));

const KNOWN = ["", "compare", "viewer", "insights", "try", "forecast", "business", "verify"];

function PageSkeleton() {
  return (
    <div className="mx-auto max-w-[1280px] space-y-5 px-4 py-8 md:px-8" aria-busy="true" aria-label="Đang tải">
      <Skeleton className="h-8 w-1/3" /><Skeleton className="h-4 w-1/2" />
      <Skeleton className="h-[340px] w-full" />
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-36" />)}</div>
    </div>
  );
}

export default function App() {
  const { summary, error } = useSummary();
  const route = useRoute();
  const [theme, toggleTheme] = useThemeState();
  const reduceMotion = useReducedMotion();
  const [evidence, setEvidence] = useState<{ open: boolean; anchor?: string }>({ open: false });
  const [palette, setPalette] = useState(false);

  // global shortcuts: Ctrl/Cmd+K, "/" palette, T theme, G then O/C/V/I/F/B/K navigation
  useEffect(() => {
    let g = 0;
    const onKey = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement;
      const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName) || el.isContentEditable;
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setPalette((p) => !p); return; }
      if (typing || e.metaKey || e.ctrlKey || e.altKey) return;
      if (e.key === "/") { e.preventDefault(); setPalette(true); return; }
      if (e.key.toLowerCase() === "t" && !g) { toggleTheme(); return; }
      if (e.key.toLowerCase() === "g") { g = performance.now(); return; }
      if (g && performance.now() - g < 1200) {
        const m: Record<string, string> = { o: "", c: "compare", v: "viewer", i: "insights", t: "try", f: "forecast", b: "business", k: "verify" };
        const k = e.key.toLowerCase(); if (k in m) { go(m[k]); } g = 0;
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [toggleTheme]);

  const ctx = useMemo(() => summary ? ({
    s: summary, theme, toggleTheme, reduceMotion,
    openEvidence: (anchor?: string) => setEvidence({ open: true, anchor }), openPalette: () => setPalette(true),
  }) : null, [summary, theme, toggleTheme, reduceMotion]);

  const page = KNOWN.includes(route.page) ? route.page : "404";
  const names: Record<string, string> = { "": "Tổng quan", compare: "So sánh", viewer: "Bố cục", insights: "Phân tích", try: "Kiểm tra file", forecast: "Dự báo tiêu hao", business: "Doanh nghiệp", verify: "Kiểm chứng", "404": "Không tìm thấy" };
  useEffect(() => { document.title = `${names[page]} · KAS-AI`; }, [page]); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <TipProvider>
      {ctx ? (
        <Ctx.Provider value={ctx}>
          <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-[200] focus:rounded-lg focus:bg-surface focus:px-3 focus:py-2">Bỏ qua điều hướng</a>
          <div className="relative min-h-dvh md:pl-16 lg:pl-[232px]">
          <Sidebar page={page === "404" ? "" : page} />
          <TopBar page={page === "404" ? "" : page} title={names[page]} />
          {OPT_ROUTES.includes(page) && <OptimiseNav page={page} />}
          <main id="main" className={page === "viewer" ? "" : "pb-20 md:pb-0"}>
            <Suspense fallback={<PageSkeleton />}>
              {page === "" && <Overview />}
              {page === "forecast" && <Forecast />}
              {page === "business" && <Business />}
              {page === "verify" && <Verify />}
              {page === "compare" && <Compare q={route.q} />}
              {page === "viewer" && <Viewer q={route.q} />}
              {page === "insights" && <Insights />}
              {page === "try" && <Try />}
              {page === "404" && <div className="mx-auto max-w-xl px-6 py-24"><Callout kind="warn">Trang không tồn tại. <a className="underline" href="#/">Về trang đầu</a></Callout></div>}
            </Suspense>
          </main>
          </div>
          <EvidenceDrawer open={evidence.open} anchor={evidence.anchor} onOpenChange={(o) => setEvidence((e) => ({ ...e, open: o }))} />
          <CommandPalette open={palette} onOpenChange={setPalette} />
        </Ctx.Provider>
      ) : (
        <>
          <div className="h-14 border-b border-line" />
          <main id="main">
            {error ? <div className="mx-auto max-w-xl px-6 py-24"><Callout kind="warn">Không tải được dữ liệu ({error}). Hãy mở trang qua HTTP (không mở trực tiếp bằng file://).</Callout></div> : <PageSkeleton />}
          </main>
        </>
      )}
    </TipProvider>
  );
}
