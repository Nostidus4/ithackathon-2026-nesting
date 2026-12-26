import { Landing } from "./Landing";
import { useEffect, useMemo, useRef, useState } from "react";
import { AlertTriangle, ClipboardPaste, FileUp, Play, Settings2 } from "lucide-react";
import clsx from "clsx";
import { useApp } from "../store";
import { api } from "../api";
import { checkInput, checkSets, parseInput } from "../inputCheck";
import { bbox, sizesOf } from "../geometry";
import { sizeColor } from "../colors";
import type { Angle, InPiece, Input, Limits, Mode, SampleInfo } from "../types";
import { Button, Disclosure, Field, Modal, Section, Seg, SizeSwatch, fmtInt, fmtN } from "./ui";
import { parseNum } from "../numParse";
import { maxOf } from "../safe";
import { useUx } from "../ux";
import { navigate } from "../nav";

export function PieceThumb({ p, size = 54 }: { p: InPiece; size?: number }) {
  const b = bbox(p.vertices); const w = b.x1 - b.x0 || 1, h = b.y1 - b.y0 || 1; const k = (size - 8) / Math.max(w, h);
  const pts = p.vertices.map(([x, y]) => `${(4 + (x - b.x0) * k + (size - 8 - w * k) / 2).toFixed(1)},${(4 + (b.y1 - y) * k + (size - 8 - h * k) / 2).toFixed(1)}`).join(" ");
  return <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`}><polygon points={pts} fill={sizeColor(p.size)} fillOpacity={0.5} stroke="#25303b" strokeWidth={1} strokeLinejoin="round" /></svg>;
}

// the list is kept between visits, so going back to the landing shows it at once
let samplesCache: SampleInfo[] = [];

export function InputSection({landing = false, compact = false}: {landing?: boolean; compact?: boolean}) {
  const { input, inputName, loadInput, clearInput } = useApp();
  const [samples, setSamples] = useState<SampleInfo[]>(samplesCache); const [sErr, setSErr] = useState<string | null>(null);
  const [errors, setErrors] = useState<string[]>([]); const [paste, setPaste] = useState(false); const [text, setText] = useState("");
  const [over, setOver] = useState(false); const [loading, setLoading] = useState(false); const [gSize, setGSize] = useState<string | null>(null);
  const file = useRef<HTMLInputElement>(null);
  useEffect(() => { if (samplesCache.length) return; api.samples().then((l) => { samplesCache = l; setSamples(l); }).catch((e) => setSErr(e.message)); }, []);

  const accept = (res: { input?: Input; errors: string[] }, name: string) => {
    setErrors(res.errors);
    if (res.input) { const inp = res.input; if (landing) navigate(() => loadInput(inp, name), "forward", "thumb"); else loadInput(inp, name); setGSize(null); if (!res.errors.length) { setPaste(false); setText(""); } }
  };
  const readFile = async (f: File) => {
    if (f.size > 40e6) { setErrors(["File quá lớn (hơn 40 MB)."]); return; }
    accept(parseInput(await f.text()), f.name.replace(/\.json$/i, ""));
  };
  const pickSample = async (name: string) => {
    if (!name) return; setLoading(true); setErrors([]);
    try { accept(checkInput(await api.sample(name)), name); } catch (e) { setErrors([(e as Error).message]); } finally { setLoading(false); }
  };
  const sizes = useMemo(() => (input ? sizesOf(input) : []), [input]);
  const warn = useMemo(() => (input ? checkSets(input) : []), [input]);
  const sz = gSize && sizes.includes(gSize) ? gSize : sizes[0];
  const pieces = useMemo(() => (input && sz ? input.pieces.filter((p) => p.size === sz) : []), [input, sz]);

  if (landing) return <>
    <input ref={file} type="file" accept=".json,application/json" hidden onChange={e => {
      const f = e.target.files?.[0]; if (f) readFile(f); e.target.value = "";
    }} />
    <Landing compact={compact} samples={samples} loading={loading} over={over} setOver={setOver}
      error={errors.join(" ") || sErr || ""} onPick={pickSample} onDrop={readFile}
      onFile={() => file.current?.click()} onPaste={() => { setErrors([]); setPaste(true); }} />
    {paste && <Modal title="Dán JSON" onClose={() => setPaste(false)}
      footer={<button className="btn btn-primary" disabled={!text.trim()} onClick={() => accept(parseInput(text), "Đơn hàng")}>Mở đơn hàng</button>}>
      <textarea autoFocus className="field h-52 font-mono" aria-label="Dán JSON" value={text} onChange={e => setText(e.target.value)}/>
      {errors.length > 0 && <p role="alert" className="text-bad">{errors.join(" ")}</p>}
    </Modal>}
  </>;
  const totalQty = input ? sizes.reduce((a, s) => a + (input.order[s] || 0), 0) : 0;
  return (
    <Section title="Đơn hàng" attrs={{ "data-setting": "order sets_per_size" }}>
      <Disclosure title={input ? inputName : "Chọn đơn hàng"} summary={input ? "Đổi đơn" : undefined} open={!input || errors.length > 0 ? true : undefined} defaultOpen={false} testid="order-disc">
        <div className="space-y-2 pb-1 pt-2">
          <select className="field" value={samples.some((s) => s.name === inputName) ? inputName : ""} disabled={loading} onChange={(e) => pickSample(e.target.value)} aria-label="Chọn bộ dữ liệu mẫu">
            <option value="">{sErr ? "Không tải được danh sách mẫu" : "Chọn bộ dữ liệu mẫu..."}</option>
            {samples.map((s) => <option key={s.name} value={s.name}>{s.name} (khổ {s.W} mm, {Object.values(s.order).reduce((a, b) => a + b, 0)} sp)</option>)}
          </select>
          {sErr && <div className="text-[12px] text-bad">{sErr}</div>}
          <div onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)}
            onDrop={(e) => { e.preventDefault(); setOver(false); const f = e.dataTransfer.files?.[0]; if (f) readFile(f); }}
            onClick={() => file.current?.click()} role="button" tabIndex={0} onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), file.current?.click())}
            className={clsx("flex cursor-pointer items-center gap-2 rounded-md border border-dashed px-3 py-2.5 text-[13px] transition-colors", over ? "border-accent bg-accent-soft text-accent" : "border-line-strong bg-surface2 hover:border-accent hover:bg-white")}>
            <FileUp size={16} className="shrink-0 text-muted" /><span>Kéo thả file JSON vào đây hoặc bấm để chọn</span>
            <input ref={file} type="file" accept=".json,application/json" hidden onChange={(e) => { const f = e.target.files?.[0]; if (f) readFile(f); e.target.value = ""; }} />
          </div>
          <Button size="sm" className="w-full" icon={<ClipboardPaste size={14} />} onClick={() => setPaste((v) => !v)}>{paste ? "Ẩn ô dán" : "Dán nội dung JSON"}</Button>
          {paste && (
            <div className="nep-rise space-y-1.5">
              <textarea className="field h-28 font-mono text-[11.5px]" placeholder='{"W": 1500, "order": {"S": 60}, "pieces": [...]}' value={text} onChange={(e) => setText(e.target.value)} aria-label="Dán JSON" />
              <Button variant="primary" size="sm" className="w-full" disabled={!text.trim()} onClick={() => accept(parseInput(text), "dán-từ-bộ-nhớ-tạm")}>Đọc dữ liệu</Button>
            </div>
          )}
          {errors.length > 0 && (
            <div className="nep-rise rounded-md border border-bad/50 bg-bad-soft p-2 text-[12.5px] text-bad" role="alert">
              <div className="mb-1 flex items-center gap-1 font-semibold"><AlertTriangle size={14} /> {input ? "Cảnh báo dữ liệu" : "Dữ liệu không hợp lệ"}</div>
              <ul className="list-disc space-y-0.5 pl-4">{errors.map((e, i) => <li key={i}>{e}</li>)}</ul>
            </div>
          )}
        </div>
      </Disclosure>
      {input && (
        <div className="mt-1 space-y-2">
          <Disclosure title="Số lượng và bộ rập" summary={`${sizes.length} cỡ · ${fmtInt(totalQty)} sp`}>
            <div className="space-y-3 pb-1 pt-2">
              <Field label="Khổ vải W, cố định theo dữ liệu" unit="mm" id="w-ro" readOnly value={input.W} className="w-36" />
              <table className="tbl">
                <thead><tr><th>Cỡ</th><th className="text-right">Số lượng đặt</th><th className="text-right">Chi tiết/bộ</th></tr></thead>
                <tbody>
                  {sizes.map((s) => { const q = input.pieces.filter((p) => p.size === s).reduce((a, p) => a + p.quantity, 0); return (
                    <tr key={s}><td><SizeSwatch size={s} />{s}</td><td className="num text-right">{fmtInt(input.order[s] || 0)}</td><td className="num text-right">{q}</td></tr>); })}
                  <tr className="font-semibold"><td>Tổng</td><td className="num text-right">{fmtInt(totalQty)}</td><td /></tr>
                </tbody>
              </table>
              <div>
                <div className="mb-1.5 flex items-center justify-between"><span className="text-[12.5px] text-muted">Bộ rập của cỡ</span>
                  <Seg size="sm" value={sz} options={sizes.map((s) => ({ v: s, label: s }))} onChange={setGSize} /></div>
                <div className="grid grid-cols-4 gap-1.5">
                  {pieces.map((p, i) => (
                    <div key={p.id + i} className="rounded-md border border-line bg-white p-0.5 text-center transition-shadow hover:shadow-[var(--shadow-2)]" title={`${p.id}: ${p.vertices.length} đỉnh`}>
                      <div className="flex justify-center"><PieceThumb p={p} size={58} /></div>
                      <div className="truncate text-[11px] font-medium leading-tight">{p.id}</div>
                      <div className="text-[11px] leading-tight text-muted">x{p.quantity}</div>
                    </div>))}
                  {pieces.length === 0 && <div className="col-span-4 text-[12px] text-bad">Cỡ này không có chi tiết.</div>}
                </div>
              </div>
            </div>
          </Disclosure>
          {warn.length > 0 && (
            <div className="nep-rise rounded-md border border-warn/50 bg-warn-soft p-2 text-[12.5px] text-warn" role="alert" data-testid="set-warning">
              <div className="mb-1 flex items-center gap-1 font-semibold"><AlertTriangle size={14} /> Chưa đủ bộ rập</div>
              <ul className="space-y-0.5">
                {warn.map((w) => (
                  <li key={w.size}>
                    {w.none ? <>Cỡ <b>{w.size}</b> không có chi tiết nào.</> : <>Cỡ <b>{w.size}</b>{w.missing.length > 0 && <> thiếu chi tiết: <b>{w.missing.map((m) => `${m.id}${m.quantity > 1 ? ` (x${m.quantity})` : ""}`).join(", ")}</b> mà các cỡ khác có.</>}{w.qtyDiff.length > 0 && <> {w.missing.length ? "Ngoài ra " : ""}khác số lượng: {w.qtyDiff.map((d) => `${d.id} có ${d.have}, cỡ khác ${d.ref}`).join("; ")}.</>}</>}
                  </li>))}
              </ul>
            </div>
          )}
          <Button variant="ghost" size="sm" className="!px-1 text-muted" onClick={() => { navigate(clearInput, "back"); setErrors([]); }}>← Chọn đơn khác</Button>
        </div>
      )}
    </Section>
  );
}

export function RotModal({ onClose }: { onClose: () => void }) {
  const { input, settings, patchSettings } = useApp();
  if (!input) return null;
  const sizes = sizesOf(input).filter((s) => (input.order[s] || 0) > 0);
  const ids = [...new Set(input.pieces.filter((p) => sizes.includes(p.size)).map((p) => p.id))];
  const key = (s: string, id: string) => s + "|" + id;
  const get = (s: string, id: string) => settings.pieceRot[key(s, id)] ?? "auto";
  const has = (s: string, id: string) => input.pieces.some((p) => p.size === s && p.id === id);
  const set = (s: string, id: string, v: "auto" | 0 | 180) => patchSettings({ pieceRot: { ...settings.pieceRot, [key(s, id)]: v } });
  const setAll = (id: string, v: "auto" | 0 | 180) => { const n = { ...settings.pieceRot }; for (const s of sizes) if (has(s, id)) n[key(s, id)] = v; patchSettings({ pieceRot: n }); };
  const parse = (v: string): "auto" | 0 | 180 => (v === "auto" ? "auto" : (Number(v) as Angle));
  const fixed = Object.values(settings.pieceRot).filter((v) => v !== "auto").length;
  return (
    <Modal wide title="Góc xoay từng chi tiết (chế độ Tự do)" onClose={onClose} footer={<><button className="btn" onClick={() => patchSettings({ pieceRot: {} })}>Đặt tất cả về Tự động</button><button className="btn btn-primary" onClick={onClose}>Xong</button></>}>
      <p className="mb-3 text-[13px] text-muted">Mỗi chi tiết có thể giữ 0°, xoay 180° hoặc để phần mềm tự quyết định. Cột cuối áp cùng một giá trị cho mọi cỡ. Đang cố định {fixed} chi tiết.</p>
      <table className="tbl">
        <thead><tr><th>Chi tiết</th>{sizes.map((s) => <th key={s}>Cỡ {s}</th>)}<th>Áp cho mọi cỡ</th></tr></thead>
        <tbody>
          {ids.map((id) => (
            <tr key={id}>
              <td className="font-semibold">{id}</td>
              {sizes.map((s) => <td key={s}>{has(s, id) ? (
                <select className="field py-1" value={String(get(s, id))} onChange={(e) => set(s, id, parse(e.target.value))} aria-label={`${id} cỡ ${s}`}>
                  <option value="auto">Tự động</option><option value="0">0°</option><option value="180">180°</option>
                </select>) : <span className="text-muted">không có</span>}</td>)}
              <td><select className="field py-1" value="" onChange={(e) => e.target.value && setAll(id, parse(e.target.value))} aria-label={`Áp ${id} cho mọi cỡ`}>
                <option value="">Chọn...</option><option value="auto">Tự động</option><option value="0">0°</option><option value="180">180°</option></select></td>
            </tr>))}
        </tbody>
      </table>
    </Modal>
  );
}

const MODES: { v: Mode; label: string; short: string; desc: string }[] = [
  { v: "one_way", label: "Tất cả 1 chiều", short: "1 chiều", desc: "Giữ nguyên hướng như file rập (0°)." },
  { v: "per_set", label: "Mỗi bộ 1 chiều", short: "Mỗi bộ", desc: "Mỗi bộ giữ hoặc xoay 180° cả bộ." },
  { v: "free", label: "Tự do (xoay 180°)", short: "Tự do", desc: "Từng chi tiết 0° hoặc 180°." },
];
const LIMITS: { k: keyof Limits; label: string; unit: string; hint: string }[] = [
  { k: "max_sets", label: "Số bộ tối đa / sơ đồ", unit: "bộ", hint: "ví dụ 8" },
  { k: "max_length", label: "Chiều dài bàn cắt", unit: "mm", hint: "ví dụ 8000 (= 8 m)" },
  { k: "max_layers", label: "Số lớp tối đa / bàn trải", unit: "lớp", hint: "ví dụ 100" },
];

function SettingsSection({ showTime }: { showTime: boolean }) {
  const { settings, patchSettings, limitErrors, input, planJob } = useApp(); const [rot, setRot] = useState(false); const [touched, setTouched] = useState<Record<string, boolean>>({});
  const longest = useMemo(() => (input ? maxOf(input.pieces.map((p) => { const b = bbox(p.vertices); return b.x1 - b.x0; }), 0) : 0), [input]);
  const fixed = Object.values(settings.pieceRot).filter((v) => v !== "auto").length;
  const typed = Object.values(settings.limits).filter((l) => !l.auto).length;
  return (
    <>
      <Section title="Chiều hướng giác">
        <div data-setting="mode">
          <Seg label="Chiều hướng giác" value={settings.mode} options={MODES.map((m) => ({ v: m.v, label: m.short }))} onChange={(v) => patchSettings({ mode: v })} className="w-full" />
          <p className="mt-1.5 text-[12.5px] leading-snug text-muted" aria-live="polite"><b className="font-semibold text-fg">{MODES.find((m) => m.v === settings.mode)?.label}.</b> {MODES.find((m) => m.v === settings.mode)?.desc}</p>
        </div>
        {settings.mode === "free" && input && (
          <Button className="mt-2 w-full" onClick={() => setRot(true)} icon={<Settings2 size={14} />}>Góc xoay từng chi tiết{fixed ? ` (đã đặt ${fixed})` : ""}</Button>
        )}
        {rot && <RotModal onClose={() => setRot(false)} />}
      </Section>
      <Section title="Giới hạn" attrs={{ "data-setting": "max_length max_layers max_sets" }}>
        <Disclosure title={typed ? `${typed} giá trị do bạn nhập` : "Phần mềm tự đề xuất"} defaultOpen={typed > 0} testid="limits-disc">
          <div className="space-y-3 pb-1 pt-3">
            {LIMITS.map((l) => { const s = settings.limits[l.k]; return (
              <div key={l.k}>
                <div className="mb-1 flex items-center justify-between gap-2"><span className="whitespace-nowrap text-[13px] font-medium">{l.label}</span>
                  <Seg size="sm" label={l.label} value={s.auto ? "auto" : "manual"} options={[{ v: "auto", label: "Đề xuất" }, { v: "manual", label: "Nhập" }]}
                    onChange={(v) => patchSettings({ limits: { ...settings.limits, [l.k]: { ...s, auto: v === "auto" } } })} /></div>
                {!s.auto && (() => { const num = parseNum(s.value); const metres = l.k === "max_length" && "value" in num ? num.value : null; const short = metres != null && longest > 0 && metres < longest;
                  return <Field inputMode="decimal" placeholder={l.hint} value={s.value} aria-label={l.label} unit={l.unit} reserve className="nep-rise"
                    error={touched[l.k] || s.value.trim() !== "" ? limitErrors[l.k] : null}
                    hint={metres != null && !limitErrors[l.k] ? <span data-testid="len-hint">{`Hiểu là ${fmtN(metres, metres % 1 ? 2 : 0)} mm = ${fmtN(metres / 1000, 3)} m`}{short && <span className="block text-warn" role="status">{`Bàn ngắn hơn chi tiết dài nhất (${fmtN(longest, 0)} mm), sẽ không xếp được.`}</span>}</span> : undefined}
                    onBlur={() => setTouched((t) => ({ ...t, [l.k]: true }))}
                    onChange={(e) => { setTouched((t) => ({ ...t, [l.k]: true })); patchSettings({ limits: { ...settings.limits, [l.k]: { ...s, value: e.target.value } } }); }} />; })()}
              </div>); })}
            {showTime && planJob.state?.status === "done" && !planJob.busy && <Button variant="ghost" size="sm" className="!px-0 text-accent" onClick={() => window.dispatchEvent(new Event("advisor:start"))}>Bàn dài hơn có lợi không?</Button>}
          </div>
        </Disclosure>
      </Section>
      {showTime && <Section title="Thời gian tối đa" attrs={{ "data-setting": "time_budget" }}>
        <Seg label="Thời gian tối đa" value={settings.timeBudget} options={[1, 3, 5, 10].map((m) => ({ v: m, label: `${m} phút` }))} onChange={(v) => patchSettings({ timeBudget: v })} />
        <p className="mt-2 text-[12.5px] text-muted">Bấm Dừng bất kỳ lúc nào để giữ kết quả tốt nhất đã có.</p>
      </Section>}
    </>
  );
}

const MODE_SHORT: Record<Mode, string> = { one_way: "1 chiều", per_set: "mỗi bộ 1 chiều", free: "tự do" };
function RunBar() {
  const { input, planJob, limitErrors, settings } = useApp(); const { startPlan } = useUx(); const running = planJob.busy;
  const blocked = !input ? "Chọn đơn hàng để bắt đầu." : Object.keys(limitErrors).length ? "Hãy nhập đủ giá trị giới hạn hoặc chọn Đề xuất." : null;
  const typed = Object.values(settings.limits).filter((l) => !l.auto).length;
  return (
    <div className="bottom-0 z-30 border-t border-line-strong bg-white px-4 py-3 shadow-[0_-6px_12px_rgba(16,28,55,.05)] max-[899px]:fixed max-[899px]:inset-x-0 max-[899px]:pb-[max(12px,env(safe-area-inset-bottom))] min-[900px]:sticky" data-testid="runbar">
      {input && !blocked && <div className="mb-2 hidden text-[12.5px] text-muted min-[900px]:block">Giác {MODE_SHORT[settings.mode]} · {typed ? `${typed} giới hạn tự nhập` : "giới hạn tự đề xuất"} · tối đa {settings.timeBudget} phút</div>}
      <Button variant={planJob.state && !running ? "secondary" : "primary"} size="lg" className="w-full" onClick={startPlan} disabled={!!blocked} loading={running} data-testid="run" icon={<Play size={15} fill="currentColor" />}>{running ? "Đang tính..." : planJob.state ? "Tính lại kế hoạch cắt" : "Lập kế hoạch cắt"}</Button>
      {blocked && <div className="mt-1.5 text-[12.5px] text-muted">{blocked}</div>}
    </div>);
}

/** Slot for the assistant (components/Assistant.tsx): mounted just above the settings so it can fill them. */
export function Sidebar({ assistant, showRun = true }: { assistant?: React.ReactNode; showRun?: boolean } = {}) {
  // the assistant announces which settings it changed; pulse them so the change is seen
  useEffect(() => {
    const on = (e: Event) => {
      const keys = (e as CustomEvent<string[]>).detail ?? [];
      const hit = new Set<HTMLElement>();
      for (const k of keys) document.querySelectorAll<HTMLElement>(`[data-setting~="${k}"]`).forEach((el) => hit.add(el));
      hit.forEach((el) => { el.classList.remove("setting-pulse"); void el.offsetWidth; el.classList.add("setting-pulse"); window.setTimeout(() => el.classList.remove("setting-pulse"), 1700); });
    };
    window.addEventListener("settings:applied", on); return () => window.removeEventListener("settings:applied", on);
  }, []);
  return <div className="flex min-h-full flex-col"><div className="flex flex-1 flex-col"><InputSection />{assistant}<SettingsSection showTime={showRun} /></div>{showRun && <RunBar />}</div>;
}
