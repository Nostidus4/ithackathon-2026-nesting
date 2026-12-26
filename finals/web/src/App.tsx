import { StylePicker } from "./components/Showcase";

import { useLayoutEffect, useRef, useState } from "react";
import clsx from "clsx";
import { AppProvider, useApp } from "./store";
import { Sidebar } from "./components/Sidebar";
import { PlanTab } from "./components/PlanTab";
import { RatioTab } from "./components/RatioTab";
import { CheckTab } from "./components/CheckTab";
import { Report } from "./components/Report";
import { AiNoteButton } from "./components/AiNote";
import { Assistant } from "./components/Assistant";
import { UxProvider } from "./ux";
import { TeamButton } from "./components/Team";
import { ToastProvider } from "./components/ui";

const TABS = [{ id: "plan", label: "Kế hoạch cắt" }, { id: "ratio", label: "Giác theo cỡ" }, { id: "check", label: "Kiểm tra file" }] as const;

function Shell() {
  const [tab, setTab] = useState<(typeof TABS)[number]["id"]>("plan"); const [ai, setAi] = useState(false); const { report, input } = useApp();
  const main = useRef<HTMLElement>(null);
  useLayoutEffect(() => {
    main.current?.scrollTo(0, 0);
    main.current?.parentElement?.scrollTo(0, 0);
  }, [input, tab]);
  const landing = tab === "plan" && !input;
  return (
    <>
      <div className="app-shell flex h-full flex-col">
        <header className="flex shrink-0 flex-wrap items-center gap-x-6 gap-y-0 border-b border-line bg-ink px-4 text-white">
          <button className="brand" onClick={() => setTab("plan")} aria-label="Nếp · Kế hoạch cắt"><img src="/images/nep.svg" width="103" height="38" alt="Nếp" /></button>
          <nav className="flex self-stretch" role="tablist">
            {TABS.map((t) => <button key={t.id} role="tab" aria-selected={tab === t.id} onClick={() => setTab(t.id)} data-testid={"tab-" + t.id}
              className={clsx("px-4 text-[13.5px] font-medium transition-colors", tab === t.id ? "bg-bg text-ink" : "text-white/75 hover:bg-white/10 hover:text-white")}>{t.label}</button>)}
          </nav>
          <div className="ml-auto flex items-center gap-2"><StylePicker /><TeamButton /><AiNoteButton open={ai} setOpen={setAi} /></div>
        </header>
        <div className="flex min-h-0 flex-1 flex-col overflow-y-auto lg:flex-row lg:overflow-visible">
          {!landing && <aside className={clsx("scroll-thin w-full shrink-0 border-b border-line bg-white lg:w-[340px] lg:overflow-y-auto lg:border-b-0 lg:border-r xl:w-[360px]", tab === "check" && "hidden")}>
            <Assistant />
            <Sidebar showRun={tab === "plan"} />
          </aside>}
          <main ref={main} className="scroll-thin min-w-0 flex-1 p-4 lg:overflow-y-auto">
            <div className={tab === "plan" ? "" : "hidden"}><PlanTab /></div>
            <div className={tab === "ratio" ? "" : "hidden"}><RatioTab /></div>
            <div className={tab === "check" ? "" : "hidden"}><CheckTab /></div>
          </main>
        </div>
      </div>
      {report && <Report />}
    </>
  );
}
export function App() { return <AppProvider><UxProvider><ToastProvider><Shell /></ToastProvider></UxProvider></AppProvider>; }
