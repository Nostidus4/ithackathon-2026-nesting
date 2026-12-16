/* KAS-AI editorial design system ("paper & signal"): headline sentences, giant condensed numerals, ruled number rows,
   figures with direct labels. Numbers always arrive as props (from data files). */
import { useEffect, useRef, type ReactNode } from "react";
import { animate, motion } from "framer-motion";
import { ArrowUpRight, Info, Plus } from "lucide-react";
import { useApp } from "../lib/app";
import { cn } from "../lib/utils";
import { Tip } from "./ui/tooltip";
import { Skeleton, onArrowNav } from "./ui/misc";
export { onArrowNav };

export type Tone = "kas" | "rival" | "good" | "bad" | "muted";
export const toneVar = (t: Tone) => ({ kas: "var(--kas)", rival: "var(--rival-fill)", good: "var(--kas)", bad: "var(--bad)", muted: "var(--base-fill)" })[t];
export const toneText = (t: Tone) => ({ kas: "var(--kas-text)", rival: "var(--rival)", good: "var(--kas-text)", bad: "var(--bad)", muted: "var(--muted)" })[t];

/* ---------------------------------------------------------------- page scaffolding */
export type Topic = "opt" | "fc" | "biz" | "ver" | "kas";
export function Page({ children, className, wide, topic }: { children: ReactNode; className?: string; wide?: boolean; topic?: Topic }) {
  const { reduceMotion } = useApp();
  return (
    <motion.div initial={reduceMotion ? false : { opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.3 }}
      className={cn("mx-auto w-full px-4 pb-28 pt-8 sm:px-6 md:px-10 md:pb-20 md:pt-10", wide ? "max-w-[1440px]" : "max-w-[1240px]", topic && `topic-${topic}`, className)}>
      {children}
    </motion.div>
  );
}

/** Headline block: kicker, a sentence that carries the key number (wrap it in <em>), a standfirst, and an optional aside (big number). */
export function Lede({ kicker, title, dek, aside, actions }: { kicker: ReactNode; title: ReactNode; dek?: ReactNode; aside?: ReactNode; actions?: ReactNode }) {
  return (
    <header className={cn("grid items-end gap-x-14 gap-y-6", aside ? "lg:grid-cols-[minmax(0,1fr)_300px]" : "")}>
      <div className="min-w-0">
        <div className="mb-3 flex flex-wrap items-center gap-x-4 gap-y-2"><p className="kicker">{kicker}</p>{actions && <div className="ml-auto flex flex-wrap items-center gap-2">{actions}</div>}</div>
        <h1 className="serif max-w-[17em] text-[clamp(32px,4.4vw,56px)] font-medium leading-[1.05] tracking-[-0.022em] [&_em]:italic [&_em]:text-[var(--acc,var(--kas))]" style={{ fontVariationSettings: '"opsz" 72' }}>{title}</h1>
        {dek && <p className="serif mt-4 max-w-[38em] text-[clamp(17px,1.6vw,20px)] leading-[1.45] text-muted">{dek}</p>}
      </div>
      {aside && <aside className="border-l-[3px] border-[var(--ink)] pl-5 max-lg:border-l-0 max-lg:border-t-[3px] max-lg:pl-0 max-lg:pt-4">{aside}</aside>}
    </header>
  );
}

/** Big condensed numeral + small unit + caption. */
export function BigNum({ value, unit, children, tone, size = 96 }: { value: ReactNode; unit?: ReactNode; children?: ReactNode; tone?: "kas" | "ink" | "acc" | (string & {}); size?: number }) {
  return (
    <div>
      <p className="numeral" style={{ fontSize: `clamp(${Math.round(size * 0.62)}px, ${size / 14}vw, ${size}px)`, color: tone === "kas" ? "var(--kas)" : tone === "acc" ? "var(--acc, var(--kas))" : tone && tone !== "ink" ? tone : "var(--text)" }}>
        {value}{unit && <span className="ml-1 align-baseline font-medium text-muted" style={{ fontSize: "0.36em", letterSpacing: 0 }}>{unit}</span>}
      </p>
      {children && <p className="mt-3 text-[14px] leading-snug text-muted [&_b]:font-semibold [&_b]:text-fg">{children}</p>}
    </div>
  );
}

