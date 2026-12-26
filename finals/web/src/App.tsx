import { useState } from "react";
import clsx from "clsx";
import { AppProvider, useApp } from "./store";
import { Sidebar } from "./components/Sidebar";
import { PlanTab } from "./components/PlanTab";
import { RatioTab } from "./components/RatioTab";
import { CheckTab } from "./components/CheckTab";
import { Report } from "./components/Report";
import { AI_NOTE, AiNoteButton } from "./components/AiNote";

const TABS = [{ id: "plan", label: "Lập kế hoạch cắt" }, { id: "ratio", label: "Giác theo tỷ lệ cỡ" }, { id: "check", label: "Kiểm tra file" }] as const;

function Shell() {
  const [tab, setTab] = useState<(typeof TABS)[number]["id"]>("plan"); const [ai, setAi] = useState(false); const { report } = useApp();
  return (
    <>
      <div className="app-shell flex h-full flex-col">
        <header className="flex shrink-0 items-center gap-6 border-b border-line bg-ink px-4 text-white">
          <div className="py-2.5 text-[15px] font-semibold tracking-tight">Giác sơ đồ và lập kế hoạch cắt</div>
          <nav className="flex self-stretch" role="tablist">
            {TABS.map((t) => <button key={t.id} role="tab" aria-selected={tab === t.id} onClick={() => setTab(t.id)} data-testid={"tab-" + t.id}
              className={clsx("px-4 text-[13.5px] font-medium transition-colors", tab === t.id ? "bg-bg text-ink" : "text-white/75 hover:bg-white/10 hover:text-white")}>{t.label}</button>)}
          </nav>
          <div className="ml-auto"><AiNoteButton open={ai} setOpen={setAi} /></div>
        </header>
        <div className="flex min-h-0 flex-1">
          <aside className={clsx("scroll-thin w-[340px] shrink-0 overflow-y-auto border-r border-line bg-white", tab === "check" && "hidden")}>
            <Sidebar />
            <div className="px-4 py-3 text-[11.5px] leading-snug text-muted"><b>Minh bạch AI.</b> {AI_NOTE}</div>
          </aside>
          <main className="scroll-thin min-w-0 flex-1 overflow-y-auto p-4">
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
export function App() { return <AppProvider><Shell /></AppProvider>; }
