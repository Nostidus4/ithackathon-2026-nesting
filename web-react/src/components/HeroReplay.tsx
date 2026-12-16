/* Big real layout with an "anytime" replay: n(t) comes from the solver's commit log; kits light up left-to-right (x order, cosmetic).
   When finished, one whole kit (the last one, "bộ thứ n") is filled in the signal colour and annotated. */
import { useEffect, useMemo, useRef, useState } from "react";
import { useInView } from "framer-motion";
import { Pause, Play, RotateCcw } from "lucide-react";
import { useApp } from "../lib/app";
import { drawableFromDoc, loadLayout } from "../lib/data";
import { tailMM, vd } from "../lib/product";
import type { Drawable, LayoutDoc } from "../types";
import { LayoutCanvas } from "../viewer/LayoutCanvas";
import { useViewStore } from "../viewer/viewStore";
import { commitN, kitRanks, tOf, uOf, type TimeAxis } from "../viewer/replay";
import { Skeleton } from "./ui/misc";
import { SourceTip } from "./ds";
import { cn } from "../lib/utils";

const AXIS: TimeAxis = { t0: 0.004, t1: 100 };
const fmtT = (t: number) => (t < 0.1 ? t.toFixed(3) : t < 10 ? t.toFixed(2) : t.toFixed(1)).replace(".", ",");