/** A narrative section: serif heading + lead, then content. */
export function Section({ title, lead, children, id, className, n, band }: { title: ReactNode; lead?: ReactNode; children: ReactNode; id?: string; className?: string; n?: string; band?: boolean }) {
  return (
    <section id={id} className={cn("scroll-mt-28", band ? "band relative left-1/2 mt-16 w-[100vw] max-w-[1440px] -translate-x-1/2 px-4 pb-14 pt-12 sm:px-6 md:mt-20 md:px-10" : "pt-16 md:pt-20", className)}>
      <div className={band ? "mx-auto max-w-[1160px]" : undefined}>
      <span aria-hidden className="mb-4 block h-[4px] w-12" style={{ background: "var(--acc, var(--ink))" }} />
      <h2 className="serif max-w-[22em] text-[clamp(26px,2.8vw,36px)] font-medium leading-[1.12] tracking-[-0.015em]">
        {n && <span className="num mr-3 align-middle text-[13px] font-medium tracking-normal" style={{ color: "var(--acc-text, var(--kas-text))" }}>{n}</span>}{title}</h2>
      {lead && <p className="serif mt-3 max-w-[40em] text-[18px] leading-[1.5] text-muted">{lead}</p>}
      <div className="mt-8">{children}</div>
      </div>
    </section>
  );
}

/** Figure: thin ink rule on top, a short title + italic annotation, the chart, then source. No box. */
export function Fig({ title, note, source, children, className, action, id }: { title?: ReactNode; note?: ReactNode; source?: string; children: ReactNode; className?: string; action?: ReactNode; id?: string }) {
  return (
    <figure id={id} className={cn("min-w-0 border-t border-[var(--ink)] pt-3", className)}>
      {(title || action) && (
        <div className="mb-3 flex flex-wrap items-baseline justify-between gap-x-4 gap-y-2">
          <div className="min-w-0">
            {title && <h3 className="text-[15px] font-bold leading-snug">{title}</h3>}
            {note && <p className="ann mt-0.5 text-[15.5px] leading-snug text-muted">{note}</p>}
          </div>
          {action && <div className="flex flex-wrap items-center gap-2">{action}</div>}
        </div>)}
      {children}
      {source && <figcaption className="mt-2 border-t border-line pt-2 text-[11.5px] leading-snug text-subtle">Nguồn: <span className="mono break-all">{source}</span></figcaption>}
    </figure>
  );
}

export interface NumItem { v: ReactNode; unit?: ReactNode; label: ReactNode; text?: ReactNode; sig?: boolean; acc?: boolean; c?: string; source?: string }
/** Ruled row of key numbers: thick rule, condensed numerals, bold label + plain explanation. */
export function NumRow({ items, className, size = 64 }: { items: NumItem[]; className?: string; size?: number }) {
  const cols = items.length;
  return (
    <div className={cn("grid grid-cols-2 border-b border-line border-t-[3px] border-t-[var(--ink)]", cols >= 5 ? "md:grid-cols-5" : cols === 3 ? "md:grid-cols-3" : "md:grid-cols-4", className)}>
      {items.map((x, i) => (
        <div key={i} className={cn("min-w-0 py-5 pr-5", i % 2 === 1 && "max-md:pl-4 max-md:border-l max-md:border-line", i > 0 && "md:border-l md:border-line md:pl-5", i >= 2 && "max-md:border-t max-md:border-line")}>
          <p className="numeral whitespace-nowrap" style={{ fontSize: `clamp(44px, ${size / 16}vw, ${size}px)`, color: x.c ?? (x.sig ? "var(--kas)" : x.acc ? "var(--acc, var(--kas))" : "var(--text)") }}>
            {x.v}{x.unit && <span className="ml-1 font-medium text-muted" style={{ fontSize: "0.4em", letterSpacing: 0 }}>{x.unit}</span>}</p>
          <p className="mt-3 text-[13.5px] leading-snug text-muted"><b className="font-semibold text-fg">{x.label}</b>{x.text && <> {x.text}</>}
            {x.source && <SourceTip source={x.source} />}</p>
        </div>))}
    </div>
  );
}

