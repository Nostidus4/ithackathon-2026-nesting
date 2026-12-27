import { Maximize, Maximize2, Minimize, Minus, Plus } from "lucide-react";
import { fmtM } from "./draw";

export const TOOLBAR_HEIGHT = 42;

/** the bottom bar: marker size text plus zoom / fit / fullscreen buttons (or the caller's side tools) */
export function ViewerBar(p: {
  sideTools?: React.ReactNode;
  live?: boolean;
  length: number;
  W: number;
  compact?: boolean;
  presentation?: boolean;
  full: boolean;
  onZoomIn: () => void;
  onZoomOut: () => void;
  onFit: () => void;
  onFull: () => void;
}) {
  return (
    <div
      className={p.sideTools ? "drawing-tools" : "canvas-tools absolute inset-x-0 bottom-0"}
      style={!p.sideTools ? { height: TOOLBAR_HEIGHT } : undefined}
    >
      {p.sideTools}
      {!p.sideTools && (
        <span className="truncate">
          {fmtM(p.length)} × {fmtM(p.W)} m
          {p.compact && !p.presentation && (
            <span className="ml-3 hidden text-[11.5px] sm:inline">Kéo để di chuyển, Ctrl + cuộn để phóng</span>
          )}
        </span>
      )}
      <button className="vbtn" title="Phóng to (+)" aria-label="Phóng to" onClick={p.onZoomIn}>
        <Plus size={15} />
      </button>
      <button className="vbtn" title="Thu nhỏ (-)" aria-label="Thu nhỏ" onClick={p.onZoomOut}>
        <Minus size={15} />
      </button>
      <button className="vbtn" title="Vừa khung (0, hoặc nhấp đúp vào hình)" aria-label="Vừa khung" onClick={p.onFit}>
        <Maximize2 size={14} />
      </button>
      <button
        className="vbtn"
        title={p.full ? "Thoát toàn màn hình (Esc)" : "Toàn màn hình (F)"}
        aria-label="Toàn màn hình"
        onClick={p.onFull}
      >
        {p.full ? <Minimize size={14} /> : <Maximize size={14} />}
      </button>
    </div>
  );
}
