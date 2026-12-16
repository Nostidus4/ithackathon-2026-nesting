import { Command } from "cmdk";
import * as D from "@radix-ui/react-dialog";
import { useMemo } from "react";
import { BarChart3, BrainCircuit, Briefcase, FileSearch, Home, LayoutTemplate, Moon, Scale, ShieldCheck, Sun, Upload } from "lucide-react";
import { useApp } from "../lib/app";
import { go } from "../route";

export function CommandPalette({ open, onOpenChange }: { open: boolean; onOpenChange: (o: boolean) => void }) {
  const { s, theme, toggleTheme, openEvidence } = useApp();
  const run = (f: () => void) => () => { onOpenChange(false); setTimeout(f, 0); };
  const insts = useMemo(() => s.datasets.flatMap((d) => d.instances.map((i) => ({ i, ds: d.key, ub: s.instances[i].UB }))), [s]);
  const item = "flex cursor-pointer items-center gap-2.5 px-3 py-2 text-sm text-fg";
  return (
    <D.Root open={open} onOpenChange={onOpenChange}>
      <D.Portal>
        <D.Overlay className="ov fixed inset-0 z-[90] bg-black/40" />
        <D.Content aria-describedby={undefined} className="pop fixed left-1/2 top-[12vh] z-[100] w-[min(92vw,580px)] -translate-x-1/2 overflow-hidden border-2 border-[var(--ink)] bg-[var(--bg)]" style={{ boxShadow: "var(--shadow-md)" }}>
          <D.Title className="sr-only">Tìm nhanh</D.Title>
          <Command loop label="Tìm nhanh">
            <Command.Input autoFocus placeholder="Tìm bộ rập (vd. set_000278), phương pháp, trang…" className="serif h-14 w-full border-b border-[var(--ink)] bg-transparent px-4 text-[19px] text-fg outline-none placeholder:text-muted" />
            <Command.List className="scroll-thin max-h-[52vh] overflow-y-auto p-2">
              <Command.Empty className="px-3 py-6 text-center text-sm text-muted">Không tìm thấy.</Command.Empty>
              <Command.Group heading="Trang">
                <Command.Item className={item} value="overview tổng quan kas-ai" onSelect={run(() => go(""))}><Home className="h-4 w-4 text-muted" />Tổng quan KAS-AI</Command.Item>
                <Command.Item className={item} value="forecast dự báo tiêu hao ai gating conformal" onSelect={run(() => go("forecast"))}><BrainCircuit className="h-4 w-4 text-muted" />Dự báo tiêu hao</Command.Item>
                <Command.Item className={item} value="business doanh nghiệp roi hoàn vốn" onSelect={run(() => go("business"))}><Briefcase className="h-4 w-4 text-muted" />Doanh nghiệp (ROI)</Command.Item>
                <Command.Item className={item} value="verify kiểm chứng hợp lệ fresh150" onSelect={run(() => go("verify"))}><ShieldCheck className="h-4 w-4 text-muted" />Kiểm chứng</Command.Item>
                <Command.Item className={item} value="compare so sánh xếp hạng" onSelect={run(() => go("compare"))}><Scale className="h-4 w-4 text-muted" />So sánh phương pháp</Command.Item>
                <Command.Item className={item} value="viewer bố cục trình xem" onSelect={run(() => go("viewer"))}><LayoutTemplate className="h-4 w-4 text-muted" />Bố cục (viewer)</Command.Item>
                <Command.Item className={item} value="insights phân tích loss" onSelect={run(() => go("insights"))}><BarChart3 className="h-4 w-4 text-muted" />Phân tích</Command.Item>
                <Command.Item className={item} value="try kiểm tra upload tải lên" onSelect={run(() => go("try"))}><Upload className="h-4 w-4 text-muted" />Tự kiểm tra (upload)</Command.Item>
              </Command.Group>
              <Command.Group heading="Hành động">
                <Command.Item className={item} value="evidence bằng chứng nguồn dữ liệu" onSelect={run(() => openEvidence())}><FileSearch className="h-4 w-4 text-muted" />Mở bằng chứng và nguồn dữ liệu</Command.Item>
                <Command.Item className={item} value="theme giao diện sáng tối" onSelect={run(toggleTheme)}>{theme === "dark" ? <Sun className="h-4 w-4 text-muted" /> : <Moon className="h-4 w-4 text-muted" />}Đổi giao diện {theme === "dark" ? "sáng" : "tối"}</Command.Item>
              </Command.Group>
              <Command.Group heading="Phương pháp">
                {s.methods.filter((m) => m.emphasis !== "secondary" || m.role === "kas").map((m) => (
                  <Command.Item key={m.key} className={item} value={`method ${m.short_label} ${m.key}`} onSelect={run(() => go("compare"))}>
                    <span className="h-2.5 w-2.5" style={{ background: m.role === "kas" ? "var(--kas)" : m.role === "rival" ? "var(--rival-fill)" : "var(--base-fill)" }} />{m.short_label}
                    <span className="ml-auto text-xs text-muted">{m.group}</span></Command.Item>))}
              </Command.Group>
              <Command.Group heading={`Bộ rập (${insts.length})`}>
                {insts.map((x) => (
                  <Command.Item key={x.i} className={item} value={`instance ${x.i} ${x.ds}`} onSelect={run(() => go("viewer", { ds: x.ds, set: x.i }))}>
                    <LayoutTemplate className="h-4 w-4 text-muted" /><span className="mono text-[13px]">{x.i}</span><span className="ml-auto text-xs text-muted">{x.ds.replace("_", "-")} · UB {x.ub}</span>
                  </Command.Item>))}
              </Command.Group>
            </Command.List>
            <div className="flex items-center gap-3 border-t border-line px-4 py-2 text-xs text-muted"><span><span className="kbd">↑↓</span> chọn</span><span><span className="kbd">Enter</span> mở</span><span><span className="kbd">Esc</span> đóng</span></div>
          </Command>
        </D.Content>
      </D.Portal>
    </D.Root>
  );
}
