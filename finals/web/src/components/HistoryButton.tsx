import { lazy, Suspense, useState } from "react";
import { History } from "lucide-react";

const Drawer = lazy(() => import("./HistoryDrawer"));
const warm = () => {
  void import("./HistoryDrawer");
};

/** Header entry point; the drawer itself (and its data) loads only when opened. */
export function HistoryButton() {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button
        className="btn btn-sm hdr-lbl"
        title="Lịch sử đã lưu"
        aria-label="Lịch sử đã lưu"
        onClick={() => setOpen(true)}
        onPointerEnter={warm}
        onFocus={warm}
        data-testid="history"
      >
        <History size={18} />
        <span className="hidden whitespace-nowrap lg:inline">Lịch sử</span>
      </button>
      {open && (
        <Suspense fallback={null}>
          <Drawer onClose={() => setOpen(false)} />
        </Suspense>
      )}
    </>
  );
}
export default HistoryButton;
