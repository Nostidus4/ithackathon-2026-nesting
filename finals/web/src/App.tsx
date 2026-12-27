import { useEffect, useLayoutEffect, useRef, useState } from "react";
import "./components/showcase.css";
import { Assistant, CheckTab, Lazy, PlanTab, RatioTab, Report, prefetch, prefetchIdle } from "./lazy";
import { InputSection } from "./components/Sidebar";
import clsx from "clsx";
import { ArrowRight } from "lucide-react";
import { AppProvider, useApp } from "./store";
import { Sidebar } from "./components/Sidebar";
import { AiNoteButton } from "./components/AiNote";
import { UxProvider, navigate } from "./ux";
import { TeamButton } from "./components/Team";
import { HistoryButton } from "./components/HistoryButton";
import { Tabs, ToastProvider } from "./components/ui";
import { ErrorBoundary } from "./components/ErrorBoundary";

const TABS = [
  { id: "plan", label: "Kế hoạch cắt" },
  { id: "ratio", label: "Giác theo cỡ" },
  { id: "check", label: "Kiểm tra file" },
] as const;

type TabId = (typeof TABS)[number]["id"];
/** Each tab has its own address, so Back, Forward and reload work. (#/xem/<token> is the share link and is handled in main.tsx.) */
const HASH: Record<TabId, string> = { plan: "#/ke-hoach", ratio: "#/theo-co", check: "#/kiem-tra" };
/** The front page while an order is open: the order, its result and a running job stay as they are. */
const HOME = "#/trang-chinh";
const tabFromHash = (): TabId => (Object.keys(HASH) as TabId[]).find((t) => HASH[t] === location.hash) ?? "plan";

