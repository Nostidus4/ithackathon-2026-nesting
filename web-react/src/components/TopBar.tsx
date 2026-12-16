import { BrainCircuit, Briefcase, Columns2, FileSearch, FlaskConical, LayoutDashboard, Moon, Search, ShieldCheck, Sun, Upload, Workflow, ScanSearch } from "lucide-react";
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

export const OPT_TABS = [
  { k: "compare", l: "So sánh", icon: Columns2 }, { k: "viewer", l: "Bố cục", icon: ScanSearch },
  { k: "insights", l: "Phân tích", icon: FlaskConical }, { k: "try", l: "Kiểm tra file", icon: Upload },
];

function Logo({ compact }: { compact?: boolean }) {
  return (
    <a href="#/" className="flex items-center gap-2.5 rounded-lg" aria-label="KAS-AI, về Tổng quan">
      <span className="grid h-8 w-8 shrink-0 place-items-center rounded-lg" style={{ background: "linear-gradient(135deg, var(--kas), var(--kas-strong))" }} aria-hidden>
        <svg viewBox="0 0 32 32" className="h-[18px] w-[18px]"><rect x="5" y="9" width="9" height="14" rx="1.5" fill="white" opacity=".95" /><rect x="15.5" y="9" width="5" height="6.5" rx="1.2" fill="white" opacity=".75" /><rect x="15.5" y="16.5" width="5" height="6.5" rx="1.2" fill="white" opacity=".75" /><rect x="22" y="9" width="5" height="14" rx="1.2" fill="white" opacity=".45" /></svg>
      </span>
      {!compact && <span className="leading-tight"><span className="block text-[14px] font-semibold tracking-tight">KAS-AI</span><span className="block text-[11px] text-muted">Sơ đồ cắt thông minh</span></span>}
    </a>
  );
}

export function Sidebar({ page }: { page: string }) {
  const { theme, toggleTheme, openEvidence } = useApp();
  return (
    <aside className="absolute inset-y-0 left-0 z-40 hidden w-16 border-r border-line bg-surface md:block lg:w-[232px]">
      <div className="sticky top-0 flex h-dvh flex-col">
      <div className="flex h-14 items-center px-4"><span className="lg:hidden"><Logo compact /></span><span className="hidden lg:block"><Logo /></span></div>
      <nav aria-label="Trang chính" className="mt-2 flex flex-1 flex-col gap-0.5 px-2.5" onKeyDown={onArrowNav}>
        <p className="eyebrow mb-1 hidden px-2.5 lg:block">Sản phẩm</p>
        {PAGES.map((p) => {
          const act = isActive(p.k, page);
          return (
            <Tip key={p.k} content={p.l} side="right">
              <a href={`#/${p.k}`} aria-current={act ? "page" : undefined}
                className={cn("group relative flex h-9 items-center gap-3 rounded-lg px-2.5 text-[13.5px] font-medium text-muted transition-colors hover:bg-surface2 hover:text-fg max-lg:justify-center",
                  act && "bg-kas-soft text-kas hover:bg-kas-soft hover:text-kas")}>
                {act && <span className="absolute -left-2.5 top-1.5 h-6 w-[3px] rounded-r bg-kas" aria-hidden />}
                <p.icon className="h-[18px] w-[18px] shrink-0" aria-hidden /><span className="hidden lg:inline">{p.l}</span>
                <span className="sr-only lg:hidden">{p.l}</span>
              </a>
            </Tip>);
        })}
        {OPT_ROUTES.includes(page) && (
          <div className="ml-[22px] mt-0.5 hidden flex-col gap-0.5 border-l border-line pl-3 lg:flex">
            {OPT_TABS.map((t) => (
              <a key={t.k} href={`#/${t.k}`} aria-current={page === t.k ? "page" : undefined}
                className={cn("rounded-md px-2 py-1 text-[12.5px] text-muted hover:text-fg", page === t.k && "font-medium text-fg")}>{t.l}</a>))}
          </div>)}
      </nav>
      <div className="space-y-0.5 border-t border-line p-2.5">
        <Tip content="Bằng chứng và nguồn" side="right">
          <button className="flex h-9 w-full items-center gap-3 rounded-lg px-2.5 text-[13px] text-muted hover:bg-surface2 hover:text-fg max-lg:justify-center" onClick={() => openEvidence()}>
            <FileSearch className="h-[18px] w-[18px]" aria-hidden /><span className="hidden lg:inline">Bằng chứng</span><span className="sr-only lg:hidden">Bằng chứng</span></button>
        </Tip>
        <Tip content={theme === "dark" ? "Giao diện sáng (T)" : "Giao diện tối (T)"} side="right">
          <button className="flex h-9 w-full items-center gap-3 rounded-lg px-2.5 text-[13px] text-muted hover:bg-surface2 hover:text-fg max-lg:justify-center" onClick={toggleTheme} aria-label="Đổi giao diện sáng/tối">
            {theme === "dark" ? <Sun className="h-[18px] w-[18px]" /> : <Moon className="h-[18px] w-[18px]" />}<span className="hidden lg:inline">{theme === "dark" ? "Giao diện sáng" : "Giao diện tối"}</span></button>
        </Tip>
      </div>
      </div>
    </aside>
  );
}

