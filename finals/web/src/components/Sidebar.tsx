import { useEffect } from "react";
import { Play } from "lucide-react";
import { useApp } from "../store";
import type { Mode } from "../types";
import { Button } from "./ui";
import { useUx } from "../ux";
import { InputSection } from "./SidebarOrder";
import { SettingsSection, MODES } from "./SidebarSettings";

export { InputSection, PieceThumb } from "./SidebarOrder";
export { RotModal } from "./SidebarSettings";

const MODE_SHORT = (m: Mode) => MODES.find((x) => x.v === m)!.label.toLowerCase();
function RunBar() {
  const { input, planJob, limitErrors, settings } = useApp();
  const { startPlan } = useUx();
  const running = planJob.busy;
  const blocked = !input
    ? "Chọn đơn hàng để bắt đầu."
    : Object.keys(limitErrors).length
      ? "Hãy nhập đủ giá trị giới hạn hoặc chọn Đề xuất."
      : null;
  const typed = Object.values(settings.limits).filter((l) => !l.auto).length;
  return (
    <div
      className="runbar bottom-0 z-30 max-[899px]:fixed max-[899px]:inset-x-0 max-[899px]:pb-[max(12px,env(safe-area-inset-bottom))] min-[900px]:sticky"
      data-testid="runbar"
    >
      {input && !blocked && (
        <div className="mb-2 hidden text-[12.5px] text-muted min-[900px]:block">
          Giác {MODE_SHORT(settings.mode)} · {typed ? `${typed} giới hạn tự nhập` : "giới hạn tự đề xuất"} · tối đa{" "}
          {settings.timeBudget} phút
        </div>
      )}
      <Button
        variant={planJob.state && !running ? "secondary" : "primary"}
        size="lg"
        className="w-full"
        onClick={startPlan}
        disabled={!!blocked}
        loading={running}
        data-testid="run"
        icon={<Play size={15} fill="currentColor" />}
      >
        {running ? "Đang tính..." : planJob.state ? "Tính lại kế hoạch cắt" : "Lập kế hoạch cắt"}
      </Button>
      {blocked && <div className="mt-1.5 text-[12.5px] text-muted">{blocked}</div>}
    </div>
  );
}

/** Slot for the assistant (components/Assistant.tsx): mounted just above the settings so it can fill them. */
export function Sidebar({ assistant, showRun = true }: { assistant?: React.ReactNode; showRun?: boolean } = {}) {
  // the assistant announces which settings it changed; pulse them so the change is seen
  useEffect(() => {
    const on = (e: Event) => {
      const keys = (e as CustomEvent<string[]>).detail ?? [];
      const hit = new Set<HTMLElement>();
      for (const k of keys)
        document.querySelectorAll<HTMLElement>(`[data-setting~="${k}"]`).forEach((el) => hit.add(el));
      hit.forEach((el) => {
        el.classList.remove("setting-pulse");
        void el.offsetWidth;
        el.classList.add("setting-pulse");
        window.setTimeout(() => el.classList.remove("setting-pulse"), 1700);
      });
    };
    window.addEventListener("settings:applied", on);
    return () => window.removeEventListener("settings:applied", on);
  }, []);
  return (
    <div className="side flex min-h-full flex-col">
      <div className="flex flex-1 flex-col gap-3">
        <InputSection />
        <SettingsSection showTime={showRun} />
        {assistant}
      </div>
      {showRun && <RunBar />}
    </div>
  );
}
