import { ApiError } from "../errors";
import { useCallback, useEffect, useRef, useState } from "react";
import { ArrowLeft, Pencil, RotateCcw, AlertTriangle } from "lucide-react";
import { Button, Skeleton } from "./ui";
import { sortSizes } from "../sizes";
import { plainSize } from "../sizeLabel";

export const UNDO_MS = 6000;

/** Message for a delete that failed. "Already gone" (deleted in another tab, or by "Xóa dữ liệu của tôi") is not an error worth a status line. */
export const delMsg = (e: unknown) =>
  e instanceof ApiError && e.status === 404
    ? "Mục này đã được xóa từ trước (có thể từ một tab khác)."
    : (e as Error).message;

/** Soft delete: the row is replaced by an undo line for a few seconds, then the real DELETE is sent (also when the drawer closes). */
export function useUndoDelete(commit: (key: string) => Promise<void>, after: () => void) {
  const [pending, setPending] = useState<Record<string, { label: string; t: number }>>({});
  const timers = useRef<Record<string, number>>({});
  const commitRef = useRef(commit);
  commitRef.current = commit;
  const afterRef = useRef(after);
  afterRef.current = after;
  const run = useCallback(async (key: string) => {
    delete timers.current[key];
    try {
      await commitRef.current(key);
    } finally {
      setPending((p) => {
        const n = { ...p };
        delete n[key];
        return n;
      });
      afterRef.current();
    }
  }, []);
  const schedule = (key: string, label: string) => {
    setPending((p) => ({ ...p, [key]: { label, t: Date.now() } }));
    timers.current[key] = window.setTimeout(() => void run(key), UNDO_MS);
  };
  const undo = (key: string) => {
    window.clearTimeout(timers.current[key]);
    delete timers.current[key];
    setPending((p) => {
      const n = { ...p };
      delete n[key];
      return n;
    });
  };
  useEffect(
    () => () => {
      for (const k of Object.keys(timers.current)) {
        window.clearTimeout(timers.current[k]);
        void commitRef.current(k);
      }
    },
    [],
  );
  return { pending, schedule, undo };
}
export function UndoRow({ label, onUndo }: { label: string; onUndo: () => void }) {
  return (
    <li
      className="relative overflow-hidden rounded border border-line bg-surface2 px-3 py-2 text-[13px]"
      role="status"
      data-testid="undo-row"
    >
      <div className="flex items-center gap-2">
        <span className="min-w-0 flex-1 truncate">Đã xóa «{label}».</span>
        <Button size="sm" onClick={onUndo} icon={<RotateCcw size={13} />} data-testid="undo">
          Hoàn tác
        </Button>
      </div>
      <i className="undo-bar" aria-hidden style={{ animationDuration: UNDO_MS + "ms" }} />
    </li>
  );
}
export function Rename({
  value,
  onSave,
  label,
}: {
  value: string;
  onSave: (v: string) => Promise<void> | void;
  label: string;
}) {
  const [on, setOn] = useState(false);
  const [v, setV] = useState(value);
  const [busy, setBusy] = useState(false);
  useEffect(() => setV(value), [value]);
  const done = async () => {
    const t = v.trim();
    if (!t || t === value) {
      setOn(false);
      setV(value);
      return;
    }
    setBusy(true);
    try {
      await onSave(t);
    } finally {
      setBusy(false);
      setOn(false);
    }
  };
  if (!on)
    return (
      <span className="inline-flex min-w-0 items-center gap-1">
        <span className="truncate font-semibold">{value}</span>
        <button
          className="shrink-0 rounded p-1 text-muted hover:text-accent focus-visible:outline focus-visible:outline-2"
          aria-label={"Đổi tên " + label}
          title="Đổi tên"
          onClick={() => setOn(true)}
        >
          <Pencil size={13} />
        </button>
      </span>
    );
  return (
    <input
      autoFocus
      className="field !py-0.5"
      value={v}
      disabled={busy}
      maxLength={80}
      aria-label={"Tên mới của " + label}
      onChange={(e) => setV(e.target.value)}
      onBlur={() => void done()}
      onKeyDown={(e) => {
        if (e.key === "Enter") void done();
        if (e.key === "Escape") {
          e.stopPropagation();
          setOn(false);
          setV(value);
        }
      }}
    />
  );
}
export const sizesText = (o: Record<string, number>) =>
  sortSizes(Object.keys(o))
    .filter((s) => o[s])
    .map((s) => `${s}${plainSize(s) ? " " : ": "}${o[s]}`)
    .join(" · ") || "–";
export function Loading() {
  return (
    <div className="space-y-2" aria-busy="true" aria-label="Đang tải">
      {[0, 1, 2].map((i) => (
        <Skeleton key={i} style={{ height: 64 }} />
      ))}
    </div>
  );
}
export function Failed({ msg, retry }: { msg: string; retry: () => void }) {
  return (
    <div className="rounded border border-bad/50 bg-bad-soft p-3 text-[13px] text-bad" role="alert">
      <div className="mb-2 flex items-center gap-1.5 font-semibold">
        <AlertTriangle size={14} />
        Không tải được
      </div>
      {msg}
      <div className="mt-2">
        <Button size="sm" onClick={retry}>
          Thử lại
        </Button>
      </div>
    </div>
  );
}

export const BackBtn = ({ back }: { back: () => void }) => (
  <Button size="sm" variant="ghost" icon={<ArrowLeft size={14} />} onClick={back} data-testid="history-back">
    Quay lại
  </Button>
);
