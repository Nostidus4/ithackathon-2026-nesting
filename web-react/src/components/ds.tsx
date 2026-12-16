/* KAS-AI design system: cards, stat tiles, micro-visuals, page header, expander. Numbers always arrive as props (from data files). */
import { useEffect, useRef, type ReactNode } from "react";
import { animate, motion } from "framer-motion";
import { ChevronRight, Info } from "lucide-react";
import { useApp } from "../lib/app";
import { cn } from "../lib/utils";
import { Tip } from "./ui/tooltip";
import { Skeleton, onArrowNav } from "./ui/misc";
export { onArrowNav };

export type Tone = "kas" | "rival" | "good" | "bad" | "muted";
export const toneVar = (t: Tone) => ({ kas: "var(--kas)", rival: "var(--rival-fill)", good: "var(--good)", bad: "var(--bad)", muted: "var(--base-fill)" })[t];
export const toneText = (t: Tone) => ({ kas: "var(--kas)", rival: "var(--rival)", good: "var(--good)", bad: "var(--bad)", muted: "var(--muted)" })[t];

/* ---------------------------------------------------------------- layout */
export function Page({ children, className, wide }: { children: ReactNode; className?: string; wide?: boolean }) {
  const { reduceMotion } = useApp();
  return (
    <motion.div initial={reduceMotion ? false : { opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.28, ease: [0.16, 1, 0.3, 1] }}
      className={cn("mx-auto w-full px-4 pb-24 pt-6 md:px-8 md:pb-12 md:pt-8", wide ? "max-w-[1440px]" : "max-w-[1280px]", className)}>
      {children}
    </motion.div>
  );
}

export function PageHeader({ title, sub, actions, icon: Icon }: { title: ReactNode; sub?: ReactNode; actions?: ReactNode; icon?: React.ComponentType<{ className?: string }> }) {
  return (
    <header className="mb-6 flex flex-wrap items-end justify-between gap-x-6 gap-y-3">
      <div className="min-w-0">
        <h1 className="flex items-center gap-2.5 text-[22px] font-semibold leading-tight tracking-[-0.02em] sm:text-[26px]">
          {Icon && <span className="grid h-8 w-8 place-items-center rounded-lg bg-kas-soft text-kas"><Icon className="h-[18px] w-[18px]" /></span>}{title}
        </h1>
        {sub && <p className="mt-1.5 max-w-2xl text-[13.5px] text-muted">{sub}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </header>
  );
}

export function Card({ children, className, as: As = "section", ...rest }: { children: ReactNode; className?: string; as?: "section" | "div" | "article" } & React.HTMLAttributes<HTMLElement>) {
  return <As className={cn("card min-w-0", className)} {...rest}>{children}</As>;
}

/** Card title row: small title, optional one-line hint (muted), source tip and right-side action. */
export function CardHead({ title, hint, source, action, className, icon: Icon }: { title: ReactNode; hint?: ReactNode; source?: string; action?: ReactNode; className?: string; icon?: React.ComponentType<{ className?: string }> }) {
  return (
    <div className={cn("flex flex-wrap items-start justify-between gap-x-4 gap-y-2 px-5 pt-4", className)}>
      <div className="min-w-0">
        <h2 className="flex items-center gap-1.5 text-[13.5px] font-semibold tracking-[-0.005em]">
          {Icon && <Icon className="h-4 w-4 text-muted" />}{title}{source && <SourceTip source={source} />}
        </h2>
        {hint && <p className="mt-0.5 text-[12.5px] text-muted">{hint}</p>}
      </div>
      {action && <div className="flex items-center gap-2">{action}</div>}
    </div>
  );
}

export function SourceTip({ source, label = "Nguồn" }: { source: string; label?: string }) {
  return (
    <Tip content={<><span className="font-medium">{label}:</span> <span className="mono break-all text-[11px] text-muted">{source}</span></>}>
      <button type="button" className="-m-1 rounded p-1 text-subtle transition-colors hover:text-fg" aria-label={`${label}: ${source}`}><Info className="h-3.5 w-3.5" /></button>
    </Tip>
  );
}

/* ---------------------------------------------------------------- numbers */
/** Number that counts up once (final text is rendered immediately when motion is reduced). */
export function Count({ value, format, className, duration = 1.1 }: { value: number; format: (v: number) => string; className?: string; duration?: number }) {
  const { reduceMotion } = useApp();
  const ref = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    const el = ref.current; if (!el) return;
    if (reduceMotion || !Number.isFinite(value)) { el.textContent = format(value); return; }
    const from = value === 0 ? 0 : value * 0.6;
    const c = animate(from, value, { duration, ease: [0.16, 1, 0.3, 1], onUpdate: (v) => { el.textContent = format(v); } });
    return () => c.stop();
  }, [value, reduceMotion]); // eslint-disable-line react-hooks/exhaustive-deps
  return <span ref={ref} className={cn("num", className)}>{format(value)}</span>;
}

