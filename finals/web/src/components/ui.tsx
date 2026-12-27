import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useId,
  useLayoutEffect,
  useRef,
  useState,
  type ButtonHTMLAttributes,
  type InputHTMLAttributes,
  type ReactNode,
} from "react";
import { AlertTriangle, Check, ChevronRight, Loader2, X } from "lucide-react";
import clsx from "clsx";
import { createPortal } from "react-dom";
import { sizeInk, wash } from "../colors";

const reduced = () => typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

/* ---------- Button, IconButton ---------- */
type BtnProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "ghost" | "danger";
  size?: "sm" | "md" | "lg";
  loading?: boolean;
  icon?: ReactNode;
};
export function Button({
  variant = "secondary",
  size = "md",
  loading,
  icon,
  className,
  children,
  disabled,
  ...r
}: BtnProps) {
  return (
    <button
      type="button"
      {...r}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      className={clsx(
        "btn",
        variant === "primary" && "btn-primary",
        variant === "ghost" && "btn-ghost",
        variant === "danger" && "btn-danger",
        size === "sm" && "btn-sm",
        size === "lg" && "btn-lg",
        className,
      )}
    >
      {loading ? <Loader2 size={size === "sm" ? 13 : 15} className="nep-spin" aria-hidden /> : icon}
      {children}
    </button>
  );
}
export function IconButton({
  label,
  tip,
  pos,
  pressed,
  className,
  children,
  ...r
}: Omit<ButtonHTMLAttributes<HTMLButtonElement>, "children"> & {
  label: string;
  tip?: string;
  pos?: "top" | "bottom";
  pressed?: boolean;
  children: ReactNode;
}) {
  return (
    <button
      type="button"
      {...r}
      aria-label={label}
      aria-pressed={pressed}
      data-tip={tip ?? label}
      data-tip-pos={pos}
      className={clsx("iconbtn tip", className)}
    >
      {children}
    </button>
  );
}

