import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { ChevronLeft, ChevronRight, Pause, Play, X } from "lucide-react";
import { cn } from "../lib/utils";

export interface Scene { id: string; title: string; dur: number; anchors: { at: number; sel: string }[] }
/** ~60 s: Bài toán 14 + Ý tưởng 18 + Kết quả 16 + Bằng chứng 12. */
export const SCENES: Scene[] = [
  { id: "bai-toan", title: "Bài toán", dur: 14, anchors: [{ at: 0, sel: "top" }, { at: 5.5, sel: "bai-toan" }] },
  { id: "y-tuong", title: "Ý tưởng", dur: 18, anchors: [{ at: 0, sel: "y-tuong" }] },
  { id: "ket-qua", title: "Kết quả", dur: 16, anchors: [{ at: 0, sel: "ket-qua" }] },
  { id: "bang-chung", title: "Bằng chứng", dur: 12, anchors: [{ at: 0, sel: "bang-chung" }] },
];
export const TOTAL = SCENES.reduce((a, s) => a + s.dur, 0);

export interface DemoState { active: boolean; playing: boolean; scene: number; t: number; finished: boolean; runId: number }
const OFF: DemoState = { active: false, playing: false, scene: 0, t: 0, finished: false, runId: 0 };
export const DemoCtx = createContext<DemoState>(OFF);
export const useDemo = () => useContext(DemoCtx);

export function useDemoController(reduceMotion: boolean) {
  const [st, setSt] = useState<DemoState>(OFF);
  const ref = useRef(st); ref.current = st;
  const scrolled = useRef("");

  const scrollTo = useCallback((id: string) => {
    const el = id === "top" ? null : document.getElementById(id);
    if (id === "top") window.scrollTo({ top: 0, behavior: reduceMotion ? "auto" : "smooth" });
    else el?.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "start" });
  }, [reduceMotion]);

  // clock
  useEffect(() => {
    if (!st.active || !st.playing) return;
    let id = 0, prev = performance.now();
    const tick = (now: number) => {
      const dt = Math.min(0.1, (now - prev) / 1000); prev = now;
      setSt((s) => {
        if (!s.active || !s.playing) return s;
        let t = s.t + dt, scene = s.scene;
        if (t >= SCENES[scene].dur) {
          if (scene === SCENES.length - 1) return { ...s, t: SCENES[scene].dur, playing: false, finished: true };
          scene += 1; t = 0;
        }
        return { ...s, t, scene };
      });
      id = requestAnimationFrame(tick);
    };
    id = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(id);
  }, [st.active, st.playing]);

  // scroll anchors
  useEffect(() => {
    if (!st.active) { scrolled.current = ""; return; }
    const sc = SCENES[st.scene]; let a = sc.anchors[0];
    for (const x of sc.anchors) if (st.t >= x.at) a = x;
    const key = `${st.runId}:${st.scene}:${a.sel}`;
    if (scrolled.current !== key) { scrolled.current = key; scrollTo(a.sel); }
  }, [st.active, st.scene, st.t, st.runId, scrollTo]);

  const start = useCallback(() => setSt((s) => ({ active: true, playing: true, scene: 0, t: 0, finished: false, runId: s.runId + 1 })), []);
  const stop = useCallback(() => setSt((s) => ({ ...OFF, runId: s.runId })), []);
  const toggle = useCallback(() => setSt((s) => (s.finished ? { ...s, scene: 0, t: 0, finished: false, playing: true, runId: s.runId + 1 } : { ...s, playing: !s.playing })), []);
  const pause = useCallback(() => setSt((s) => (s.playing ? { ...s, playing: false } : s)), []);
  const go = useCallback((d: number) => setSt((s) => {
    const sc = Math.min(SCENES.length - 1, Math.max(0, s.scene + d));
    return { ...s, scene: sc, t: 0, finished: false, runId: s.runId + 0 };
  }), []);
  return { st, start, stop, toggle, pause, go, setSt };
}

/** Floating control bar: Space = play/pause, arrows = prev/next scene, Esc = exit. Any user interaction pauses. */
export function DemoBar({ ctl, caption }: { ctl: ReturnType<typeof useDemoController>; caption: string }) {
  const { st, stop, toggle, go } = ctl;
  const elapsed = SCENES.slice(0, st.scene).reduce((a, s) => a + s.dur, 0) + st.t;
  return (
    <div role="region" aria-label="Điều khiển demo" className="fixed inset-x-3 bottom-[68px] z-50 mx-auto max-w-3xl rounded-2xl border border-line bg-surface p-3 shadow-2xl md:bottom-5">
      <div className="mb-2 flex gap-1" aria-hidden>
        {SCENES.map((s, i) => (
          <div key={s.id} className="h-1 flex-1 overflow-hidden rounded-full bg-surface2">
            <div className="h-full bg-kas" style={{ width: `${i < st.scene ? 100 : i === st.scene ? (st.t / s.dur) * 100 : 0}%` }} />
          </div>))}
      </div>
      <div className="flex items-center gap-2">
        <button className="btn btn-icon btn-sm h-9 w-9" onClick={() => go(-1)} aria-label="Cảnh trước (mũi tên trái)"><ChevronLeft className="h-4 w-4" /></button>
        <button className="btn btn-primary btn-icon btn-sm h-9 w-9" onClick={toggle} aria-label={st.playing ? "Tạm dừng (Space)" : "Phát (Space)"}>{st.playing ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}</button>
        <button className="btn btn-icon btn-sm h-9 w-9" onClick={() => go(1)} aria-label="Cảnh sau (mũi tên phải)"><ChevronRight className="h-4 w-4" /></button>
        <div className="min-w-0 flex-1 px-1">
          <p className="label-xs">{st.scene + 1}/{SCENES.length} · {SCENES[st.scene].title}<span className="ml-2 font-normal normal-case tracking-normal tnum">{Math.round(elapsed)} / {TOTAL} s{!st.playing && !st.finished ? " · tạm dừng" : ""}{st.finished ? " · hết" : ""}</span></p>
          <p className={cn("mt-0.5 text-[13.5px] leading-snug text-fg")} aria-live="polite">{caption}</p>
        </div>
        <button className="btn btn-ghost btn-icon btn-sm h-9 w-9" onClick={stop} aria-label="Thoát demo (Esc)"><X className="h-4 w-4" /></button>
      </div>
      <p className="mt-1.5 hidden text-[11px] text-muted sm:block"><span className="kbd">Space</span> tạm dừng · <span className="kbd">←</span> <span className="kbd">→</span> đổi cảnh · <span className="kbd">Esc</span> thoát · cuộn hoặc chạm vào trang cũng sẽ tạm dừng</p>
    </div>
  );
}
