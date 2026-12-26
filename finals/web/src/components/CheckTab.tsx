import { useRef, useState } from "react";
import { FileUp, FileCheck2, ShieldCheck, Check, X as XIcon, Crosshair } from "lucide-react";
import clsx from "clsx";
import { useApp } from "../store";
import { api } from "../api";
import { checkInput } from "../inputCheck";
import { area, sizesOf } from "../geometry";
import type { Input, Mode, Placement, ResultFile, Validation } from "../types";
import { Badge, Button, EmptyState, Seg, Skeleton, fmt } from "./ui";
import { MarkerViewer } from "./MarkerViewer";
import { sum } from "../metrics";

const RULES: { id: string; title: string; codes: string[] }[] = [
  { id: "file", title: "File kết quả đúng định dạng", codes: ["bad_schema", "bad_input", "bad_mode", "bad_limits", "bad_piece_rot", "duplicate_marker", "bad_spreads", "unknown_marker", "empty_marker", "internal_error"] },
  { id: "shape", title: "Chi tiết đúng rập, giữ thứ tự đỉnh, không lật", codes: ["unknown_size", "unknown_piece", "bad_vertex_count", "bad_shape", "reflected"] },
  { id: "rot", title: "Chỉ xoay 0° hoặc 180° đúng chế độ chiều", codes: ["orientation", "piece_rot"] },
  { id: "cover", title: "Nằm trong khổ vải", codes: ["outside"] },
  { id: "overlap", title: "Các chi tiết không chồng lên nhau (sai số 0,01 mm)", codes: ["overlap", "overlap_check_failed"] },
  { id: "set", title: "Mỗi bộ đủ chi tiết và chỉ một cỡ", codes: ["incomplete_set", "mixed_size_set"] },
  { id: "order", title: "Số sản phẩm từng cỡ đúng bằng đơn hàng", codes: ["order_mismatch", "order"] },
  { id: "limit", title: "Theo giới hạn bàn cắt, số lớp, số bộ", codes: ["limit_length", "limit_layers", "limit_sets"] },
];

function Drop({ label, name, onText }: { label: string; name: string | null; onText: (t: string, n: string) => void }) {
  const ref = useRef<HTMLInputElement>(null); const [over, setOver] = useState(false);
  const read = async (f: File) => onText(await f.text(), f.name);
  return (
    <div onClick={() => ref.current?.click()} role="button" tabIndex={0} onKeyDown={(e) => e.key === "Enter" && ref.current?.click()}
      onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)} onDrop={(e) => { e.preventDefault(); setOver(false); const f = e.dataTransfer.files?.[0]; if (f) void read(f); }}
      className={clsx("file-well flex cursor-pointer items-center gap-2 rounded border border-dashed px-3 py-4 text-[13px]", over ? "border-accent bg-accent-soft" : "border-line-strong bg-surface2 hover:bg-white")}>
      {name ? <FileCheck2 size={36} className="text-good"/> : <FileUp size={36} className="text-accent" />}<div><div className="font-medium">{label}</div><div className="text-muted">{name ?? "Thả hoặc chọn file JSON"}</div></div>
      <input ref={ref} type="file" accept=".json,application/json" hidden onChange={(e) => { const f = e.target.files?.[0]; if (f) void read(f); e.target.value = ""; }} />
    </div>
  );
}