/** KPI tile: tiny label, big mono number, one short sub-line, visual slot at the bottom. */
export function Stat({ label, value, unit, sub, tone = "kas", source, visual, className, badge, big = false }: {
  label: ReactNode; value: ReactNode; unit?: ReactNode; sub?: ReactNode; tone?: Tone; source?: string; visual?: ReactNode; className?: string; badge?: ReactNode; big?: boolean;
}) {
  return (
    <Card as="div" className={cn("card-hover flex flex-col p-5", className)}>
      <div className="flex items-start justify-between gap-2">
        <p className="label-xs">{label}</p>
        <div className="flex items-center gap-1.5">{badge}{source && <SourceTip source={source} />}</div>
      </div>
      <p className={cn("mt-3 flex items-baseline gap-1.5 font-semibold leading-none", big ? "text-[40px]" : "text-[32px]")} style={{ color: toneText(tone) }}>
        <span className="num">{value}</span>{unit && <span className="text-[14px] font-medium text-muted">{unit}</span>}
      </p>
      {sub && <p className="mt-2 text-[12.5px] leading-snug text-muted">{sub}</p>}
      {visual && <div className="mt-auto pt-4">{visual}</div>}
    </Card>
  );
}

/** Compact inline metric (label over value) for dense rows inside cards. */
export function Metric({ label, value, tone, className }: { label: ReactNode; value: ReactNode; tone?: Tone; className?: string }) {
  return (
    <div className={cn("min-w-0", className)}>
      <p className="text-[11px] text-muted">{label}</p>
      <p className="num mt-0.5 text-[17px] font-semibold leading-tight" style={tone ? { color: toneText(tone) } : undefined}>{value}</p>
    </div>
  );
}

export function Delta({ v, suffix = "", good = "up", digits = 1, className }: { v: number; suffix?: string; good?: "up" | "down"; digits?: number; className?: string }) {
  const pos = v > 0, ok = good === "up" ? v >= 0 : v <= 0;
  return (
    <span className={cn("num inline-flex items-center rounded-md px-1.5 py-0.5 text-[11.5px] font-semibold", className)}
      style={{ color: ok ? "var(--good)" : "var(--bad)", background: ok ? "var(--good-soft)" : "var(--bad-soft)" }}>
      {pos ? "+" : v < 0 ? "−" : "±"}{Math.abs(v).toLocaleString("vi-VN", { minimumFractionDigits: digits, maximumFractionDigits: digits })}{suffix}
    </span>
  );
}

/* ---------------------------------------------------------------- micro visuals (pure SVG, no axes) */
export function Spark({ series, height = 40, domain, labels }: { series: { v: number[]; color: string; dashed?: boolean; area?: boolean }[]; height?: number; domain?: [number, number]; labels?: string[] }) {
  const W = 200, H = height, p = 3;
  const all = series.flatMap((s) => s.v);
  const lo = domain?.[0] ?? Math.min(...all), hi = domain?.[1] ?? Math.max(...all);
  const n = Math.max(...series.map((s) => s.v.length));
  const X = (i: number) => p + (i / Math.max(1, n - 1)) * (W - 2 * p), Y = (v: number) => H - p - ((v - lo) / (hi - lo || 1)) * (H - 2 * p - (labels ? 10 : 0));
  return (
    <svg viewBox={`0 0 ${W} ${H}`} width="100%" height={H} preserveAspectRatio="none" aria-hidden className="overflow-visible">
      {series.map((s, k) => {
        const d = s.v.map((v, i) => `${i ? "L" : "M"}${X(i)},${Y(v)}`).join("");
        return (
          <g key={k}>
            {s.area && <path d={`${d}L${X(s.v.length - 1)},${H}L${X(0)},${H}Z`} fill={s.color} opacity={0.1} />}
            <path d={d} fill="none" stroke={s.color} strokeWidth={2} strokeDasharray={s.dashed ? "4 3" : undefined} vectorEffect="non-scaling-stroke" strokeLinecap="round" strokeLinejoin="round" />
            <circle cx={X(s.v.length - 1)} cy={Y(s.v[s.v.length - 1])} r={2.6} fill={s.color} />
          </g>
        );
      })}
    </svg>
  );
}

/** Tiny histogram of a numeric sample (bins over [lo, hi]); the bar containing `mark` uses the accent colour. */
export function MiniHist({ values, lo, hi, bins = 20, color = "var(--kas)", height = 40, mark }: { values: number[]; lo: number; hi: number; bins?: number; color?: string; height?: number; mark?: number }) {
  const c = new Array(bins).fill(0);
  for (const v of values) c[Math.min(bins - 1, Math.max(0, Math.floor(((v - lo) / (hi - lo)) * bins)))]++;
  const mx = Math.max(...c), mb = mark != null ? Math.min(bins - 1, Math.floor(((mark - lo) / (hi - lo)) * bins)) : -1;
  return (
    <div className="flex items-end gap-[2px]" style={{ height }} aria-hidden>
      {c.map((x, i) => <span key={i} className="flex-1 rounded-[2px]" style={{ height: `${Math.max(4, (x / mx) * 100)}%`, background: color, opacity: i === mb ? 1 : x ? 0.35 : 0.12 }} />)}
    </div>
  );
}

