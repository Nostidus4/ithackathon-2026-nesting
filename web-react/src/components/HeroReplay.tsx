/* Big real layout with an "anytime" replay: n(t) comes from the solver's commit log; kits light up left-to-right (x order, cosmetic). */
import { useEffect, useMemo, useRef, useState } from "react";
import { useInView } from "framer-motion";
import { Pause, Play, RotateCcw, ShieldCheck } from "lucide-react";
import { useApp } from "../lib/app";
import { drawableFromDoc, loadLayout } from "../lib/data";
import type { Drawable, LayoutDoc } from "../types";
import { LayoutCanvas } from "../viewer/LayoutCanvas";
import { useViewStore } from "../viewer/viewStore";
import { commitN, kitRanks, tOf, uOf, type TimeAxis } from "../viewer/replay";
import { Skeleton } from "./ui/misc";
import { SourceTip } from "./ds";
import { cn } from "../lib/utils";

const AXIS: TimeAxis = { t0: 0.004, t1: 100 };
const fmtT = (t: number) => (t < 0.1 ? t.toFixed(3) : t < 10 ? t.toFixed(2) : t.toFixed(1)).replace(".", ",");

export function HeroReplay({ set, runKey, height = 330, seconds = 9 }: { set: string; runKey: string; height?: number; seconds?: number }) {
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
      const dt = Math.min(0.05, (now - prev) / 1000); prev = now;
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
  return (
    <div ref={box} className="relative">
      <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-3 px-5 pt-4">
        <div className="min-w-0">
          <p className="eyebrow">Sơ đồ thật · {set} · KAS {res?.wall != null ? `${Math.round(res.wall)} s` : ""}</p>
          <p className="mt-1 flex items-baseline gap-2">
            <span className="num text-[44px] font-semibold leading-none tracking-[-0.03em] text-kas" aria-live="polite">{nShown}</span>
            <span className="num text-[18px] text-muted">/ {ub} kit</span>
            <span className="num ml-2 rounded-md bg-surface2 px-2 py-0.5 text-[12px] text-muted">t = {fmtT(reduceMotion ? (res?.wall ?? 100) : t)} s</span>
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-x-6 gap-y-2">
          {[["n/UB", run ? (run.n / ub).toFixed(3).replace(".", ",") : "–"], ["Mật độ vải", Number.isFinite(dens) ? `${(dens * 100).toFixed(1).replace(".", ",")}%` : "–"], ["Đuôi vải thừa", dr && doc ? `${Math.round(doc.L - dr.xmax)} mm` : "–"]].map(([l, v]) => (
            <div key={l}><p className="text-[11px] text-muted">{l}</p><p className="num text-[15px] font-semibold">{v}</p></div>))}
          {run?.valid && <span className="inline-flex items-center gap-1 rounded-full px-2 py-1 text-[11.5px] font-medium" style={{ color: "var(--good)", background: "var(--good-soft)" }}><ShieldCheck className="h-3.5 w-3.5" />Hợp lệ</span>}
        </div>
      </div>
      <div className="relative mt-3 grid-bg" style={{ height: `clamp(190px, 25vw, ${height}px)` }}>
        {err && <p className="p-5 text-[13px] text-muted">Không tải được bố cục ({err}).</p>}
        {!dr && !err && <Skeleton className="absolute inset-4" />}
        {dr && <LayoutCanvas drawable={dr} store={store} theme={theme} colorBy="kit" kitAlpha={kitAlpha} reduceMotion={reduceMotion} interactive={false}
          label={`Bố cục KAS trên ${set}: ${run?.n} trên ${ub} kit`} />}
      </div>
      <div className="flex items-center gap-3 border-t border-line px-5 py-3">
        <button className="btn btn-primary btn-icon h-9 w-9 shrink-0 rounded-full" onClick={toggle} aria-label={playing ? "Tạm dừng" : "Phát replay"} disabled={reduceMotion || !commits.length}>
          {playing ? <Pause className="h-4 w-4" /> : u >= 1 ? <RotateCcw className="h-4 w-4" /> : <Play className="h-4 w-4" />}
        </button>
        <Timeline commits={commits} ub={ub} u={reduceMotion ? 1 : u} onPick={reduceMotion ? undefined : scrub} />
        <SourceTip label="n(t) từ log solver" source={`results/bench/kas_m9/mini_new_s0 (commit n=…). Kit sáng theo thứ tự vị trí x, chỉ để minh hoạ; số n là của solver.`} />
      </div>
    </div>
  );
}

function Timeline({ commits, ub, u, onPick }: { commits: [number, number][]; ub: number; u: number; onPick?: (u: number) => void }) {
  const W = 1000, H = 44, top = 4, bot = 14;
  const X = (t: number) => uOf(AXIS, t) * W, Y = (n: number) => top + (1 - n / Math.max(1, ub)) * (H - top - bot);
  let d = `M0 ${Y(0)}`, best = 0; const pts: [number, number][] = [];
  for (const [tt, n] of commits) { if (n <= best) continue; d += `H${X(tt)}V${Y(n)}`; best = n; pts.push([tt, n]); }
  d += `H${W}`;
  const cut = u * W;
  return (
    <div className={cn("relative min-w-0 flex-1", onPick && "cursor-pointer")}
      role={onPick ? "slider" : "img"} tabIndex={onPick ? 0 : -1} aria-label="Số kit theo thời gian (thang log)" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(u * 100)}
      onKeyDown={(e) => { if (!onPick) return; if (e.key === "ArrowRight") onPick(Math.min(1, u + 0.05)); if (e.key === "ArrowLeft") onPick(Math.max(0, u - 0.05)); }}
      onPointerDown={(e) => { if (!onPick) return; const b = e.currentTarget.getBoundingClientRect(); onPick(Math.min(1, Math.max(0, (e.clientX - b.left) / b.width))); }}>
      <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" width="100%" height={H} aria-hidden className="block overflow-visible">
        <defs><clipPath id="hr-cut"><rect x={0} y={0} width={cut} height={H} /></clipPath></defs>
        <line x1={0} x2={W} y1={Y(ub)} y2={Y(ub)} stroke="var(--good)" strokeDasharray="4 4" vectorEffect="non-scaling-stroke" opacity={0.6} />
        <path d={`${d}V${H - bot}H0Z`} fill="var(--surface-3)" />
        <g clipPath="url(#hr-cut)"><path d={`${d}V${H - bot}H0Z`} fill="var(--kas)" opacity={0.18} /><path d={d} fill="none" stroke="var(--kas)" strokeWidth={2} vectorEffect="non-scaling-stroke" /></g>
        <line x1={cut} x2={cut} y1={0} y2={H - bot} stroke="var(--text)" strokeWidth={1.5} vectorEffect="non-scaling-stroke" />
      </svg>
      {pts.map(([tt, n]) => <span key={tt} className="absolute h-2 w-2 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-[var(--surface)] bg-kas" style={{ left: `${(X(tt) / W) * 100}%`, top: Y(n) }} title={`${tt} s: n = ${n}`} />)}
      <div className="pointer-events-none absolute inset-x-0 bottom-0 flex whitespace-nowrap text-[10px] text-subtle">
        {[0.01, 0.1, 1, 10, 100].map((x) => <span key={x} className={cn("num absolute", x === 100 ? "-translate-x-full" : "-translate-x-1/2")} style={{ left: `${(X(x) / W) * 100}%` }}>{String(x).replace(".", ",")} s</span>)}
      </div>
      <span className="num pointer-events-none absolute right-0 whitespace-nowrap text-[10px] text-good" style={{ top: Y(ub) - 13 }}>UB {ub}</span>
    </div>
  );
}