/* ---------- Segmented (sliding indicator) and Tabs ---------- */
function useIndicator(active: string, deps: unknown[]) {
  const box = useRef<HTMLDivElement>(null);
  const [st, setSt] = useState<{ x: number; w: number; ready: boolean }>({ x: 0, w: 0, ready: false });
  const measure = useCallback(() => {
    const el = box.current?.querySelector<HTMLElement>('[data-active="true"]');
    if (!el) return;
    setSt((p) =>
      p.x === el.offsetLeft && p.w === el.offsetWidth
        ? p
        : { x: el.offsetLeft, w: el.offsetWidth, ready: p.w > 0 || p.ready },
    );
  }, []);
  useLayoutEffect(() => {
    measure();
    const t = requestAnimationFrame(() => setSt((p) => ({ ...p, ready: true })));
    return () => cancelAnimationFrame(t); /* eslint-disable-next-line react-hooks/exhaustive-deps */
  }, [active, ...deps]);
  useEffect(() => {
    const el = box.current;
    if (!el || typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    return () => ro.disconnect();
  }, [measure]);
  return { box, st };
}
export function Segmented<T extends string | number>({
  value,
  options,
  onChange,
  size = "md",
  label,
  className,
}: {
  className?: string;
  value: T;
  options: { v: T; label: ReactNode; title?: string; disabled?: boolean }[];
  onChange: (v: T) => void;
  size?: "sm" | "md";
  label?: string;
}) {
  const { box, st } = useIndicator(String(value), [options.length]);
  const onKey = (e: React.KeyboardEvent) => {
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    e.preventDefault();
    const en = options.filter((o) => !o.disabled);
    const i = en.findIndex((o) => o.v === value);
    const n = en[(i + (e.key === "ArrowRight" ? 1 : -1) + en.length) % en.length];
    onChange(n.v);
    requestAnimationFrame(() => box.current?.querySelector<HTMLElement>('[data-active="true"]')?.focus());
  };
  return (
    <div
      ref={box}
      className={clsx("seg", size === "sm" && "seg-sm", className)}
      role="group"
      aria-label={label}
      onKeyDown={onKey}
    >
      <span
        aria-hidden
        className="seg-ind"
        data-ready={st.ready}
        style={{ transform: `translateX(${st.x}px) scaleX(${st.w / 100})`, opacity: st.w ? 1 : 0 }}
      />
      {options.map((o) => (
        <button
          key={String(o.v)}
          type="button"
          title={o.title}
          disabled={o.disabled}
          onClick={() => onChange(o.v)}
          aria-pressed={o.v === value}
          data-active={o.v === value}
          tabIndex={o.v === value ? 0 : -1}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}
/** Same API as before; now with the sliding indicator. */
export const Seg = Segmented;

export function Tabs<T extends string>({
  value,
  tabs,
  onChange,
  label,
  className,
  onHover,
}: {
  value: T;
  tabs: { id: T; label: ReactNode; testid?: string }[];
  onChange: (v: T) => void;
  label?: string;
  className?: string;
  onHover?: (v: T) => void;
}) {
  const { box, st } = useIndicator(value, [tabs.length]);
  const onKey = (e: React.KeyboardEvent) => {
    const i = tabs.findIndex((t) => t.id === value);
    let n = -1;
    if (e.key === "ArrowRight") n = (i + 1) % tabs.length;
    else if (e.key === "ArrowLeft") n = (i - 1 + tabs.length) % tabs.length;
    else if (e.key === "Home") n = 0;
    else if (e.key === "End") n = tabs.length - 1;
    if (n < 0) return;
    e.preventDefault();
    onChange(tabs[n].id);
    requestAnimationFrame(() => box.current?.querySelector<HTMLElement>('[aria-selected="true"]')?.focus());
  };
  return (
    <div ref={box} role="tablist" aria-label={label} className={clsx("relative flex", className)} onKeyDown={onKey}>
      {tabs.map((t) => (
        <button
          key={t.id}
          role="tab"
          type="button"
          aria-selected={t.id === value}
          data-active={t.id === value}
          tabIndex={t.id === value ? 0 : -1}
          data-testid={t.testid}
          onClick={() => onChange(t.id)}
          onPointerEnter={() => onHover?.(t.id)}
          onFocus={() => onHover?.(t.id)}
        >
          {t.label}
        </button>
      ))}
      <span
        aria-hidden
        className="tabs-ind"
        data-ready={st.ready}
        style={{
          transform: `translateX(${st.x}px) scaleX(${st.w / 100})`,
          opacity: st.w ? 1 : 0,
          transition: st.ready ? undefined : "none",
        }}
      />
    </div>
  );
}

/* ---------- Radio card ---------- */
export function RadioCard({
  checked,
  onChange,
  title,
  desc,
  name,
  disabled,
  testid,
}: {
  checked: boolean;
  onChange: () => void;
  title: ReactNode;
  desc?: ReactNode;
  name: string;
  disabled?: boolean;
  testid?: string;
}) {
  return (
    <label className="rcard">
      <input
        type="radio"
        name={name}
        checked={checked}
        disabled={disabled}
        onChange={onChange}
        className="sr-only"
        data-testid={testid}
      />
      <span className="rcard-dot" aria-hidden />
      <span className="min-w-0">
        <span className="block text-[13.5px] font-semibold">{title}</span>
        {desc && <span className="block text-[12.5px] text-muted">{desc}</span>}
      </span>
    </label>
  );
}
/* ---------- Switch ---------- */
export function Switch({
  checked,
  onChange,
  label,
  disabled,
}: {
  checked: boolean;
  onChange: (v: boolean) => void;
  label: ReactNode;
  disabled?: boolean;
}) {
  return (
    <label className="switch">
      <input
        type="checkbox"
        role="switch"
        className="sr-only"
        checked={checked}
        disabled={disabled}
        onChange={(e) => onChange(e.target.checked)}
      />
      <span className="switch-track" aria-hidden />
      <span>{label}</span>
    </label>
  );
}

/* ---------- Disclosure (height animates through grid rows) ---------- */
export function Disclosure({
  title,
  summary,
  open,
  defaultOpen = false,
  onToggle,
  children,
  className,
  testid,
}: {
  title: ReactNode;
  summary?: ReactNode;
  open?: boolean;
  defaultOpen?: boolean;
  onToggle?: (o: boolean) => void;
  children: ReactNode;
  className?: string;
  testid?: string;
}) {
  const [inner, setInner] = useState(defaultOpen);
  const isOpen = open ?? inner;
  const id = useId();
  const toggle = () => {
    const n = !isOpen;
    if (open === undefined) setInner(n);
    onToggle?.(n);
  };
  return (
    <div className={clsx("disc", className)} data-open={isOpen} data-testid={testid}>
      <button
        type="button"
        className="flex w-full items-center gap-2 py-1 text-left"
        aria-expanded={isOpen}
        aria-controls={id}
        onClick={toggle}
      >
        <span className="min-w-0 flex-1 truncate text-[14px] font-semibold">{title}</span>
        {summary != null && (
          <span
            className={clsx(
              "min-w-0 shrink truncate text-[12.5px] text-muted transition-opacity",
              isOpen && "opacity-0",
            )}
            aria-hidden={isOpen}
          >
            {summary}
          </span>
        )}
        <ChevronRight size={15} className="disc-chev shrink-0 text-muted" aria-hidden />
      </button>
      <div
        className="disc-body"
        id={id}
        role="region"
        aria-hidden={!isOpen}
        {...(!isOpen ? { inert: "" as unknown as boolean } : {})}
      >
        <div className="disc-inner">{children}</div>
      </div>
    </div>
  );
}

/* ---------- Field ---------- */
export function Field({
  label,
  unit,
  error,
  hint,
  id,
  className,
  reserve,
  ...r
}: InputHTMLAttributes<HTMLInputElement> & {
  label?: ReactNode;
  unit?: string;
  error?: string | null;
  hint?: ReactNode;
  reserve?: boolean;
}) {
  const auto = useId();
  const fid = id ?? auto;
  return (
    <div className={clsx("field-wrap", className)}>
      {label && (
        <label htmlFor={fid} className="text-[12.5px] font-medium text-muted">
          {label}
        </label>
      )}
      <div className="field-box" data-invalid={!!error}>
        <input id={fid} aria-invalid={!!error} aria-describedby={fid + "-m"} {...r} />
        {unit && <span className="field-unit">{unit}</span>}
      </div>
      {/* with `reserve` one line is always there: an error or a hint shows in it without moving the column */}
      {reserve ? (
        <div
          className={clsx("min-h-[18px] text-[12.5px]", error ? "text-bad" : "text-muted")}
          id={fid + "-m"}
          role={error ? "alert" : undefined}
        >
          {error || hint}
        </div>
      ) : (
        <>
          <div className="field-err" data-show={!!error} id={fid + "-m"} role={error ? "alert" : undefined}>
            <span>{error}</span>
          </div>
          {hint && !error && <div className="text-[12px] text-muted">{hint}</div>}
        </>
      )}
    </div>
  );
}
export function Badge({ kind, children }: { kind: "good" | "bad" | "warn" | "info" | "neutral"; children: ReactNode }) {
  const c = {
    good: "bg-good-soft text-good",
    bad: "bg-bad-soft text-bad",
    warn: "bg-warn-soft text-warn",
    info: "bg-accent-soft text-accent",
    neutral: "bg-surface2 text-muted border border-line",
  }[kind];
  return <span className={clsx("badge", c)}>{children}</span>;
}

/* ---------- Progress, AnimatedNumber, Skeleton, EmptyState ---------- */
export function Progress({ value, label, indeterminate }: { value?: number; label?: string; indeterminate?: boolean }) {
  const v = Math.max(0, Math.min(1, value ?? 0));
  return (
    <div
      className="prog"
      role="progressbar"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={indeterminate ? undefined : Math.round(v * 100)}
      data-indet={!!indeterminate}
    >
      <i style={indeterminate ? undefined : { transform: `scaleX(${v})` }} />
    </div>
  );
}
export const fmtN = (n: number, d: number) =>
  isFinite(n) ? n.toLocaleString("vi-VN", { minimumFractionDigits: d, maximumFractionDigits: d }) : "–";
/** Counts from the previous value to the new one (Vietnamese format, tabular digits). The final string reserves the width, so nothing shifts. */
export function AnimatedNumber({
  value,
  decimals = 0,
  duration = 700,
  className,
  prefix = "",
  suffix = "",
}: {
  value: number | null | undefined;
  decimals?: number;
  duration?: number;
  className?: string;
  prefix?: string;
  suffix?: string;
}) {
  const target = value ?? null;
  const [shown, setShown] = useState<number | null>(target);
  const from = useRef<number | null>(target);
  const raf = useRef(0);
  useEffect(() => {
    if (target == null || from.current == null || reduced() || from.current === target) {
      from.current = target;
      setShown(target);
      return;
    }
    const a = from.current,
      t0 = performance.now();
    cancelAnimationFrame(raf.current);
    const step = () => {
      const k = Math.max(0, Math.min(1, (performance.now() - t0) / duration)),
        e = 1 - Math.pow(1 - k, 3);
      const v = a + (target - a) * e;
      from.current = v;
      setShown(v);
      if (k < 1) raf.current = requestAnimationFrame(step);
      else from.current = target;
    };
    raf.current = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf.current);
  }, [target, duration]);
  const fin = target == null ? "–" : prefix + fmtN(target, decimals) + suffix;
  return (
    <span className={clsx("anim-num", className)}>
      <span className="sr-only">{fin}</span>
      <span className="ghost" aria-hidden>
        {fin}
      </span>
      <span aria-hidden>{shown == null ? "–" : prefix + fmtN(shown, decimals) + suffix}</span>
    </span>
  );
}
export function Skeleton({ className, style }: { className?: string; style?: React.CSSProperties }) {
  return <div className={clsx("skel", className)} style={style} aria-hidden />;
}
export function EmptyState({
  icon,
  title,
  children,
  action,
  className,
}: {
  icon?: ReactNode;
  title: ReactNode;
  children?: ReactNode;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <div className={clsx("empty", className)}>
      {icon && <div className="empty-ic">{icon}</div>}
      <div className="text-[15px] font-semibold text-fg">{title}</div>
      {children && <div className="max-w-md text-[13.5px]">{children}</div>}
      {action && <div className="mt-2">{action}</div>}
    </div>
  );
}

/* ---------- Dialog / Drawer (focus trap, Esc, scroll lock, focus returns) ---------- */
const FOCUSABLE =
  'a[href],button:not(:disabled),input:not(:disabled),select:not(:disabled),textarea:not(:disabled),[tabindex]:not([tabindex="-1"])';
export function Dialog({
  title,
  onClose,
  children,
  wide,
  footer,
  drawer,
}: {
  title: string;
  onClose: () => void;
  children: ReactNode;
  wide?: boolean;
  footer?: ReactNode;
  drawer?: boolean;
}) {
  const box = useRef<HTMLDivElement>(null);
  const [opener] = useState(() => document.activeElement); // read while rendering: an autoFocus field inside the dialog takes focus before any effect runs
  const prev = useRef<Element | null>(opener);
  const close = useRef(onClose);
  close.current = onClose;
  const tid = useId();
  useEffect(() => {
    const el = box.current!;
    if (!el.contains(document.activeElement)) {
      const first = el.querySelector<HTMLElement>("[data-autofocus]") ?? el.querySelector<HTMLElement>(FOCUSABLE);
      (first ?? el).focus();
    }
    const old = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const key = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.stopPropagation();
        close.current();
        return;
      }
      if (e.key !== "Tab") return;
      const f = [...el.querySelectorAll<HTMLElement>(FOCUSABLE)].filter((x) => x.offsetParent !== null);
      if (!f.length) {
        e.preventDefault();
        return;
      }
      const a = f[0],
        z = f[f.length - 1];
      if (e.shiftKey && (document.activeElement === a || document.activeElement === el)) {
        e.preventDefault();
        z.focus();
      } else if (!e.shiftKey && document.activeElement === z) {
        e.preventDefault();
        a.focus();
      }
    };
    window.addEventListener("keydown", key, true);
    return () => {
      window.removeEventListener("keydown", key, true);
      document.body.style.overflow = old;
      const o = prev.current as HTMLElement | null;
      if (o && o.isConnected) o.focus?.();
      else (document.querySelector("[data-testid=history-btn],header button") as HTMLElement | null)?.focus?.();
    };
  }, []);
  return createPortal(
    <div
      className={clsx("no-print dlg-back", drawer && "dlg-drawer-wrap")}
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        ref={box}
        role="dialog"
        aria-modal="true"
        aria-labelledby={tid}
        tabIndex={-1}
        className={clsx("dlg", drawer ? "dlg-drawer" : wide ? "max-w-[900px]" : "max-w-[560px]")}
      >
        <div className="flex items-center justify-between border-b border-line px-4 py-2.5">
          <h2 id={tid} className="text-[15px] font-semibold">
            {title}
          </h2>
          <IconButton label="Đóng" onClick={onClose}>
            <X size={16} />
          </IconButton>
        </div>
        <div className="scroll-thin min-h-0 flex-1 overflow-auto p-4">{children}</div>
        {footer && <div className="flex justify-end gap-2 border-t border-line px-4 py-2.5">{footer}</div>}
      </div>
    </div>,
    document.body,
  );
}
export const Drawer = (p: Omit<Parameters<typeof Dialog>[0], "drawer">) => <Dialog {...p} drawer />;
/** Same API as before. */
export const Modal = Dialog;

/* ---------- Toast ---------- */
interface ToastItem {
  id: number;
  msg: ReactNode;
  kind: "info" | "good" | "bad";
  leaving?: boolean;
}
const ToastCtx = createContext<(msg: ReactNode, kind?: ToastItem["kind"]) => void>(() => {});
export const useToast = () => useContext(ToastCtx);
export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);
  const seq = useRef(0);
  const dismiss = useCallback((id: number) => {
    setItems((a) => a.map((t) => (t.id === id ? { ...t, leaving: true } : t)));
    setTimeout(() => setItems((a) => a.filter((t) => t.id !== id)), 220);
  }, []);
  const push = useCallback(
    (msg: ReactNode, kind: ToastItem["kind"] = "info") => {
      const id = ++seq.current;
      setItems((a) => [...a.slice(-3), { id, msg, kind }]);
      setTimeout(() => dismiss(id), kind === "bad" ? 7000 : 3200);
    },
    [dismiss],
  );
  return (
    <ToastCtx.Provider value={push}>
      {children}
      {createPortal(
        <div className="toasts no-print" role="status" aria-live="polite">
          {items.map((t) => (
            <div key={t.id} className="toast" data-kind={t.kind} data-leaving={!!t.leaving}>
              {t.kind === "bad" ? (
                <AlertTriangle size={16} className="mt-0.5 shrink-0" />
              ) : t.kind === "good" ? (
                <Check size={16} className="mt-0.5 shrink-0" />
              ) : null}
              <div className="flex-1">{t.msg}</div>
              <button
                type="button"
                aria-label="Đóng thông báo"
                className="opacity-80 hover:opacity-100"
                onClick={() => dismiss(t.id)}
              >
                <X size={14} />
              </button>
            </div>
          ))}
        </div>,
        document.body,
      )}
    </ToastCtx.Provider>
  );
}

