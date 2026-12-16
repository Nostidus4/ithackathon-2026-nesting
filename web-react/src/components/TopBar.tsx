import { BrainCircuit, Briefcase, FileSearch, LayoutDashboard, Moon, Search, ShieldCheck, Sun, Workflow } from "lucide-react";
import { useApp } from "../lib/app";
import { cn } from "../lib/utils";
import { Tip } from "./ui/tooltip";
import { onArrowNav } from "./ds";

/** Group "optimise" covers the compare / viewer / insights / try routes (sub-nav in OptimiseNav). */
export const OPT_ROUTES = ["compare", "viewer", "insights", "try"];
export const PAGES = [
  { k: "", l: "Tổng quan", icon: LayoutDashboard },
  { k: "compare", l: "Tối ưu sơ đồ", icon: Workflow },
  { k: "forecast", l: "Dự báo tiêu hao", icon: BrainCircuit },
  { k: "business", l: "Doanh nghiệp", icon: Briefcase },
  { k: "verify", l: "Kiểm chứng", icon: ShieldCheck },
];
const isActive = (k: string, page: string) => (k === "compare" ? OPT_ROUTES.includes(page) : page === k);
/** Topic colour of each section of the app (KAS signal orange for the overview). */
export const TOPIC_COL: Record<string, string> = { "": "var(--kas)", compare: "var(--c-indigo)", forecast: "var(--c-teal)", business: "var(--c-ochre)", verify: "var(--c-plum)" };

export const OPT_TABS = [
  { k: "compare", l: "So sánh" }, { k: "viewer", l: "Bố cục" }, { k: "insights", l: "Phân tích" }, { k: "try", l: "Kiểm tra file" },
];

function Logo() {
  return (
    <a href="#/" className="serif flex items-baseline whitespace-nowrap text-[25px] leading-none tracking-[-0.01em]" aria-label="KAS-AI, về Tổng quan">
      <b className="font-semibold">KAS</b><span className="text-[var(--kas)]">-</span><i className="font-medium">AI</i>
    </a>
  );
}

/** Kept for API compatibility: the app no longer has a sidebar. */
export function Sidebar(_: { page: string }) { return null; }

export function OptimiseNav({ page }: { page: string }) {
  return (
    <nav aria-label="Tối ưu sơ đồ" role="tablist" onKeyDown={onArrowNav}
      className="sticky top-[62px] z-30 border-b border-line bg-[var(--bg)]">
      <div className="mx-auto flex h-11 max-w-[1440px] items-stretch gap-6 overflow-x-auto px-4 sm:px-6 md:px-10">
        <span className="hidden items-center text-[13px] text-muted sm:flex">Tối ưu sơ đồ</span>
        {OPT_TABS.map((t, i) => (
          <a key={t.k} href={`#/${t.k}`} role="tab" aria-selected={page === t.k} aria-current={page === t.k ? "page" : undefined}
            className={cn("relative flex items-center gap-1.5 whitespace-nowrap text-[13.5px] font-medium text-muted hover:text-fg", page === t.k && "text-fg")}>
            <span className="num text-[11px] text-subtle">0{i + 1}</span>{t.l}
            {page === t.k && <span className="absolute inset-x-0 bottom-0 h-[3px] bg-[var(--c-indigo)]" aria-hidden />}
          </a>))}
      </div>
    </nav>
  );
}

export function TopBar({ page }: { page: string; title: string }) {
  const { theme, toggleTheme, openEvidence, openPalette, s } = useApp();
  return (
    <>
      <header className="sticky top-0 z-40 border-b border-[var(--ink)] border-t-[5px] border-t-[var(--ink)] bg-[var(--bg)]">
        <div className="mx-auto flex h-14 max-w-[1440px] items-center gap-6 px-4 sm:px-6 md:px-10">
          <Logo />
          <nav aria-label="Trang chính" className="hidden h-full items-stretch gap-5 lg:flex" onKeyDown={onArrowNav}>
            {PAGES.map((p) => {
              const act = isActive(p.k, page);
              return (
                <a key={p.k} href={`#/${p.k}`} aria-current={act ? "page" : undefined}
                  className={cn("relative flex items-center whitespace-nowrap text-[14px] font-medium text-muted transition-colors hover:text-fg", act && "text-fg")}>
                  {p.l}{act && <span className="absolute inset-x-0 bottom-[-1px] h-[3px]" style={{ background: TOPIC_COL[p.k] }} aria-hidden />}
                </a>);
            })}
          </nav>
          <div className="ml-auto flex items-center gap-1">
            <button className="hidden h-8 items-center gap-2 border-b border-[var(--ink)] px-1 text-[13px] text-muted transition-colors hover:text-fg sm:inline-flex" onClick={openPalette}>
              <Search className="h-3.5 w-3.5" />Tìm bộ rập, trang <span className="kbd ml-2">⌘K</span>
            </button>
            <Tip content="Tìm nhanh (⌘K)"><button className="btn btn-ghost btn-icon h-9 w-9 sm:hidden" onClick={openPalette} aria-label="Tìm nhanh"><Search className="h-[18px] w-[18px]" /></button></Tip>
            <Tip content="Bằng chứng và nguồn"><button className="btn btn-ghost h-9 px-2 text-[13px] md:ml-3" onClick={() => openEvidence()} aria-label="Bằng chứng"><FileSearch className="h-4 w-4" /><span className="hidden xl:inline">Bằng chứng</span></button></Tip>
            <Tip content={theme === "dark" ? "Giao diện sáng (T)" : "Giao diện tối (T)"}>
              <button className="btn btn-ghost btn-icon h-9 w-9" onClick={toggleTheme} aria-label="Đổi giao diện sáng/tối">{theme === "dark" ? <Sun className="h-[18px] w-[18px]" /> : <Moon className="h-[18px] w-[18px]" />}</button>
            </Tip>
            <span className="num ml-2 hidden text-[11.5px] text-subtle 2xl:inline">dữ liệu {s.generated.slice(0, 10)}</span>
          </div>
        </div>
      </header>
      <nav aria-label="Trang chính (di động)" className="fixed inset-x-0 bottom-0 z-40 grid grid-cols-5 border-t-2 border-[var(--ink)] bg-[var(--bg)] pb-[env(safe-area-inset-bottom)] lg:hidden">
        {PAGES.map((p) => {
          const act = isActive(p.k, page);
          return (
            <a key={p.k} href={`#/${p.k}`} aria-current={act ? "page" : undefined}
              className={cn("relative flex h-14 flex-col items-center justify-center gap-0.5 text-[10.5px] font-medium text-muted", act && "text-fg")}>
              {act && <span className="absolute inset-x-3 top-0 h-[3px]" style={{ background: TOPIC_COL[p.k] }} aria-hidden />}
              <p.icon className="h-5 w-5" aria-hidden />{p.l}
            </a>);
        })}
      </nav>
    </>
  );
}