function Shell() {
  const [tab, setTab] = useState<TabId>(tabFromHash);
  const [ai, setAi] = useState(false);
  const { report, input, inputName, planJob } = useApp();
  const [home, setHome] = useState(() => location.hash === HOME);
  const homeRef = useRef(home);
  homeRef.current = home;
  const main = useRef<HTMLElement>(null);
  const [seen, setSeen] = useState<Set<string>>(() => new Set(["plan"]));
  useEffect(() => {
    setSeen((s) => (s.has(tab) ? s : new Set(s).add(tab)));
  }, [tab]);
  // warm the likely next chunks while idle: the plan screen first, then the rest
  useEffect(() => {
    prefetchIdle("plan", "assistant", "ratio", "check", "report", "present", "editor");
  }, []);
  useEffect(() => {
    // other parts (history drawer) ask for a tab, for example after reopening a stored ratio run
    const h = (e: Event) => {
      const t = (e as CustomEvent<string>).detail;
      if (TABS.some((x) => x.id === t)) go(t as (typeof TABS)[number]["id"]);
    };
    window.addEventListener("app:tab", h);
    return () => window.removeEventListener("app:tab", h);
  });
  const scroll = useRef<Record<string, number>>({});
  const order = useRef<string[]>(TABS.map((t) => t.id));
  const tabRef = useRef(tab);
  tabRef.current = tab;
  useEffect(() => {
    // Back / Forward / a typed address change only the hash
    const h = () => {
      const next = tabFromHash(),
        atHome = location.hash === HOME;
      if (next === tabRef.current && atHome === homeRef.current) return;
      scroll.current[tabRef.current] = main.current?.scrollTop ?? 0;
      navigate(
        () => {
          setTab(next);
          setHome(atHome);
        },
        order.current.indexOf(next) > order.current.indexOf(tabRef.current) ? "forward" : "back",
      );
    };
    window.addEventListener("hashchange", h);
    return () => window.removeEventListener("hashchange", h);
  }, []);
  // switching tabs keeps each tab's scroll position; a new/other order starts at the top
  const goRef = useRef<(t: "plan") => void>(() => {});
  useEffect(() => {
    const on = () => goRef.current("plan");
    window.addEventListener("view:desk", on);
    return () => window.removeEventListener("view:desk", on);
  }, []);
  const go = (next: (typeof TABS)[number]["id"]) => {
    if (next === tab && !home) return;
    scroll.current[tab] = main.current?.scrollTop ?? 0;
    if (location.hash !== HASH[next]) history.pushState(null, "", HASH[next]); // pushState does not fire hashchange, so this is not handled twice
    navigate(
      () => {
        setTab(next);
        setHome(false);
      },
      home || order.current.indexOf(next) > order.current.indexOf(tab) ? "forward" : "back",
    );
  };
  const goHome = () => {
    if (tab === "plan" && (home || !input)) {
      main.current?.scrollTo({ top: 0, behavior: "smooth" });
      return;
    }
    scroll.current[tab] = main.current?.scrollTop ?? 0;
    if (location.hash !== HOME) history.pushState(null, "", HOME);
    navigate(() => {
      setTab("plan");
      setHome(true);
    }, "back");
  };
  const firstInput = useRef(input);
  useEffect(() => {
    // an order was opened or closed: leave the front page
    if (firstInput.current === input) return;
    firstInput.current = input;
    if (location.hash === HOME) history.replaceState(null, "", HASH.plan);
    setHome(false);
  }, [input]);
  goRef.current = go;
  useLayoutEffect(() => {
    main.current?.scrollTo(0, home ? 0 : (scroll.current[tab] ?? 0));
  }, [tab, home]);
  useLayoutEffect(() => {
    scroll.current = {};
    main.current?.scrollTo(0, 0);
    main.current?.parentElement?.scrollTo(0, 0);
  }, [input]);
  const landing = tab === "plan" && (!input || home);
  const running = planJob.busy;
  return (
    <>
      <div className="app-shell flex h-full flex-col">
        <header className="flex shrink-0 flex-wrap items-center gap-x-6 gap-y-0 border-b border-line bg-ink px-4 text-white">
          <button
            className="brand"
            onClick={goHome}
            aria-label="Nếp · Trang chính"
            title="Về trang chính"
            data-testid="home"
          >
            <img src="/images/nep.svg?v=2" width="103" height="38" alt="Nếp" />
          </button>
          <nav className="flex self-stretch">
            <Tabs
              value={tab}
              onChange={go}
              onHover={(t) => prefetch(t as "ratio" | "check" | "plan")}
              label="Chức năng"
              className="items-center gap-1.5"
              tabs={TABS.map((t) => ({ id: t.id, label: t.label, testid: "tab-" + t.id }))}
            />
          </nav>
          <div className="ml-auto flex items-center gap-2">
            <HistoryButton />
            <TeamButton />
            <AiNoteButton open={ai} setOpen={setAi} />
          </div>
        </header>
        <div className="flex min-h-0 flex-1 flex-col overflow-y-auto min-[900px]:flex-row min-[900px]:overflow-visible">
          {!landing && (
            <aside
              className={clsx(
                "scroll-thin w-full shrink-0 min-[900px]:w-[340px] min-[900px]:overflow-y-auto xl:w-[360px]",
                tab === "check" && "hidden",
              )}
            >
              <Sidebar
                showRun={tab === "plan"}
                assistant={
                  input ? (
                    <Lazy fallback={<div className="h-[49px]" />}>
                      <Assistant />
                    </Lazy>
                  ) : (
                    <div className="flex h-[49px] items-center gap-2 border-b border-line px-4 text-[13px] text-muted">
                      <span className="font-semibold text-fg">Trợ lý</span>
                      <span>Chọn đơn hàng để dùng</span>
                    </div>
                  )
                }
              />
            </aside>
          )}
          <main
            ref={main}
            className={clsx(
              "nep-main scroll-thin min-w-0 flex-1 p-4 min-[900px]:overflow-y-auto",
              tab === "plan" && input && !home && "max-[899px]:pb-24",
            )}
          >
            <div className={tab === "plan" ? "" : "hidden"}>
              <ErrorBoundary label="Kế hoạch cắt">
                {input && (
                  <div className={home ? "hidden" : ""}>
                    <Lazy>
                      <PlanTab />
                    </Lazy>
                  </div>
                )}
                {landing && (
                  <>
                    {input && (
                      <button className="resume" onClick={() => go("plan")} data-testid="resume">
                        <span>
                          {running ? "Đang tính" : "Đang mở"} đơn <b>{inputName}</b>
                        </span>
                        <span className="resume-go">
                          Quay lại <ArrowRight size={16} />
                        </span>
                      </button>
                    )}
                    <InputSection landing />
                  </>
                )}
              </ErrorBoundary>
            </div>
            {seen.has("ratio") && (
              <div className={tab === "ratio" ? "" : "hidden"}>
                <ErrorBoundary label="Giác theo cỡ">
                  {input ? (
                    <Lazy>
                      <RatioTab />
                    </Lazy>
                  ) : (
                    <InputSection landing compact />
                  )}
                </ErrorBoundary>
              </div>
            )}
            {seen.has("check") && (
              <div className={tab === "check" ? "" : "hidden"}>
                <ErrorBoundary label="Kiểm tra file">
                  <Lazy>
                    <CheckTab />
                  </Lazy>
                </ErrorBoundary>
              </div>
            )}
          </main>
        </div>
      </div>
      {report && (
        <ErrorBoundary label="Báo cáo">
          <Lazy>
            <Report />
          </Lazy>
        </ErrorBoundary>
      )}
    </>
  );
}
export function App() {
  return (
    <AppProvider>
      <UxProvider>
        <ToastProvider>
          <Shell />
        </ToastProvider>
      </UxProvider>
    </AppProvider>
  );
}