/** Ruled list of links to the next pages (no cards). */
export function ReadNext({ items }: { items: { href: string; t: string; d: string; c?: string }[] }) {
  return (
    <nav aria-label="Đọc tiếp" className="grid border-t-[3px] border-[var(--ink)] sm:grid-cols-2 lg:grid-cols-4" onKeyDown={onArrowNav}>
      {items.map((x, i) => (
        <a key={x.href} href={x.href} className={cn("group flex items-start gap-3 border-b border-line py-4 pr-4 transition-colors hover:bg-surface2 lg:border-b-0", i > 0 && "lg:border-l lg:pl-4", i % 2 === 1 && "sm:max-lg:border-l sm:max-lg:pl-4")}>
          <span className="num pt-1 text-[12px] font-semibold" style={{ color: x.c ?? "var(--kas-text)" }}>0{i + 1}</span>
          <span className="min-w-0 flex-1"><span className="serif block text-[20px] font-medium leading-tight" style={{ textDecoration: "underline", textDecorationColor: x.c ?? "var(--kas)", textDecorationThickness: 2, textUnderlineOffset: 5 }}>{x.t}</span><span className="mt-1 block text-[13px] text-muted">{x.d}</span></span>
          <ArrowUpRight className="mt-1 h-4 w-4 shrink-0 text-muted transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5 group-hover:text-kas" aria-hidden />
        </a>))}
    </nav>
  );
}

/* ---------------------------------------------------------------- legacy-compatible blocks (restyled) */
export function PageHeader({ title, sub, actions }: { title: ReactNode; sub?: ReactNode; actions?: ReactNode; icon?: unknown }) {
  return <div className="mb-6"><Lede kicker="KAS-AI" title={title} dek={sub} actions={actions} /></div>;
}

export function Card({ children, className, as: As = "section", ...rest }: { children: ReactNode; className?: string; as?: "section" | "div" | "article" } & React.HTMLAttributes<HTMLElement>) {
  return <As className={cn("card min-w-0", className)} {...rest}>{children}</As>;
}

export function CardHead({ title, hint, source, action, className }: { title: ReactNode; hint?: ReactNode; source?: string; action?: ReactNode; className?: string; icon?: unknown }) {
  return (
    <div className={cn("flex flex-wrap items-start justify-between gap-x-4 gap-y-2 pt-3", className)}>
      <div className="min-w-0">
        <h2 className="flex items-center gap-1.5 text-[15px] font-bold">{title}{source && <SourceTip source={source} />}</h2>
        {hint && <p className="ann mt-0.5 text-[15px] text-muted">{hint}</p>}
      </div>
      {action && <div className="flex items-center gap-2">{action}</div>}
    </div>
  );
}

export function SourceTip({ source, label = "Nguồn" }: { source: string; label?: string }) {
  return (
    <Tip content={<><span className="font-medium">{label}:</span> <span className="mono break-all text-[11px] text-muted">{source}</span></>}>
      <button type="button" className="-my-1 ml-1 inline-flex p-1 align-middle text-subtle transition-colors hover:text-fg" aria-label={`${label}: ${source}`}><Info className="h-3.5 w-3.5" /></button>
    </Tip>
  );
}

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
  return <span ref={ref} className={className}>{format(value)}</span>;
}

/** Number tile without a box: thick rule, label, condensed numeral. */
export function Stat({ label, value, unit, sub, tone = "kas", source, visual, className, badge }: {
  label: ReactNode; value: ReactNode; unit?: ReactNode; sub?: ReactNode; tone?: Tone; source?: string; visual?: ReactNode; className?: string; badge?: ReactNode; big?: boolean;
}) {
  return (
    <div className={cn("flex min-w-0 flex-col border-t-[3px] border-[var(--ink)] pt-3", className)}>
      <div className="flex items-start justify-between gap-2"><p className="text-[13px] font-semibold">{label}</p><div className="flex items-center gap-1.5">{badge}{source && <SourceTip source={source} />}</div></div>
      <p className="numeral mt-3 text-[56px]" style={{ color: tone === "kas" || tone === "good" ? "var(--kas)" : tone === "bad" ? "var(--bad)" : "var(--text)" }}>
        {value}{unit && <span className="ml-1 text-[15px] font-medium tracking-normal text-muted">{unit}</span>}</p>
      {sub && <p className="mt-2 text-[13px] leading-snug text-muted">{sub}</p>}
      {visual && <div className="mt-auto pt-4">{visual}</div>}
    </div>
  );
}