export function CheckTab() {
  const { input: appInput, inputName, settings, limits, pieceRotList } = useApp();
  const [inp, setInp] = useState<{ input: Input; name: string } | null>(null); const [res, setRes] = useState<{ file: ResultFile; name: string } | null>(null);
  const [useApp_, setUseApp] = useState(true); const [mode, setMode] = useState<Mode>(settings.mode);
  const [errs, setErrs] = useState<string[]>([]); const [val, setVal] = useState<Validation | null>(null); const [busy, setBusy] = useState(false); const [netErr, setNetErr] = useState<string | null>(null);
  const input = useApp_ && appInput ? appInput : inp?.input ?? null;
  const loadIn = (t: string, name: string) => { try { const r = checkInput(JSON.parse(t)); if (r.input) { setInp({ input: r.input, name }); setErrs(r.errors); setUseApp(false); } else setErrs(["File đầu vào: " + r.errors.join(" ")]); } catch (e) { setErrs(["File đầu vào không phải JSON: " + (e as Error).message]); } };
  const loadRes = (t: string, name: string) => {
    try {
      const o = JSON.parse(t); const bad: string[] = [];
      if (!o || !Array.isArray(o.markers)) bad.push("Thiếu danh sách markers.");
      if (!o || !Array.isArray(o.placements)) bad.push("Thiếu danh sách placements.");
      if (bad.length) { setErrs(["File kết quả: " + bad.join(" ")]); return; }
      setRes({ file: o, name }); setVal(null); setErrs([]);
    } catch (e) { setErrs(["File kết quả không phải JSON: " + (e as Error).message]); }
  };
  const run = async () => {
    if (!input || !res) return; setBusy(true); setNetErr(null); setVal(null);
    try { setVal(await api.validate({ input, result: res.file, mode, limits: limits(), piece_rot: mode === "free" ? pieceRotList() : undefined })); } catch (e) { setNetErr((e as Error).message); } finally { setBusy(false); }
  };
  const byMarker = new Map<number, Placement[]>(); const where = new Map<number, { marker: number; i: number }>();
  const [focus, setFocus] = useState<{ marker: number; idx: number; key: number } | null>(null);
  const jump = (e: { marker_id?: number; piece_index?: number }) => {
    const w = e.piece_index != null ? where.get(e.piece_index) : undefined; const marker = w?.marker ?? e.marker_id; if (marker == null) return;
    setFocus({ marker, idx: w?.i ?? -1, key: Date.now() });
    requestAnimationFrame(() => document.getElementById("chk-marker-" + marker)?.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "center" }));
  };
  if (res && input) {
    const ref = new Map(input.pieces.map((q) => [q.size + "|" + q.id, q]));
    res.file.placements.forEach((p, fi) => {
      if (!p || !Array.isArray(p.vertices) || p.vertices.length < 3) return;
      const r = ref.get(p.size + "|" + p.piece_id); let rot: 0 | 180 = 0; // direction inferred from the vertices vs the input shape
      if (r && r.vertices.length === p.vertices.length) { let d = 0; for (let i = 1; i < r.vertices.length; i++) d += (p.vertices[i][0] - p.vertices[0][0]) * (r.vertices[i][0] - r.vertices[0][0]) + (p.vertices[i][1] - p.vertices[0][1]) * (r.vertices[i][1] - r.vertices[0][1]); rot = d < 0 ? 180 : 0; }
      const a = byMarker.get(p.marker_id) ?? []; where.set(fi, { marker: p.marker_id, i: a.length }); a.push({ ...p, rotation: rot }); byMarker.set(p.marker_id, a);
    });
  }
  return (
    <div className="mx-auto max-w-[1100px] space-y-4">
      <div className="check-form">
        <h2>Kiểm tra kết quả</h2>
        <p>Đối chiếu sơ đồ cắt với đơn hàng và các giới hạn đã đặt.</p>
        <div className="grid gap-3 md:grid-cols-2">
          <div className="flex flex-col gap-2">
            {appInput && <label className="use-current"><input type="checkbox" checked={useApp_} onChange={(e) => setUseApp(e.target.checked)} />Dùng dữ liệu đang nạp ({inputName})</label>}
            {!(useApp_ && appInput) && <Drop label="File dữ liệu đầu vào" name={inp?.name ?? null} onText={loadIn} />}
          </div>
          <Drop label="File kết quả" name={res?.name ?? null} onText={loadRes} />
        </div>
        <div className="check-tools flex flex-wrap items-center gap-3">
          <span className="text-muted">Chiều hướng</span>
          <Seg value={mode} onChange={setMode} options={[{ v: "one_way", label: "Tất cả 1 chiều" }, { v: "per_set", label: "Mỗi bộ 1 chiều" }, { v: "free", label: "Tự do" }]} />
          <Button variant="primary" onClick={run} disabled={!input || !res} loading={busy} icon={<ShieldCheck size={15} />} data-testid="run-check">{busy ? "Đang kiểm tra..." : "Kiểm tra"}</Button>
          {!res && <span className="text-[12.5px] text-muted">Chọn file kết quả để bắt đầu.</span>}

        </div>
        {errs.length > 0 && <div className="rounded border border-bad/50 bg-bad-soft p-2 text-[13px] text-bad" role="alert"><ul className="list-disc pl-4">{errs.map((e, i) => <li key={i}>{e}</li>)}</ul></div>}
        {netErr && <div className="rounded border border-bad/50 bg-bad-soft p-2 text-[13px] text-bad" role="alert">{netErr}</div>}
      </div>
      {!val && !busy && !res && !netErr && <EmptyState icon={<ShieldCheck size={28} />} title="Chưa có file để kiểm tra">Thả file kết quả (JSON) vào ô bên trên. Phần mềm kiểm tra độc lập với thuật toán, theo từng điều kiện của đề.</EmptyState>}
      {busy && <div className="card space-y-2 p-4" aria-busy="true" aria-label="Đang kiểm tra"><Skeleton style={{ height: 22, width: "40%" }} />{RULES.map((r) => <Skeleton key={r.id} style={{ height: 18 }} />)}</div>}
      {val && !busy && (
        <div className="card p-4" data-testid="check-result">
          <div className="mb-2 flex flex-wrap items-center gap-3">{val.ok ? <Badge kind="good">Hợp lệ</Badge> : <Badge kind="bad">Không hợp lệ ({val.errors.length} lỗi)</Badge>}
            <span className="num text-[13px] text-muted">Chồng lấn lớn nhất <b className="text-fg">{fmt(val.max_overlap_mm)} mm</b> · Lọt ngoài vải lớn nhất <b className="text-fg">{fmt(val.max_outside_mm)} mm</b> · Sai số cho phép 0,01 mm</span></div>
          <ul className="mb-3 grid gap-1 md:grid-cols-2" data-testid="rules" aria-label="Từng điều kiện của đề">
            {RULES.map((r, ri) => { const bad = val.errors.filter((e) => r.codes.includes(e.code)); const first = bad.find((e) => e.piece_index != null || e.marker_id != null);
              return <li key={r.id} style={{ ["--i" as string]: ri * 0.55 }} data-state={bad.length ? "fail" : "pass"} className={clsx("nep-rise flex items-start gap-2 rounded border px-2.5 py-1.5 text-[13px]", bad.length ? "border-bad/40 bg-bad-soft text-bad" : "border-line")}>
                {bad.length ? <XIcon size={15} className="mt-0.5 shrink-0" aria-label="Không đạt" /> : <Check size={15} className="mt-0.5 shrink-0 text-good" aria-label="Đạt" />}
                <span className="min-w-0 flex-1">{r.title}{bad.length > 0 && <span className="block text-[12px]">{bad.length} lỗi{first && <button className="ml-2 inline-flex items-center gap-1 underline focus-visible:outline focus-visible:outline-2" onClick={() => jump(first)}><Crosshair size={12} />Xem chỗ lỗi</button>}</span>}</span>
              </li>; })}
          </ul>
          {val.ok ? <p className="text-[13px] text-good">Kết quả thỏa mọi điều kiện hợp lệ của đề thi.</p> : (
            <table className="tbl"><thead><tr><th>Mã lỗi</th><th>Sơ đồ</th><th>Bộ</th><th>Mô tả</th></tr></thead>
              <tbody>{val.errors.map((e, i) => <tr key={i} className={clsx((e.piece_index != null || e.marker_id != null) && "cursor-pointer hover:bg-surface2")} onClick={() => jump(e)} title={e.piece_index != null || e.marker_id != null ? "Bấm để xem chỗ lỗi trên hình" : undefined}><td className="font-mono text-[12px]">{e.code}</td><td className="num">{e.marker_id ?? ""}</td><td className="num">{e.set_id ?? ""}</td><td>{e.message}</td></tr>)}</tbody></table>)}
        </div>)}
      {res && input && byMarker.size > 0 && (
        <div className="space-y-3">
          <h3 className="h-sec">Hình vẽ từ file kết quả</h3>
          {[...byMarker.entries()].sort((a, b) => a[0] - b[0]).map(([id, pl]) => {
            const len = Math.max(...pl.flatMap((p) => p.vertices.map((v) => v[0])), 1); const a = sum(pl.map((p) => area(p.vertices)));
            const sp = res.file.markers.find((m) => m.marker_id === id)?.spreads ?? [];
            return (
              <div key={id} id={"chk-marker-" + id} className="card"><div className="num border-b border-line px-3 py-2 text-[13px]"><b>Sơ đồ {id}</b> · {sizesOf(input).map((s) => { const n = new Set(pl.filter((p) => p.size === s).map((p) => p.set_id)).size; return n ? `${s}: ${n} bộ` : null; }).filter(Boolean).join(", ")} · dài {fmt(len / 1000)} m · hiệu suất {fmt((a / (len * input.W)) * 100)}% · lớp {sp.join(" + ") || "?"}</div>
                <MarkerViewer className="h-[200px] border-0" placements={pl} W={input.W} length={len} colorBy="size" labels compact fitKey={id + "" + len} focusIdx={focus?.marker === id && focus.idx >= 0 ? focus.idx : null} focusKey={focus?.marker === id ? focus.key : undefined} /></div>);
          })}
        </div>)}
    </div>
  );
}
