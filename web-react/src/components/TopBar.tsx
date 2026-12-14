import { BarChart3, BookOpen, FileSearch, LayoutTemplate, Moon, Scale, Search, Sun, Upload } from "lucide-react";
import { useApp } from "../lib/app";
import { cn } from "../lib/utils";
import { Tip } from "./ui/tooltip";

export const PAGES = [
  { k: "", l: "Câu chuyện", icon: BookOpen },
  { k: "compare", l: "So sánh", icon: Scale },
  { k: "viewer", l: "Bố cục", icon: LayoutTemplate },
  { k: "insights", l: "Phân tích", icon: BarChart3 },
  { k: "try", l: "Kiểm tra", icon: Upload },
];

export function TopBar({ page }: { page: string }) {
  const { theme, toggleTheme, openEvidence, openPalette } = useApp();
  return (
    <>
      <header className="sticky top-0 z-40 flex h-14 items-center gap-3 border-b border-line bg-[color-mix(in_srgb,var(--bg)_88%,transparent)] px-4 backdrop-blur-md md:px-6">
        <a href="#/" className="flex items-center gap-2.5 rounded-lg">
          <span className="grid h-8 w-8 place-items-center rounded-[9px] bg-kas" aria-hidden>
            <svg viewBox="0 0 32 32" className="h-5 w-5"><path d="M6 23l7-14 5 9 3-5 5 10z" fill="var(--bg)" /></svg>
          </span>
          <span className="text-[15px] font-semibold tracking-tight">KAS</span>
          <span className="hidden text-[13px] text-muted lg:inline">Kit-Aware Sparrow</span>
        </a>
        <nav aria-label="Trang chính" className="ml-3 hidden items-center gap-0.5 md:flex">
          {PAGES.map((p) => (
            <a key={p.k} href={`#/${p.k}`} aria-current={page === p.k ? "page" : undefined}
              className={cn("rounded-lg px-3 py-1.5 text-sm font-medium text-muted transition-colors hover:text-fg", page === p.k && "bg-surface2 text-fg")}>{p.l}</a>
          ))}
        </nav>
        <div className="ml-auto flex items-center gap-1.5">
          <button className="btn btn-sm hidden h-9 w-56 justify-start gap-2 font-normal text-muted sm:inline-flex" onClick={openPalette}>
            <Search className="h-4 w-4" /> Tìm instance, trang… <span className="kbd ml-auto">⌘K</span>
          </button>
          <Tip content="Tìm nhanh (⌘K)"><button className="btn btn-ghost btn-icon h-10 w-10 sm:hidden" onClick={openPalette} aria-label="Tìm nhanh"><Search className="h-[18px] w-[18px]" /></button></Tip>
          <button className="btn btn-sm h-9" onClick={() => openEvidence()}><FileSearch className="h-4 w-4" /><span className="hidden sm:inline">Bằng chứng</span><span className="sr-only sm:hidden">Bằng chứng</span></button>
          <Tip content={theme === "dark" ? "Giao diện sáng (T)" : "Giao diện tối (T)"}>
            <button className="btn btn-ghost btn-icon h-10 w-10" onClick={toggleTheme} aria-label="Đổi giao diện sáng/tối">{theme === "dark" ? <Sun className="h-[18px] w-[18px]" /> : <Moon className="h-[18px] w-[18px]" />}</button>
          </Tip>
        </div>
      </header>
      <nav aria-label="Trang chính (di động)" className="fixed inset-x-0 bottom-0 z-40 grid grid-cols-5 border-t border-line bg-[color-mix(in_srgb,var(--surface)_94%,transparent)] pb-[env(safe-area-inset-bottom)] backdrop-blur-md md:hidden">
        {PAGES.map((p) => (
          <a key={p.k} href={`#/${p.k}`} aria-current={page === p.k ? "page" : undefined}
            className={cn("flex h-14 flex-col items-center justify-center gap-0.5 text-[11px] font-medium text-muted", page === p.k && "text-kas")}>
            <p.icon className="h-5 w-5" aria-hidden />{p.l}
          </a>
        ))}
      </nav>
    </>
  );
}