export function Metric({ label, value, tone, className }: { label: ReactNode; value: ReactNode; tone?: Tone; className?: string }) {
  return (
    <div className={cn("min-w-0", className)}>
      <p className="text-[12px] text-muted">{label}</p>
      <p className="num mt-0.5 text-[16px] font-semibold leading-tight" style={tone ? { color: toneText(tone) } : undefined}>{value}</p>
    </div>
  );
}

export function Delta({ v, suffix = "", good = "up", digits = 1, className }: { v: number; suffix?: string; good?: "up" | "down"; digits?: number; className?: string }) {
  const ok = good === "up" ? v > 0 : v < 0;
  return (
    <span className={cn("num inline-flex items-center px-1.5 py-0.5 text-[12px] font-semibold", className)}
      style={{ color: ok ? "var(--bg)" : "var(--text)", background: ok ? "var(--kas-text)" : "var(--surface-2)" }}>
      {v > 0 ? "+" : v < 0 ? "−" : "±"}{Math.abs(v).toLocaleString("vi-VN", { minimumFractionDigits: digits, maximumFractionDigits: digits })}{suffix}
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
            {s.area && <path d={`${d}L${X(s.v.length - 1)},${H}L${X(0)},${H}Z`} fill={s.color} opacity={0.12} />}
            <path d={d} fill="none" stroke={s.color} strokeWidth={2} strokeDasharray={s.dashed ? "4 3" : undefined} vectorEffect="non-scaling-stroke" />
            <circle cx={X(s.v.length - 1)} cy={Y(s.v[s.v.length - 1])} r={2.6} fill={s.color} />
          </g>
        );
      })}
    </svg>
  );
}

/** Tiny histogram of a numeric sample (bins over [lo, hi]); the bar containing `mark` uses the signal colour. */
export function MiniHist({ values, lo, hi, bins = 20, height = 40, mark }: { values: number[]; lo: number; hi: number; bins?: number; color?: string; height?: number; mark?: number }) {
  const c = new Array(bins).fill(0);
  for (const v of values) c[Math.min(bins - 1, Math.max(0, Math.floor(((v - lo) / (hi - lo)) * bins)))]++;
  const mx = Math.max(...c), mb = mark != null ? Math.min(bins - 1, Math.floor(((mark - lo) / (hi - lo)) * bins)) : -1;
  return (
    <div className="flex items-end gap-[2px]" style={{ height }} aria-hidden>
      {c.map((x, i) => <span key={i} className="flex-1" style={{ height: `${Math.max(3, (x / mx) * 100)}%`, background: i === mb ? "var(--kas)" : "var(--text)", opacity: i === mb ? 1 : x ? 0.75 : 0.12 }} />)}
    </div>
  );
}

/** Horizontal labelled mini bars (e.g. model comparison). The strong row is orange, others ink-grey. */
export function MiniBars({ rows, max, format }: { rows: { label: string; v: number; color?: string; strong?: boolean }[]; max?: number; format: (v: number) => string }) {
  const m = max ?? Math.max(...rows.map((r) => r.v));
  return (
    <ul className="space-y-1.5" aria-hidden>
      {rows.map((r) => (
        <li key={r.label} className="grid grid-cols-[72px_1fr_44px] items-center gap-2 text-[12px]">
          <span className={cn("truncate", r.strong ? "font-semibold text-fg" : "text-muted")}>{r.label}</span>
          <span className="h-2 bg-surface2"><span className="block h-full" style={{ width: `${(r.v / m) * 100}%`, background: r.strong ? "var(--kas)" : "var(--rival-fill)" }} /></span>
          <span className={cn("num text-right", r.strong ? "font-semibold text-fg" : "text-muted")}>{format(r.v)}</span>
        </li>))}
    </ul>
  );
}

