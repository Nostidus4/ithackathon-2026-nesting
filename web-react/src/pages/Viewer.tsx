import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { AlertTriangle, CheckCircle2, Crosshair, Maximize2, PanelRightClose, PanelRightOpen, ZoomIn, ZoomOut, Keyboard } from "lucide-react";
import { useApp } from "../lib/app";
import { setQuery } from "../route";
import { tailMM, vd } from "../lib/product";
import { defaultRun, defsFromPieces, drawableFromDoc, drawableFromRun, fmt, loadLayout, loadReplay, num } from "../lib/data";
import type { Drawable, LayoutDoc, ReplayDoc } from "../types";
import { LayoutCanvas, type HoverInfo, type LayoutCanvasHandle } from "../viewer/LayoutCanvas";
import { useViewStore } from "../viewer/viewStore";
import { Minimap } from "../viewer/Minimap";
import { ReplayBar } from "../viewer/ReplayBar";
import { ReplayPlayer, axisFor, commitN, kitRanks, useClock } from "../viewer/replay";
import { Callout, Seg, Skeleton } from "../components/ui/misc";
import { Tip } from "../components/ui/tooltip";
import { cn } from "../lib/utils";

type Mode = "one" | "ab" | "swipe" | "diff";

export default function Viewer({ q }: { q: URLSearchParams }) {
  const { s, theme, reduceMotion } = useApp();
  const [ds, setDs] = useState(q.get("ds") ?? "mini_30");
  const dset = s.datasets.find((d) => d.key === ds) ?? s.datasets[0];
  const [set, setSet] = useState(q.get("set") ?? "");
  const cur = dset.instances.includes(set) ? set : (dset.instances.includes(s.story.hero_instance ?? "") ? s.story.hero_instance! : dset.instances[0]);
  const [doc, setDoc] = useState<LayoutDoc | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [ka, setKa] = useState(q.get("a") ?? "");
  const [kb, setKb] = useState(q.get("b") ?? "none");
  const [mode, setMode] = useState<Mode>((["one", "ab", "swipe", "diff"].includes(q.get("mode") ?? "") ? q.get("mode") : "one") as Mode);
  const [colorBy, setColorBy] = useState<"kit" | "type">("kit");
  const [blocks, setBlocks] = useState(false);
  const [panel, setPanel] = useState(() => window.innerWidth >= 1024);
  const [hover, setHover] = useState<HoverInfo | null>(null);
  const [sel, setSel] = useState<number | null>(null);
  const [swipe, setSwipe] = useState(50);
  const [help, setHelp] = useState(false);
  const [size, setSize] = useState({ w: 800, h: 400 });
  const stage = useRef<HTMLDivElement>(null);
  const hA = useRef<LayoutCanvasHandle>(null);
  const store = useViewStore(s.fabric.L, s.fabric.W);

  useEffect(() => {
    let alive = true; setDoc(null); setErr(null); setSel(null); store.home();
    loadLayout(cur).then((d) => alive && setDoc(d)).catch((e) => alive && setErr(String(e)));
    return () => { alive = false; };
  }, [cur, store]);
  useEffect(() => {
    const el = stage.current; if (!el) return;
    const ro = new ResizeObserver(() => { const b = el.getBoundingClientRect(); setSize({ w: b.width, h: b.height }); });
    ro.observe(el); return () => ro.disconnect();
  }, [doc]);

  const keys = useMemo(() => (doc ? s.methods.map((m) => m.key).filter((k) => doc.runs[k]) : []), [doc, s]);
  const A = keys.includes(ka) ? ka : defaultRun(keys);
  const B = kb === "none" ? null : keys.includes(kb) ? kb : null;
  const eff: Mode = !B && mode !== "one" ? "one" : mode;
  useEffect(() => { setQuery("viewer", { ds, set: cur, a: A ?? "", b: B ?? "none", mode: eff }); }, [ds, cur, A, B, eff]);
  const lab = (k: string) => s.methods.find((m) => m.key === k)?.short_label ?? k;
  const defs = useMemo(() => (doc ? defsFromPieces(doc.pieces) : null), [doc]);
  const drA = useMemo(() => (doc && defs && A ? drawableFromDoc(doc, doc.runs[A].pl, doc.runs[A].blocks?.blocks, defs) : null), [doc, defs, A]);
  const drB = useMemo(() => (doc && defs && B ? drawableFromDoc(doc, doc.runs[B].pl, doc.runs[B].blocks?.blocks, defs) : null), [doc, defs, B]);
  const runA = doc && A ? doc.runs[A] : null, runB = doc && B ? doc.runs[B!] : null;
  const info = s.instances[cur];

  // ---------------- replay (real snapshots when present, else commit curve)
  const [replay, setReplay] = useState<ReplayDoc | null>(null);
  useEffect(() => { let ok = true; setReplay(null); loadReplay(cur, !!s.replay?.[cur]).then((r) => ok && setReplay(r)); return () => { ok = false; }; }, [cur, s]);
  const clock = useClock(10, reduceMotion);
  const [replayOn, setReplayOn] = useState(false);
  useEffect(() => { setReplayOn(false); clock.setU(0); }, [cur]); // eslint-disable-line react-hooks/exhaustive-deps
  const commits = (A && s.methods.find((m) => m.key === A)?.results[cur]?.commits) || [];
  const replayDefs = useMemo(() => (replay ? defsFromPieces(replay.pieces) : null), [replay]);
  const player = useMemo(() => (replay && replayDefs ? new ReplayPlayer(replay, replayDefs, axisFor(replay.snapshots.map((x) => x.t), replay.time_budget)) : null), [replay, replayDefs]);
  const axis = useMemo(() => player?.axis ?? axisFor(commits.length ? commits.map((c) => c[0]) : [0.01, 100], runA?.wall ?? 100), [player, commits, runA]);
  const rankA = useMemo(() => (drA ? kitRanks(drA) : null), [drA]);
  const scene = player && replayOn ? player.sceneAt(clock.u) : null;
  const tNow = Math.exp(Math.log(axis.t0) + clock.u * (Math.log(axis.t1) - Math.log(axis.t0)));
  const nCurve = commitN(commits as [number, number][], tNow);
  const curveAlpha = useMemo(() => (!player && replayOn && rankA ? (k: number) => ((rankA.get(k) ?? 0) < nCurve ? 1 : 0.1) : undefined), [player, replayOn, rankA, nCurve]);
  const shownA: Drawable | null = scene ? scene.drawable : drA;
  const replayable = !!player || commits.length > 0;
  const setU = (u: number) => { setReplayOn(true); clock.setU(u); };
  const toggleReplay = () => { if (!replayOn) { setReplayOn(true); if (clock.u >= 1) clock.setU(0); clock.play(); } else clock.toggle(); };
  const nReplay = scene ? scene.n : player ? 0 : nCurve;

  // ---------------- selection / hover
  const kitA = hover?.kit ?? sel;
  const kitList = useMemo(() => {
    if (!drA) return [] as { kit: number; x: number; y: number; pieces: number }[];
    const m = new Map<number, { sx: number; sy: number; n: number; mx: number }>();
    for (const it of drA.items) { const e = m.get(it.kit) ?? { sx: 0, sy: 0, n: 0, mx: Infinity }; e.sx += it.x; e.sy += it.y; e.n++; e.mx = Math.min(e.mx, it.x); m.set(it.kit, e); }
    return [...m.entries()].sort((a, b) => a[1].mx - b[1].mx).map(([kit, e]) => ({ kit, x: e.sx / e.n, y: e.sy / e.n, pieces: e.n }));
  }, [drA]);
  const flyKit = useCallback((kit: number | null) => { setSel(kit); const k = kitList.find((x) => x.kit === kit); if (k) hA.current?.flyTo(k.x, k.y, 5); }, [kitList]);
  const step = useCallback((d: 1 | -1) => {
    if (!kitList.length) return; const i = kitList.findIndex((x) => x.kit === sel);
    flyKit(kitList[(i < 0 ? (d > 0 ? 0 : kitList.length - 1) : (i + d + kitList.length) % kitList.length)].kit);
  }, [kitList, sel, flyKit]);
  useEffect(() => {
    const f = (e: KeyboardEvent) => {
      if (/^(INPUT|TEXTAREA|SELECT)$/.test((e.target as HTMLElement).tagName) || e.metaKey || e.ctrlKey) return;
      if (e.key.toLowerCase() === "f" && (e.target as HTMLElement).tagName !== "CANVAS") hA.current?.fit();
      else if (e.key === "?") setHelp((h) => !h);
    };
    window.addEventListener("keydown", f); return () => window.removeEventListener("keydown", f);
  }, []);

  const dens = runA && drA && doc ? (runA.n * doc.A_set) / (drA.xmax * doc.W) : NaN;
  const piecesOfSel = useMemo(() => {
    if (kitA == null || !drA) return null;
    const its = drA.items.filter((i) => i.kit === kitA);
    const x0 = Math.min(...its.map((i) => i.x)), x1 = Math.max(...its.map((i) => i.x));
    return { n: its.length, types: new Set(its.map((i) => i.type)).size, x0, x1 };
  }, [kitA, drA]);
  const hi = hover && drA ? drA.items[hover.item] : null;
  const hd = hi && drA ? drA.defs[hi.type] : null;

  const canvasA = (
    <LayoutCanvas ref={hA} drawable={shownA} store={store} theme={theme} colorBy={colorBy} highlightKit={scene ? null : kitA} showBlocks={blocks && !scene}
      kitAlpha={curveAlpha} onHover={setHover} onSelect={setSel} onStepKit={step} reduceMotion={reduceMotion}
      label={`Bố cục ${A ? lab(A) : ""} trên ${cur}: ${runA?.n ?? 0} bộ. Dùng mũi tên để di chuyển, cộng/trừ để thu phóng, F để vừa khung, [ và ] để chọn bộ.`} />
  );
  const canvasB = (extra?: Partial<React.ComponentProps<typeof LayoutCanvas>>) => (
    <LayoutCanvas drawable={drB} store={store} theme={theme} colorBy={colorBy} showBlocks={blocks} reduceMotion={reduceMotion} label={`Bố cục ${B ? lab(B) : ""}`} {...extra} />
  );

  return (
    <div className="flex h-[calc(100dvh-163px)] flex-col lg:h-[calc(100dvh-107px)]">
      {/* toolbar */}
      <div className="flex flex-wrap items-center gap-2 border-b border-[var(--ink)] px-3 py-2 md:px-6">
        <Seg label="Bộ dữ liệu" value={ds} onChange={(v) => { setDs(v); setSet(""); }} options={s.datasets.map((d) => ({ v: d.key, l: d.key.replace("_", "-") }))} className="hidden sm:inline-flex" />
        <label className="sr-only" htmlFor="v-inst">Instance</label>
        <select id="v-inst" className="sel h-9 w-[calc(50%-4px)] font-mono text-[13px] sm:w-auto" value={cur} onChange={(e) => setSet(e.target.value)}>
          {dset.instances.map((i) => <option key={i} value={i}>{i} · UB {s.instances[i].UB}</option>)}
        </select>
        <label className="sr-only" htmlFor="v-a">Lần chạy A</label>
        <select id="v-a" className="sel h-9 w-[calc(50%-4px)] text-[13px] sm:w-auto" value={A ?? ""} onChange={(e) => setKa(e.target.value)}>
          {keys.map((k) => <option key={k} value={k}>A: {lab(k)}</option>)}</select>
        <label className="sr-only" htmlFor="v-b">Lần chạy B</label>
        <select id="v-b" className="sel h-9 w-[calc(50%-4px)] text-[13px] sm:w-auto" value={B ?? "none"} onChange={(e) => { setKb(e.target.value); if (e.target.value !== "none" && mode === "one") setMode("ab"); }}>
          <option value="none">B: không so sánh</option>{keys.map((k) => <option key={k} value={k}>B: {lab(k)}</option>)}</select>
        {B && <Seg label="Chế độ so sánh" value={eff} onChange={setMode} options={[{ v: "ab", l: "Cạnh nhau" }, { v: "swipe", l: "Vuốt" }, { v: "diff", l: "Chồng viền" }]} />}
        <div className="ml-auto flex items-center gap-2">
          <Seg label="Tô màu" value={colorBy} onChange={setColorBy} options={[{ v: "kit", l: "Theo bộ" }, { v: "type", l: "Theo loại" }]} className="hidden md:inline-flex" />
          {runA?.blocks
            ? <button className="btn btn-sm h-9" aria-pressed={blocks} onClick={() => setBlocks(!blocks)} style={blocks ? { borderColor: "var(--kas)" } : undefined}>Khối</button>
            : <span className="chip hidden lg:inline-flex" title="Chỉ run ACC-2 trên mini_30 có dữ liệu khối">không có dữ liệu khối</span>}
          <Tip content="Phím tắt"><button className="btn btn-ghost btn-icon btn-sm h-9 w-9" aria-label="Phím tắt" onClick={() => setHelp(!help)}><Keyboard className="h-4 w-4" /></button></Tip>
          <button className="btn btn-ghost btn-icon btn-sm h-9 w-9" aria-label={panel ? "Ẩn bảng thông tin" : "Hiện bảng thông tin"} aria-pressed={panel} onClick={() => setPanel(!panel)}>{panel ? <PanelRightClose className="h-4 w-4" /> : <PanelRightOpen className="h-4 w-4" />}</button>
        </div>
      </div>

      {err && <div className="p-4"><Callout kind="warn">Không có dữ liệu bố cục cho instance này ({err}).</Callout></div>}
      {!doc && !err && <div className="p-4"><Skeleton className="h-[50vh] w-full" /></div>}
      {doc && drA && runA && (
        <div className="relative flex min-h-0 flex-1">
          <div className="relative min-w-0 flex-1" ref={stage}>
            <div className="grid-bg absolute inset-0">
              {eff === "ab" ? (
                <div className="grid h-full grid-rows-2 md:grid-cols-2 md:grid-rows-1">
                  <div className="relative min-h-0 border-b border-line md:border-b-0 md:border-r">{canvasA}<Tag>A · {lab(A!)} · {runA.n} bộ</Tag></div>
                  <div className="relative min-h-0">{canvasB({ interactive: true, highlightKit: null })}<Tag tone="rival">B · {lab(B!)} · {runB?.n} bộ</Tag></div>
                </div>
              ) : (
                <>
                  {canvasA}
                  {eff === "swipe" && drB && (
                    <>
                      <div className="pointer-events-none absolute inset-0" style={{ clipPath: `inset(0 0 0 ${swipe}%)`, background: "var(--bg)" }}>
                        <div className="grid-bg h-full w-full">{canvasB({ interactive: false })}</div></div>
                      <div className="pointer-events-none absolute inset-y-0 w-0.5 bg-[var(--ink)]" style={{ left: `${swipe}%` }} />
                      <input type="range" min={0} max={100} value={swipe} onChange={(e) => setSwipe(+e.target.value)} aria-label="Vị trí vuốt giữa A và B"
                        className="absolute bottom-10 left-1/2 z-10 w-[min(70%,420px)] -translate-x-1/2 accent-[var(--ink)]" />
                      <Tag>A · {lab(A!)} · {runA.n}</Tag><Tag tone="rival" right>B · {lab(B!)} · {runB?.n}</Tag>
                    </>)}
                  {eff === "diff" && drB && (
                    <div className="pointer-events-none absolute inset-0">{canvasB({ interactive: false, outlineOnly: true, outlineColor: "#ff5a1f" })}</div>)}
                  {eff === "diff" && <Tag>A tô màu · B chỉ viền cam</Tag>}
                  {eff === "one" && <Tag>{lab(A!)} · {runA.n} / {doc.UB} bộ</Tag>}
                </>
              )}
            </div>
            {/* floating toolbar */}
            <div className="absolute bottom-11 left-3 flex flex-col gap-2 md:bottom-12">
              <div className="hidden md:block"><Minimap drawable={drA} store={store} theme={theme} main={size} /></div>
              <div className="flex gap-0 border border-[var(--ink)] bg-[var(--bg)]">
                <Tip content="Thu nhỏ (−)"><button className="btn btn-ghost btn-icon btn-sm h-9 w-9" aria-label="Thu nhỏ" onClick={() => hA.current?.zoomBy(1 / 1.5)}><ZoomOut className="h-4 w-4" /></button></Tip>
                <Tip content="Phóng to (+)"><button className="btn btn-ghost btn-icon btn-sm h-9 w-9" aria-label="Phóng to" onClick={() => hA.current?.zoomBy(1.5)}><ZoomIn className="h-4 w-4" /></button></Tip>
                <Tip content="Vừa khung (F)"><button className="btn btn-ghost btn-icon btn-sm h-9 w-9" aria-label="Vừa khung" onClick={() => hA.current?.fit()}><Maximize2 className="h-4 w-4" /></button></Tip>
                {sel != null && <Tip content="Bỏ chọn (Esc)"><button className="btn btn-ghost btn-sm h-9" onClick={() => setSel(null)}><Crosshair className="h-4 w-4" />Bộ {sel}</button></Tip>}
              </div>
            </div>
            {hi && hd && hover && !scene && (
              <div className="pointer-events-none fixed z-30 border border-[var(--ink)] bg-[var(--bg)] px-3 py-2 text-xs" style={{ left: Math.min(hover.x + 14, window.innerWidth - 230), top: hover.y + 14 }}>
                <b className="mono">{hd.id}</b> · bộ {hi.kit}<br />loại {hi.type} · {Math.round(hd.area).toLocaleString("vi-VN")} mm²<br />
                góc {(((hi.th * 180) / Math.PI % 360) + 360) % 360 < 0.01 ? "0" : ((((hi.th * 180) / Math.PI) % 360 + 360) % 360).toFixed(1)}° · tâm ({hi.x.toFixed(0)}, {hi.y.toFixed(0)})
              </div>)}
            {help && (
              <div className="absolute right-3 top-3 z-20 w-64 border-2 border-[var(--ink)] bg-[var(--bg)] p-4 text-[13px]" style={{ boxShadow: "var(--shadow-md)" }} role="dialog" aria-label="Phím tắt">
                <p className="label-xs mb-2">Phím tắt (khi canvas đang focus)</p>
                <ul className="space-y-1.5"><li><span className="kbd">←↑↓→</span> di chuyển</li><li><span className="kbd">+</span> <span className="kbd">−</span> thu phóng</li><li><span className="kbd">F</span> vừa khung</li><li><span className="kbd">[</span> <span className="kbd">]</span> bộ trước/sau</li><li><span className="kbd">Esc</span> bỏ chọn</li><li>Cuộn chuột / chụm hai ngón: thu phóng · nhấp đúp: phóng to</li></ul>
              </div>)}
          </div>

          {panel && (
            <aside aria-label="Thông tin" className="absolute inset-x-0 bottom-0 z-20 max-h-[55%] overflow-y-auto border-t-2 border-[var(--ink)] bg-[var(--bg)] lg:static lg:max-h-none lg:w-[300px] lg:shrink-0 lg:border-l lg:border-t-0">
              <div className="space-y-5 p-4">
                <div>
                  <p className="mb-1 text-[13px] font-semibold text-kas">A · {lab(A!)}</p>
                  <p className="numeral text-[72px] text-[var(--kas)]">{runA.n}<span className="ml-1 text-[16px] font-normal tracking-normal text-muted"> / {doc.UB} bộ</span></p>
                  <span className={cn("mt-2 inline-flex items-center gap-1.5 text-[13px] font-medium", runA.valid ? "text-good" : "text-bad")}>{runA.valid ? <CheckCircle2 className="h-4 w-4" /> : <AlertTriangle className="h-4 w-4" />}{runA.valid ? "Hợp lệ (validator của solver)" : "KHÔNG hợp lệ"}</span>
                  <dl className="mt-3 grid grid-cols-2 gap-x-3 gap-y-2 text-[13px]">
                    {[["n/UB", vd(runA.n / doc.UB, 3)], ["mật độ", `${vd(dens * 100, 1)} %`], ["xmax", `${vd(drA.xmax, 1)} mm`], ["đuôi thừa", `${tailMM(doc.L, drA.xmax)} mm`], ["wall (solver)", runA.wall != null ? `${vd(runA.wall, 1)} s` : "–"]].map(([k, v]) => (
                      <div key={k}><dt className="text-xs text-muted">{k}</dt><dd className="tnum font-medium">{v}</dd></div>))}
                  </dl>
                  {runA.sleep && <p className="mt-2 text-xs text-warn">Đồng hồ ngoài {runA.wall_ext} s bị lệch do máy ngủ; wall là số của solver.</p>}
                  {runA.kits_in_file !== runA.n && <p className="mt-2 text-xs text-bad">File output có {runA.kits_in_file} set_id, khác n = {runA.n}.</p>}
                </div>
                {B && runB && (
                  <div className="border-t border-line pt-4"><p className="label-xs mb-1" style={{ color: "var(--rival)" }}>B · {lab(B)}</p>
                    <p className="tnum text-2xl font-semibold">{runB.n} <span className="text-sm font-normal text-muted">bộ · A − B = {runA.n - runB.n >= 0 ? "+" : ""}{runA.n - runB.n}</span></p>
                    <p className="mt-1 text-xs text-muted tnum">xmax B {drB ? vd(drB.xmax, 1) : "–"} mm · đuôi thừa {drB ? tailMM(doc.L, drB.xmax) : "–"} mm</p></div>)}
                <div className="border-t border-line pt-4">
                  <p className="mb-1 text-[13px] font-semibold">{kitA != null ? `Bộ ${kitA}${hover ? " (đang rê)" : " (đã chọn)"}` : "Bộ"}</p>
                  {piecesOfSel ? <p className="text-[13px] leading-relaxed" aria-live="polite"><b className="tnum">{piecesOfSel.n}</b> mảnh, <b className="tnum">{piecesOfSel.types}</b> loại; trải từ x = <span className="tnum">{piecesOfSel.x0.toFixed(0)}</span> đến <span className="tnum">{piecesOfSel.x1.toFixed(0)}</span> mm.</p>
                    : <p className="text-[13px] text-muted">Rê chuột lên một mảnh để làm sáng cả bộ, bấm để khóa chọn.</p>}
                  <ul className="scroll-thin mt-3 grid max-h-44 grid-cols-6 gap-1 overflow-y-auto" aria-label="Danh sách bộ theo vị trí">
                    {kitList.map((k, i) => (
                      <li key={k.kit}><button className={cn("h-8 w-full border text-xs tnum", sel === k.kit ? "border-[var(--kas)] bg-[var(--kas)] font-semibold text-white" : "border-line hover:border-[var(--ink)]")} onClick={() => flyKit(k.kit)} aria-label={`Bộ ${k.kit}, thứ ${i + 1} từ trái`}>{k.kit}</button></li>))}
                  </ul>
                </div>
                {info && <p className="border-t border-line pt-4 text-xs leading-relaxed text-muted">{info.n_types} loại mảnh, {info.per_kit} mảnh/bộ{info.circles ? `, ${info.circles} loại tròn` : ""} · diện tích một bộ {num(Math.round(info.A_set))} mm² · UB = {info.UB}.{info.desc ? ` ${info.desc}.` : ""} Bố cục lấy trực tiếp từ file output; kiểm tra chính thức thuộc checker của ban tổ chức.</p>}
              </div>
            </aside>)}
        </div>
      )}

      {/* replay */}
      {doc && drA && (
        <div className="border-t border-[var(--ink)] px-3 py-2.5 md:px-6">
          {replayable ? (
            <ReplayBar axis={axis} commits={(player ? player.doc.snapshots.map((x) => [x.t, x.n]) : commits) as [number, number][]} ub={doc.UB} u={clock.u} setU={setU} playing={clock.playing} toggle={toggleReplay}
              nNow={nReplay} real={!!player} fixture={!!replay?.fixture}
              extra={player ? (replay?.fixture ? "Dữ liệu thử để kiểm tra giao diện, không phải kết quả solver." : `${player.doc.snapshots.length} snapshot do solver ghi.`) : "Chỉ có (t, n) từ log; bộ sáng theo thứ tự vị trí x, không phải thứ tự của solver."} />
          ) : <p className="text-[13px] text-muted">Replay: lần chạy A ({A ? lab(A) : ""}) không có log commit của solver{replay ? "" : " và chưa có snapshot thật"}.</p>}
        </div>
      )}
    </div>
  );
}

function Tag({ children, tone, right }: { children: React.ReactNode; tone?: "rival"; right?: boolean }) {
  return <span className={cn("pointer-events-none absolute top-2 z-10 bg-[var(--bg)] px-2 py-0.5 text-[12.5px] font-semibold", right ? "right-2" : "left-2")} style={{ color: tone ? "var(--rival)" : "var(--kas-text)" }}>{children}</span>;
}