export function Section({
  title,
  children,
  aside,
  id,
  attrs,
}: {
  title: string;
  children: ReactNode;
  aside?: ReactNode;
  id?: string;
  attrs?: Record<string, string>;
}) {
  return (
    <section id={id} {...attrs}>
      <div className="mb-1.5 flex min-h-[20px] items-center justify-between">
        <h3 className="h-sec side-h">{title}</h3>
        {aside}
      </div>
      {children}
    </section>
  );
}

export const fmt = (n: number, d = 2) =>
  isFinite(n) ? n.toLocaleString("vi-VN", { minimumFractionDigits: d, maximumFractionDigits: d }) : "–";
export const fmtInt = (n: number) => n.toLocaleString("vi-VN");

/** Size swatch: the wash and the outline that pieces of this size have in the marker. */
export function SizeSwatch({ size, className }: { size: string; className?: string }) {
  return (
    <span
      aria-hidden
      className={clsx("mr-1 inline-block h-3 w-3 rounded-[3px] align-[-1px]", className)}
      style={{ background: wash(sizeInk(size)), boxShadow: `inset 0 0 0 1.5px ${sizeInk(size)}` }}
    />
  );
}

/** Plan names like "Bản chỉnh tay từ P1" read better as "Phương án 1". */
export const plainName = (n: string) => n.replace(/\bP(\d+)\b/g, "Phương án $1");

/** Desktop layout (the phone layout starts at 900 px): disclosures that hold the main inputs start open here. */
export const isWide = () => typeof matchMedia !== "undefined" && matchMedia("(min-width: 901px)").matches;