/** One square per run; invalid runs (if any) in red. */
export function DotMatrix({ total, bad = 0, cols = 50, size = 5, gap = 2, color = "var(--text)" }: { total: number; bad?: number; cols?: number; size?: number; gap?: number; color?: string }) {
  const rows = Math.ceil(total / cols);
  return (
    <svg viewBox={`0 0 ${cols * (size + gap)} ${rows * (size + gap)}`} width="100%" aria-hidden>
      {Array.from({ length: total }, (_, i) => <rect key={i} x={(i % cols) * (size + gap)} y={Math.floor(i / cols) * (size + gap)} width={size} height={size} fill={i < bad ? "var(--bad)" : color} opacity={i < bad ? 1 : 0.85} />)}
    </svg>
  );
}

export function Legend({ items, className }: { items: { color: string; label: ReactNode; dashed?: boolean; square?: boolean }[]; className?: string }) {
  return (
    <div className={cn("flex flex-wrap items-center gap-x-4 gap-y-1 text-[12.5px] text-muted", className)}>
      {items.map((i, k) => (
        <span key={k} className="inline-flex items-center gap-1.5">
          {i.dashed ? <i className="inline-block w-4 border-t-2 border-dashed" style={{ borderColor: i.color }} /> : <i className="inline-block h-2.5 w-2.5" style={{ background: i.color }} />}
          {i.label}
        </span>))}
    </div>
  );
}

/* ---------------------------------------------------------------- disclosure ("Chi tiết") */
export function Expander({ title, children, className, count, id }: { title: ReactNode; children: ReactNode; className?: string; count?: number; id?: string }) {
  return (
    <details id={id} className={cn("xp group scroll-mt-28 border-b border-t border-b-line border-t-[var(--ink)]", className)}>
      <summary className="flex cursor-pointer select-none items-center gap-3 py-3.5 text-[14.5px] font-semibold transition-colors hover:text-[var(--acc-text,var(--kas-text))]">
        <Plus className="xp-chev h-4 w-4 shrink-0 transition-transform" aria-hidden /><span className="text-muted">Chi tiết ·</span>{title}
        {count != null && <span className="num ml-1 text-[12px] font-normal text-muted">{count}</span>}
      </summary>
      <div className="pb-6 pt-2 text-[13.5px]">{children}</div>
    </details>
  );
}

export function AssumptionChip({ children = "giả định" }: { children?: ReactNode }) {
  return <span className="chip-muted" title="Giả định minh hoạ, không phải số đo">{children}</span>;
}
export function MeasuredChip({ children = "đo được" }: { children?: ReactNode }) {
  return <span className="inline-flex items-center px-1.5 py-px text-[11px] font-semibold" style={{ color: "var(--bg)", background: "var(--kas-text)" }}>{children}</span>;
}

/** Status text with a square marker. */
export function Pill({ tone = "good", children }: { tone?: Tone; children: ReactNode }) {
  return <span className="inline-flex items-center gap-1.5 text-[12.5px] font-semibold" style={{ color: toneText(tone) }}><i className="h-2 w-2" style={{ background: toneVar(tone) }} />{children}</span>;
}

/* ---------------------------------------------------------------- loading / error */
export function PageLoading() {
  return (
    <div className="mx-auto max-w-[1240px] space-y-5 px-4 py-10 md:px-10" aria-busy="true" aria-label="Đang tải">
      <Skeleton className="h-4 w-40" /><Skeleton className="h-14 w-2/3" /><Skeleton className="h-5 w-1/2" />
      <Skeleton className="h-[320px] w-full" />
    </div>
  );
}
export function PageError({ msg }: { msg: string }) {
  return <div className="mx-auto max-w-xl px-6 py-24"><div role="alert" className="border-t-[3px] border-[var(--ink)] pt-4 text-[14px]"><p className="font-semibold text-bad">Không tải được dữ liệu</p><p className="mt-1 text-muted">{msg}. Chạy experiments/dashboard/build_data_v3.py rồi mở trang qua HTTP.</p></div></div>;
}
