import type { ReactNode } from "react";
import clsx from "clsx";
import { Keyboard, Loader2, Lock, Redo2, RotateCw, Sparkles, Trash2, Undo2, Unlock } from "lucide-react";
import { Seg } from "../ui";

export interface ToolbarProps {
  canUndo: boolean;
  canRedo: boolean;
  undo: () => void;
  redo: () => void;
  canRotate: boolean;
  rotateLabel: string;
  rotateTitle: string;
  doRotate: () => void;
  hasSel: boolean;
  canLock: boolean;
  canUnlock: boolean;
  doLock: (lock: boolean) => void;
  doDelete: () => void;
  whole: boolean;
  setWhole: (v: boolean) => void;
  snap: boolean;
  setSnap: (v: boolean) => void;
  colorBy: "size" | "set";
  setColorBy: (v: "size" | "set") => void;
  labels: boolean;
  setLabels: (v: boolean) => void;
  openHelp: () => void;
  revert: () => void;
  doRenest: () => void;
  renestBusy: boolean;
  blockReason: string | null;
}

const Group = ({ children, label }: { children: ReactNode; label: string }) => (
  <div role="group" aria-label={label} className="flex shrink-0 items-center gap-1">
    {children}
  </div>
);
const Sep = () => <div className="h-5 w-px shrink-0 bg-line" aria-hidden />;
/** An icon button: same height as every other control, its name and shortcut in the tooltip. */
const Icon = ({ title, ...r }: { title: string } & React.ButtonHTMLAttributes<HTMLButtonElement>) => (
  <button
    type="button"
    className="btn btn-sm !w-8 !px-0"
    title={title}
    aria-label={title.replace(/ \(.*\)$/, "")}
    {...r}
  />
);
const Toggle = ({
  on,
  title,
  children,
  onClick,
}: {
  on: boolean;
  title: string;
  children: ReactNode;
  onClick: () => void;
}) => (
  <button
    type="button"
    className={clsx("btn btn-sm", on && "btn-on")}
    aria-pressed={on}
    title={title}
    onClick={onClick}
  >
    {children}
  </button>
);

/** The editor toolbar: history | edit selection | selection and snapping | view, then the two whole-marker actions on the right. One row, scrolls sideways on a phone. */
export function EditorToolbar(p: ToolbarProps) {
  return (
    <div
      className="flex items-center gap-2 overflow-x-auto border-b border-line bg-white px-3 py-1.5 scroll-thin sm:px-4"
      role="toolbar"
      aria-label="Công cụ chỉnh sơ đồ"
    >
      <Group label="Lịch sử">
        <Icon title="Hoàn tác (Ctrl+Z)" onClick={p.undo} disabled={!p.canUndo}>
          <Undo2 size={15} />
        </Icon>
        <Icon title="Làm lại (Ctrl+Shift+Z)" onClick={p.redo} disabled={!p.canRedo}>
          <Redo2 size={15} />
        </Icon>
      </Group>
      <Sep />
      <Group label="Chi tiết đang chọn">
        <button
          type="button"
          className="btn btn-sm whitespace-nowrap"
          onClick={p.doRotate}
          aria-disabled={!p.canRotate}
          title={p.rotateTitle}
          data-testid="rotate"
        >
          <RotateCw size={14} />
          {p.rotateLabel}
        </button>
        <Icon
          title="Khóa chi tiết đang chọn (L)"
          onClick={() => p.doLock(true)}
          disabled={!p.canLock}
          data-testid="lock"
        >
          <Lock size={15} />
        </Icon>
        <Icon title="Mở khóa (L)" onClick={() => p.doLock(false)} disabled={!p.canUnlock}>
          <Unlock size={15} />
        </Icon>
        <button
          type="button"
          className={clsx("btn btn-sm whitespace-nowrap", p.hasSel && "!border-bad/50 !text-bad hover:!bg-bad-soft")}
          onClick={p.doDelete}
          disabled={!p.hasSel}
          title="Xóa chi tiết đang chọn (Delete)"
          data-testid="delete"
        >
          <Trash2 size={14} />
          Xóa
        </button>
      </Group>
      <Sep />
      <Group label="Chọn và bắt dính">
        <Toggle on={p.whole} title="Bấm một chi tiết thì chọn cả bộ" onClick={() => p.setWhole(!p.whole)}>
          Chọn cả bộ
        </Toggle>
        <Toggle
          on={p.snap}
          title="Khi kéo, chi tiết dính vào mép vải và mép chi tiết khác"
          onClick={() => p.setSnap(!p.snap)}
        >
          Bắt dính mép
        </Toggle>
      </Group>
      <Sep />
      <Group label="Hiển thị">
        <Seg
          size="sm"
          value={p.colorBy}
          options={[
            { v: "size", label: "Màu theo cỡ" },
            { v: "set", label: "Màu theo bộ" },
          ]}
          onChange={p.setColorBy}
        />
        <Toggle on={p.labels} title="Hiện nhãn trên chi tiết" onClick={() => p.setLabels(!p.labels)}>
          Nhãn
        </Toggle>
        <Icon title="Phím tắt (?)" onClick={p.openHelp}>
          <Keyboard size={15} />
        </Icon>
      </Group>
      <div className="ml-auto flex shrink-0 items-center gap-1.5 pl-2">
        <button
          type="button"
          className="btn btn-sm whitespace-nowrap"
          onClick={p.revert}
          data-testid="revert"
          title="Về kết quả của thuật toán"
        >
          Về bản thuật toán
        </button>
        <button
          type="button"
          className="btn btn-sm btn-primary whitespace-nowrap"
          onClick={p.doRenest}
          disabled={p.renestBusy || !!p.blockReason}
          title={p.blockReason ?? "Giữ các chi tiết đã khóa, để phần mềm giác lại phần còn lại"}
          data-testid="renest"
        >
          {p.renestBusy ? <Loader2 size={14} className="animate-spin" /> : <Sparkles size={14} />}Tự giác lại phần còn
          lại
        </button>
      </div>
    </div>
  );
}