/** Horizontal labelled mini bars (e.g. model comparison). */
export function MiniBars({ rows, max, format }: { rows: { label: string; v: number; color: string; strong?: boolean }[]; max?: number; format: (v: number) => string }) {
  const m = max ?? Math.max(...rows.map((r) => r.v));
  return (
    <ul className="space-y-1.5" aria-hidden>
      {rows.map((r) => (
        <li key={r.label} className="grid grid-cols-[64px_1fr_40px] items-center gap-2 text-[11px]">
          <span className={cn("truncate", r.strong ? "font-medium text-fg" : "text-muted")}>{r.label}</span>
          <span className="h-1.5 rounded-full bg-surface3"><span className="block h-full rounded-full" style={{ width: `${(r.v / m) * 100}%`, background: r.color }} /></span>
          <span className={cn("num text-right", r.strong ? "font-semibold text-fg" : "text-muted")}>{format(r.v)}</span>
        </li>))}
    </ul>
  );
}

/** One dot per run, coloured by validity. */
export function DotMatrix({ total, bad = 0, cols = 50, size = 5, gap = 2, color = "var(--good)" }: { total: number; bad?: number; cols?: number; size?: number; gap?: number; color?: string }) {
  const rows = Math.ceil(total / cols);
  return (
    <svg viewBox={`0 0 ${cols * (size + gap)} ${rows * (size + gap)}`} width="100%" aria-hidden>
      {Array.from({ length: total }, (_, i) => <rect key={i} x={(i % cols) * (size + gap)} y={Math.floor(i / cols) * (size + gap)} width={size} height={size} rx={1.2} fill={i < bad ? "var(--bad)" : color} opacity={i < bad ? 1 : 0.85} />)}
    </svg>
  );
}

export function Legend({ items, className }: { items: { color: string; label: ReactNode; dashed?: boolean; square?: boolean }[]; className?: string }) {
  return (
    <div className={cn("flex flex-wrap items-center gap-x-4 gap-y-1 text-[12px] text-muted", className)}>
      {items.map((i, k) => (
        <span key={k} className="inline-flex items-center gap-1.5">
          {i.dashed ? <i className="inline-block w-4 border-t-2 border-dashed" style={{ borderColor: i.color }} /> : <i className={cn("inline-block h-2.5 w-2.5", i.square ? "rounded-[3px]" : "rounded-full")} style={{ background: i.color }} />}
          {i.label}
        </span>))}
    </div>
  );
}

/* ---------------------------------------------------------------- disclosure */
export function Expander({ title, children, className, count, id }: { title: ReactNode; children: ReactNode; className?: string; count?: number; id?: string }) {
  return (
    <details id={id} className={cn("xp group scroll-mt-20 rounded-xl border border-line bg-surface", className)}>
      <summary className="flex cursor-pointer select-none items-center gap-2 rounded-xl px-4 py-3 text-[13px] font-medium text-muted transition-colors hover:text-fg">
        <ChevronRight className="xp-chev h-4 w-4 transition-transform" aria-hidden />{title}
        {count != null && <span className="num ml-1 rounded bg-surface2 px-1.5 text-[11px] text-muted">{count}</span>}
      </summary>
      <div className="border-t border-line px-4 py-4 text-[13px]">{children}</div>
    </details>
  );
}

export function AssumptionChip({ children = "giả định" }: { children?: ReactNode }) {
  return <span className="chip-muted" title="Giả định minh hoạ, không phải số đo">{children}</span>;
}
export function MeasuredChip({ children = "đo" }: { children?: ReactNode }) {
  return <span className="inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-[10.5px] font-semibold uppercase tracking-wide" style={{ color: "var(--good)", background: "var(--good-soft)" }}>{children}</span>;
}

/** Status pill with dot. */
export function Pill({ tone = "good", children }: { tone?: Tone; children: ReactNode }) {
  const bg = { kas: "var(--kas-soft)", rival: "var(--rival-soft)", good: "var(--good-soft)", bad: "var(--bad-soft)", muted: "var(--surface-2)" }[tone];
  return <span className="inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-[11.5px] font-medium" style={{ background: bg, color: toneText(tone) }}><i className="h-1.5 w-1.5 rounded-full" style={{ background: toneVar(tone) }} />{children}</span>;
}

/* ---------------------------------------------------------------- loading / error */
export function PageLoading() {
  return (
    <div className="mx-auto max-w-[1280px] space-y-5 px-4 py-8 md:px-8" aria-busy="true" aria-label="Đang tải">
      <Skeleton className="h-8 w-1/3" /><Skeleton className="h-4 w-1/2" />
      <Skeleton className="h-[340px] w-full" />
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-36" />)}</div>
    </div>
  );
}
export function PageError({ msg }: { msg: string }) {
  return <div className="mx-auto max-w-xl px-6 py-24"><div role="alert" className="card p-5 text-[13px]"><p className="font-semibold text-bad">Không tải được dữ liệu</p><p className="mt-1 text-muted">{msg}. Chạy experiments/dashboard/build_data_v3.py rồi mở trang qua HTTP.</p></div></div>;
}