export function HeroReplay({ set, runKey, height = 330, seconds = 9, annotate = true }: { set: string; runKey: string; height?: number; seconds?: number; annotate?: boolean }) {
  const { s, theme, reduceMotion } = useApp();
  const [doc, setDoc] = useState<LayoutDoc | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => { let ok = true; loadLayout(set).then((d) => ok && setDoc(d)).catch((e) => ok && setErr(String(e))); return () => { ok = false; }; }, [set]);
  const store = useViewStore(s.fabric.L, s.fabric.W);
  const run = doc?.runs[runKey];
  const dr: Drawable | null = useMemo(() => (doc && run ? drawableFromDoc(doc, run.pl, run.blocks?.blocks) : null), [doc, run]);
  const ranks = useMemo(() => (dr ? kitRanks(dr) : null), [dr]);
  const res = s.methods.find((m) => m.key === runKey)?.results[set];
  const commits = (res?.commits ?? []) as [number, number][];
  const ub = doc?.UB ?? res?.ub ?? 0;

  // clock + smoothed kit counter
  const [u, setU] = useState(reduceMotion ? 1 : 0);
  const [playing, setPlaying] = useState(false);
  const [shown, setShown] = useState(reduceMotion ? 999 : 0);
  const st = useRef({ u, shown }); st.current = { u, shown };
  const box = useRef<HTMLDivElement>(null);
  const inView = useInView(box, { once: true, margin: "-10% 0px" });
  useEffect(() => { if (inView && dr && !reduceMotion) setPlaying(true); }, [inView, dr, reduceMotion]);
  useEffect(() => {
    if (!playing) return;
    let id = 0, prev = performance.now();
    const tick = (now: number) => {
      const dt = Math.max(0, Math.min(0.05, (now - prev) / 1000)); prev = now;
      const nu = Math.min(1, st.current.u + dt / seconds);
      const target = commitN(commits, tOf(AXIS, nu));
      const ns = Math.min(target, st.current.shown + dt * 14);
      setU(nu); setShown(ns);
      if (nu >= 1 && ns >= target) { setPlaying(false); return; }
      id = requestAnimationFrame(tick);
    };
    id = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(id);
  }, [playing, seconds, commits]);
  const t = tOf(AXIS, u);
  const nSolver = reduceMotion ? (run?.n ?? 0) : commitN(commits, t);
  const kitAlpha = useMemo(() => (ranks && !reduceMotion && u < 1 + 1e-9 && shown < 999 ? (k: number) => Math.max(0, Math.min(1, shown - (ranks.get(k) ?? 0))) : undefined), [ranks, shown, u, reduceMotion]);
  const toggle = () => { if (u >= 1 && !playing) { setU(0); setShown(0); setPlaying(true); } else setPlaying((p) => !p); };
  const scrub = (nu: number) => { setPlaying(false); setU(nu); setShown(commitN(commits, tOf(AXIS, nu))); };

  const dens = doc && dr && run ? (run.n * doc.A_set) / (dr.xmax * doc.W) : NaN;
  const nShown = reduceMotion ? nSolver : Math.round(Math.min(shown, nSolver));
  const done = reduceMotion || (u >= 1 && !playing);
  // accent = the kit with the largest id ("bộ thứ n")
  const accent = useMemo(() => (dr ? Math.max(...dr.items.map((i) => i.kit)) : null), [dr]);
  const accBox = useMemo(() => {
    if (!dr || accent == null) return null;
    let x0 = Infinity, x1 = -Infinity;
    for (const it of dr.items) if (it.kit === accent) { const r = dr.defs[it.type].rad * 0.6; x0 = Math.min(x0, it.x - r); x1 = Math.max(x1, it.x + r); }
    return { x0, x1 };
  }, [dr, accent]);
  const cbox = useRef<HTMLDivElement>(null);
  const [cw, setCw] = useState<{ w: number; h: number } | null>(null);
  useEffect(() => { const el = cbox.current; if (!el) return; const ro = new ResizeObserver(() => { const b = el.getBoundingClientRect(); setCw({ w: b.width, h: b.height }); }); ro.observe(el); return () => ro.disconnect(); }, [dr]);
  // mirror Canvas2DRenderer.fit / origin (PAD_X 18, PAD_TOP 18, ruler 30)
  const L = s.fabric.L, W = s.fabric.W;
  const geo = cw ? (() => { const sc = Math.min((cw.w - 36) / L, (cw.h - 18 - 30 - 8) / W); return { sc, X: (x: number) => cw.w / 2 + (x - L / 2) * sc, top: (cw.h - 30) / 2 + 9 - (W / 2) * sc }; })() : null;

  return (
    <figure ref={box} className="relative">
      {annotate && <div className="relative h-10" aria-hidden>
        {geo && accBox && done && (
          <span className="absolute bottom-1 whitespace-nowrap pr-2 text-right text-[13.5px] font-semibold leading-tight text-kas" style={{ right: `calc(100% - ${geo.X((accBox.x0 + accBox.x1) / 2)}px)` }}>
            Bộ thứ {run?.n} <span className="ann text-[15px] font-normal">· {dr?.items.filter((i) => i.kit === accent).length} chi tiết của một bộ quần</span> ↘
          </span>)}
      </div>}
      <div ref={cbox} className="relative" style={{ height: `clamp(150px, 27vw, ${height}px)` }}>
        {err && <p className="p-5 text-[13px] text-muted">Không tải được bố cục ({err}).</p>}
        {!dr && !err && <Skeleton className="absolute inset-4" />}
        {annotate && geo && accBox && done && <span aria-hidden className="pointer-events-none absolute top-0 z-[1] w-px bg-[var(--kas)]" style={{ left: geo.X((accBox.x0 + accBox.x1) / 2), height: geo.top + 4 }} />}
        {dr && <LayoutCanvas drawable={dr} store={store} theme={theme} colorBy="kit" kitAlpha={kitAlpha} accentKit={done ? accent : null} reduceMotion={reduceMotion} interactive={false}
          label={`Bố cục KAS trên ${set}: ${run?.n} trên ${ub} bộ`} />}
      </div>
      <div className="mx-[18px] flex flex-wrap items-center gap-x-5 gap-y-2 border-t border-[var(--ink)] pt-3">
        <button className="grid h-9 w-9 shrink-0 place-items-center bg-[var(--ink)] text-[var(--bg)] transition-opacity hover:opacity-85 disabled:opacity-40" onClick={toggle} aria-label={playing ? "Tạm dừng" : "Phát lại quá trình xếp"} disabled={reduceMotion || !commits.length}>
          {playing ? <Pause className="h-4 w-4" /> : u >= 1 ? <RotateCcw className="h-4 w-4" /> : <Play className="h-4 w-4" />}
        </button>
        <p className="flex items-baseline gap-1.5" aria-live="polite"><span className="numeral text-[40px] text-[var(--kas)]">{nShown}</span><span className="num text-[13px] text-muted">/ {ub} bộ · t = {fmtT(reduceMotion ? (res?.wall ?? 100) : t)} s</span></p>
        <div className="min-w-[200px] flex-1"><Timeline commits={commits} ub={ub} u={reduceMotion ? 1 : u} onPick={reduceMotion ? undefined : scrub} /></div>
        <p className="num flex flex-wrap gap-x-4 text-[12.5px] text-muted">
          <span>n/UB <b className="text-fg">{run ? vd(run.n / ub, 3) : "–"}</b></span>
          <span>mật độ <b className="text-fg">{Number.isFinite(dens) ? `${vd(dens * 100, 1)}%` : "–"}</b></span>
          <span>đuôi thừa <b className="text-fg">{dr && doc ? `${tailMM(doc.L, dr.xmax)} mm` : "–"}</b></span>
          {run?.valid && <span className="text-kas">hợp lệ</span>}
          <SourceTip label="n(t) từ log solver" source="results/bench/kas_m9/mini_new_s0 (commit n=…). Bộ sáng theo thứ tự vị trí x, chỉ để minh hoạ; số n là của solver." />
        </p>
      </div>
    </figure>
  );
}