export function OptimiseNav({ page }: { page: string }) {
  return (
    <nav aria-label="Tối ưu sơ đồ" role="tablist" onKeyDown={onArrowNav}
      className="sticky top-14 z-30 flex h-11 items-center gap-1 overflow-x-auto border-b border-line bg-[color-mix(in_srgb,var(--bg)_90%,transparent)] px-4 backdrop-blur-md md:px-8 lg:hidden">
      {OPT_TABS.map((t) => (
        <a key={t.k} href={`#/${t.k}`} role="tab" aria-selected={page === t.k} aria-current={page === t.k ? "page" : undefined}
          className={cn("relative flex h-11 items-center gap-1.5 whitespace-nowrap px-2.5 text-[13px] font-medium text-muted hover:text-fg", page === t.k && "text-fg")}>
          <t.icon className="h-4 w-4" aria-hidden />{t.l}
          {page === t.k && <span className="absolute inset-x-2 bottom-0 h-0.5 rounded bg-kas" aria-hidden />}
        </a>))}
    </nav>
  );
}

export function TopBar({ page, title }: { page: string; title: string }) {
  const { theme, toggleTheme, openEvidence, openPalette } = useApp();
  const grp = OPT_ROUTES.includes(page) ? "Tối ưu sơ đồ" : null;
  return (
    <>
      <header className="sticky top-0 z-40 flex h-14 items-center gap-3 border-b border-line bg-[color-mix(in_srgb,var(--bg)_86%,transparent)] px-4 backdrop-blur-md md:px-8">
        <span className="md:hidden"><Logo compact /></span>
        <p className="flex min-w-0 items-center gap-1.5 text-[13px]">
          <span className="hidden text-muted sm:inline">KAS-AI</span><span className="hidden text-subtle sm:inline">/</span>
          {grp && <><span className="text-muted">{grp}</span><span className="text-subtle">/</span></>}
          <span className="truncate font-medium">{title}</span>
        </p>
        <div className="ml-auto flex items-center gap-1.5">
          <button className="hidden h-8 w-60 items-center gap-2 rounded-lg border border-line bg-surface px-2.5 text-[12.5px] text-muted transition-colors hover:border-line-strong sm:inline-flex" onClick={openPalette}>
            <Search className="h-3.5 w-3.5" /> Tìm instance, trang… <span className="kbd ml-auto">⌘K</span>
          </button>
          <Tip content="Tìm nhanh (⌘K)"><button className="btn btn-ghost btn-icon h-9 w-9 sm:hidden" onClick={openPalette} aria-label="Tìm nhanh"><Search className="h-[18px] w-[18px]" /></button></Tip>
          <button className="btn btn-sm h-8 md:hidden" onClick={() => openEvidence()} aria-label="Bằng chứng"><FileSearch className="h-4 w-4" /></button>
          <Tip content={theme === "dark" ? "Giao diện sáng (T)" : "Giao diện tối (T)"}>
            <button className="btn btn-ghost btn-icon h-9 w-9 md:hidden" onClick={toggleTheme} aria-label="Đổi giao diện sáng/tối">{theme === "dark" ? <Sun className="h-[18px] w-[18px]" /> : <Moon className="h-[18px] w-[18px]" />}</button>
          </Tip>
        </div>
      </header>
      <nav aria-label="Trang chính (di động)" className="fixed inset-x-0 bottom-0 z-40 grid grid-cols-5 border-t border-line bg-[color-mix(in_srgb,var(--surface)_94%,transparent)] pb-[env(safe-area-inset-bottom)] backdrop-blur-md md:hidden">
        {PAGES.map((p) => (
          <a key={p.k} href={`#/${p.k}`} aria-current={isActive(p.k, page) ? "page" : undefined}
            className={cn("flex h-14 flex-col items-center justify-center gap-0.5 text-[10.5px] font-medium text-muted", isActive(p.k, page) && "text-kas")}>
            <p.icon className="h-5 w-5" aria-hidden />{p.l}
          </a>))}
      </nav>
    </>
  );
}