function Timeline({ commits, ub, u, onPick }: { commits: [number, number][]; ub: number; u: number; onPick?: (u: number) => void }) {
  const W = 1000, H = 40, top = 4, bot = 14;
  const X = (t: number) => uOf(AXIS, t) * W, Y = (n: number) => top + (1 - n / Math.max(1, ub)) * (H - top - bot);
  let d = `M0 ${Y(0)}`, best = 0;
  for (const [tt, n] of commits) { if (n <= best) continue; d += `H${X(tt)}V${Y(n)}`; best = n; }
  d += `H${W}`;
  const cut = u * W;
  return (
    <div className={cn("relative min-w-0", onPick && "cursor-pointer")}
      role={onPick ? "slider" : "img"} tabIndex={onPick ? 0 : -1} aria-label="Số bộ theo thời gian (thang log)" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(u * 100)}
      onKeyDown={(e) => { if (!onPick) return; if (e.key === "ArrowRight") onPick(Math.min(1, u + 0.05)); if (e.key === "ArrowLeft") onPick(Math.max(0, u - 0.05)); }}
      onPointerDown={(e) => { if (!onPick) return; const b = e.currentTarget.getBoundingClientRect(); onPick(Math.min(1, Math.max(0, (e.clientX - b.left) / b.width))); }}>
      <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" width="100%" height={H} aria-hidden className="block overflow-visible">
        <defs><clipPath id="hr-cut"><rect x={0} y={0} width={cut} height={H} /></clipPath></defs>
        <line x1={0} x2={W} y1={Y(ub)} y2={Y(ub)} stroke="var(--text)" strokeDasharray="2 3" vectorEffect="non-scaling-stroke" opacity={0.5} />
        <path d={d} fill="none" stroke="var(--line-strong)" strokeWidth={1.5} vectorEffect="non-scaling-stroke" />
        <g clipPath="url(#hr-cut)"><path d={`${d}V${H - bot}H0Z`} fill="var(--kas)" opacity={0.12} /><path d={d} fill="none" stroke="var(--kas)" strokeWidth={2.5} vectorEffect="non-scaling-stroke" /></g>
        <line x1={cut} x2={cut} y1={0} y2={H - bot} stroke="var(--text)" strokeWidth={1.5} vectorEffect="non-scaling-stroke" />
      </svg>
      <div className="pointer-events-none absolute inset-x-0 bottom-0 flex whitespace-nowrap text-[10px] text-subtle">
        {[0.01, 0.1, 1, 10, 100].map((x) => <span key={x} className={cn("num absolute", x === 100 ? "-translate-x-full" : "-translate-x-1/2")} style={{ left: `${(X(x) / W) * 100}%` }}>{String(x).replace(".", ",")} s</span>)}
      </div>
      <span className="num pointer-events-none absolute right-0 whitespace-nowrap text-[10px] text-muted" style={{ top: Y(ub) - 13 }}>trần {ub}</span>
    </div>
  );
}
