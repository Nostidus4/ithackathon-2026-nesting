import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { AlertTriangle, Check, Loader2, Lock, Redo2, RotateCw, Sparkles, Trash2, Undo2, Unlock, X, Plus } from "lucide-react";
import clsx from "clsx";
import { createPortal } from "react-dom";
import { useApp } from "../store";
import type { Placement, Plan, Pt } from "../types";
import { bbox, bboxCenter, conflictsFromPairs, outsideSet, overlapPairs, rot180, translate, type BBox } from "../geometry";
import { markerLength, setStatus, withMarker } from "../metrics";
import { area } from "../geometry";
import { MarkerViewer } from "./MarkerViewer";
import { Badge, Seg, fmt } from "./ui";
import { useJob } from "../jobs";

interface Item { uid: number; p: Placement; locked: boolean }
interface Snap { items: Item[]; removed: Item[] }

export function EditorModal({ plan, markerIdx, onClose }: { plan: Plan; markerIdx: number; onClose: () => void }) {
  const { input, settings, buildRequest, setEdit, revalidate, originals } = useApp();
  const marker = plan.markers[markerIdx];
  const algo = originals.find((p) => p.id === plan.id)?.markers.find((m) => m.marker_id === marker.marker_id) ?? marker;   // the algorithm's own result, before any manual edit
  const initial = useRef<Snap>({ items: marker.placements.map((p, i) => ({ uid: i, p, locked: false })), removed: [] });
  const [cur, setCur] = useState<Snap>(initial.current);
  const past = useRef<Snap[]>([]); const future = useRef<Snap[]>([]); const [, bump] = useState(0);
  const [sel, setSel] = useState<Set<number>>(new Set()); const [colorBy, setColorBy] = useState<"size" | "set">("size");
  const [labels, setLabels] = useState(true); const [whole, setWhole] = useState(settings.mode === "per_set"); const [snap, setSnap] = useState(true);
  const [drag, setDrag] = useState<{ off: [number, number]; pairs: [number, number][]; out: Set<number> } | null>(null);
  const dragBase = useRef<{ pairs: [number, number][] } | null>(null);
  const renest = useJob(); const [msg, setMsg] = useState<string | null>(null);
  const uidNext = useRef(marker.placements.length + 1000);
  const dirty = past.current.length > 0 || cur !== initial.current;

  const W = input!.W; const items = cur.items;
  const pls = useMemo(() => items.map((i) => i.p), [items]);
  const boxes = useMemo<BBox[]>(() => pls.map((p) => bbox(p.vertices)), [pls]);
  const uidIdx = useMemo(() => { const m = new Map<number, number>(); items.forEach((it, i) => m.set(it.uid, i)); return m; }, [items]);
  const conf = useMemo(() => conflictsFromPairs(overlapPairs(pls, boxes), outsideSet(boxes, W)), [pls, boxes, W]);
  const status = useMemo(() => setStatus(pls, input!), [pls, input]);
  const missing = status.filter((s) => !s.complete);

  const selIdx = useMemo(() => { const s = new Set<number>(); for (const u of sel) { const i = uidIdx.get(u); if (i !== undefined) s.add(i); } return s; }, [sel, uidIdx]);
  const lockedIdx = useMemo(() => { const s = new Set<number>(); items.forEach((it, i) => { if (it.locked) s.add(i); }); return s; }, [items]);

  const commit = useCallback((next: Snap) => { past.current.push(cur); future.current = []; setCur(next); }, [cur]);
  const undo = () => { const p = past.current.pop(); if (!p) return; future.current.push(cur); setCur(p); bump((x) => x + 1); };
  const redo = () => { const n = future.current.pop(); if (!n) return; past.current.push(cur); setCur(n); bump((x) => x + 1); };

  const liveOverlap = drag ? conflictsFromPairs([...(dragBase.current?.pairs ?? []), ...drag.pairs], drag.out) : conf;
  const overlapCount = liveOverlap.overlap.size, outsideCount = liveOverlap.outside.size;

  // live metrics
  const len = markerLength(pls); const areaSum = useMemo(() => pls.reduce((s, p) => s + area(p.vertices), 0), [pls]);
  const eff = len > 0 ? (areaSum / (len * W)) * 100 : 0;
  const layers = marker.spreads.reduce((a, b) => a + b, 0); const dLen = len - algo.length_mm; const dEff = eff - algo.efficiency; const dFab = (dLen * layers) / 1000;
  const sgn = (v: number, d: number) => (v > 0 ? "+" : "") + fmt(v, d);

  // --- drag ---
  const snapDelta = (dx: number, dy: number, scale: number): [number, number] => {
    if (!snap || dragSel.size === 0) return [dx, dy];
    const th = 8 / scale; let sb: BBox | null = null;
    for (const i of dragSel) { const b = boxes[i]; sb = sb ? { x0: Math.min(sb.x0, b.x0), y0: Math.min(sb.y0, b.y0), x1: Math.max(sb.x1, b.x1), y1: Math.max(sb.y1, b.y1) } : { ...b }; }
    if (!sb) return [dx, dy];
    const m = { x0: sb.x0 + dx, x1: sb.x1 + dx, y0: sb.y0 + dy, y1: sb.y1 + dy };
    let bx = th, by = th, rx = dx, ry = dy;
    const tryX = (d: number) => { if (Math.abs(d) < Math.abs(bx)) { bx = d; rx = dx + d; } };
    const tryY = (d: number) => { if (Math.abs(d) < Math.abs(by)) { by = d; ry = dy + d; } };
    tryX(-m.x0); tryY(-m.y0); tryY(W - m.y1);
    for (let i = 0; i < boxes.length; i++) {
      if (dragSel.has(i)) continue; const o = boxes[i];
      if (o.y1 > m.y0 - th && o.y0 < m.y1 + th) { tryX(o.x1 - m.x0); tryX(o.x0 - m.x1); tryX(o.x0 - m.x0); tryX(o.x1 - m.x1); }
      if (o.x1 > m.x0 - th && o.x0 < m.x1 + th) { tryY(o.y1 - m.y0); tryY(o.y0 - m.y1); tryY(o.y0 - m.y0); tryY(o.y1 - m.y1); }
    }
    return [Math.abs(bx) < th ? rx : dx, Math.abs(by) < th ? ry : dy];
  };
  const onDragMove = (dx: number, dy: number, scale: number) => {
    const [sx, sy] = snapDelta(dx, dy, scale);
    if (!dragBase.current) { dragBase.current = { pairs: conf.pairs.filter(([a, b]) => !dragSel.has(a) && !dragSel.has(b)) }; }
    const tp = pls.map((p, i) => (dragSel.has(i) ? { ...p, vertices: translate(p.vertices, sx, sy) } : p));
    const tb = boxes.map((b, i) => (dragSel.has(i) ? { x0: b.x0 + sx, x1: b.x1 + sx, y0: b.y0 + sy, y1: b.y1 + sy } : b));
    setDrag({ off: [sx, sy], pairs: overlapPairs(tp, tb, dragSel), out: outsideSet(tb, W) });
  };
  const onDragEnd = (moved: boolean) => {
    const d = drag; dragBase.current = null; setDrag(null);
    if (!moved || !d) return;
    if (Math.abs(d.off[0]) < 1e-9 && Math.abs(d.off[1]) < 1e-9) return;
    const next = items.map((it) => (sel.has(it.uid) && !it.locked ? { ...it, p: { ...it.p, vertices: translate(it.p.vertices, d.off[0], d.off[1]).map(([x, y]) => [Math.round(x * 1000) / 1000, Math.round(y * 1000) / 1000] as Pt) } } : it));
    commit({ items: next, removed: cur.removed });
  };
  // locked pieces are not moved: viewer shows only unlocked as moving
  const dragSel = useMemo(() => { const s = new Set<number>(); for (const i of selIdx) if (!items[i].locked) s.add(i); return s; }, [selIdx, items]);

  const select = (idx: number | null, additive: boolean) => {
    setMsg(null);
    if (idx === null) { setSel(new Set()); return; }
    const it = items[idx]; const group = whole ? items.filter((x) => x.p.set_id === it.p.set_id).map((x) => x.uid) : [it.uid];
    setSel((s) => { const n = additive ? new Set(s) : new Set<number>(); const on = group.every((u) => n.has(u)); for (const u of group) { if (additive && on) n.delete(u); else n.add(u); } return n; });
  };

  // --- operations ---
  const selItems = items.filter((i) => sel.has(i.uid));
  const canRotate = settings.mode !== "one_way" && selItems.some((i) => !i.locked);
  const rotFixed = (p: Placement) => settings.mode === "free" && settings.pieceRot[p.size + "|" + p.piece_id] !== undefined && settings.pieceRot[p.size + "|" + p.piece_id] !== "auto";
  const doRotate = () => {
    if (!canRotate) return; setMsg(null);
    const targets = selItems.filter((i) => !i.locked); let groups: Item[][];
    if (settings.mode === "per_set") { const sets = new Set(targets.map((t) => t.p.set_id)); groups = [...sets].map((s) => items.filter((i) => i.p.set_id === s)); if (groups.some((g) => g.some((i) => i.locked))) { setMsg("Bộ có chi tiết đã khóa nên không xoay được cả bộ."); return; } }
    else { groups = targets.map((t) => [t]); const fx = targets.filter((t) => rotFixed(t.p)); if (fx.length) { setMsg(`Chi tiết ${fx[0].p.piece_id} đã được đặt cố định ${settings.pieceRot[fx[0].p.size + "|" + fx[0].p.piece_id]}° trong cài đặt, không xoay được.`); groups = groups.filter((g) => !rotFixed(g[0].p)); if (!groups.length) return; } }
    const repl = new Map<number, Placement>();
    for (const g of groups) { const bb = g.map((i) => bbox(i.p.vertices)); const u = { x0: Math.min(...bb.map((b) => b.x0)), y0: Math.min(...bb.map((b) => b.y0)), x1: Math.max(...bb.map((b) => b.x1)), y1: Math.max(...bb.map((b) => b.y1)) }; const c = bboxCenter(u);
      for (const i of g) repl.set(i.uid, { ...i.p, vertices: rot180(i.p.vertices, c).map(([x, y]) => [Math.round(x * 1000) / 1000, Math.round(y * 1000) / 1000] as Pt), rotation: (i.p.rotation ?? 0) === 0 ? 180 : 0 }); }
    commit({ items: items.map((i) => (repl.has(i.uid) ? { ...i, p: repl.get(i.uid)! } : i)), removed: cur.removed });
  };
  const doLock = (lock: boolean) => { if (!selItems.length) return; commit({ items: items.map((i) => (sel.has(i.uid) ? { ...i, locked: lock } : i)), removed: cur.removed }); };
  const doDelete = () => {
    const del = selItems.filter((i) => !i.locked); if (!del.length) { if (selItems.length) setMsg("Chi tiết đã khóa, hãy mở khóa trước khi xóa."); return; } setMsg(null);
    const ids = new Set(del.map((d) => d.uid)); commit({ items: items.filter((i) => !ids.has(i.uid)), removed: [...cur.removed, ...del] }); setSel(new Set());
  };
  const restore = (uids: number[]) => {
    const back = cur.removed.filter((r) => uids.includes(r.uid)); if (!back.length) return;
    commit({ items: [...items, ...back], removed: cur.removed.filter((r) => !uids.includes(r.uid)) }); setSel(new Set(back.map((b) => b.uid)));
  };
  const revert = () => { if (!confirm("Khôi phục sơ đồ về kết quả gốc của thuật toán? Các chỉnh sửa hiện tại vẫn hoàn tác được bằng nút Hoàn tác.")) return; commit({ items: algo.placements.map((p) => ({ uid: uidNext.current++, p, locked: false })), removed: [] }); setSel(new Set()); setMsg(null); };
  const nudge = useCallback((dx: number, dy: number) => {
    if (!sel.size) return; commit({ items: items.map((i) => (sel.has(i.uid) && !i.locked ? { ...i, p: { ...i.p, vertices: translate(i.p.vertices, dx, dy) } } : i)), removed: cur.removed });
  }, [sel, items, cur.removed, commit]);

  const doRenest = async () => {
    const req = buildRequest("renest", { placements: pls.map((p) => ({ ...p, marker_id: marker.marker_id })), locked: [...lockedIdx], time_budget_s: 15 });
    if (!req) { setMsg("Chưa có dữ liệu hoặc giới hạn nhập chưa hợp lệ."); return; }
    setMsg(null); const st = await renest.start(req);
    if (!st) return;
    if (st.status !== "done" || !st.plans[0]) { setMsg(st.error || "Máy chủ không giác lại được."); return; }
    const res = st.plans[0].markers[0].placements; const oldLocked = items.filter((i) => i.locked).slice();
    const next: Item[] = res.map((p) => {
      const q: Placement = { ...p, marker_id: marker.marker_id };
      const k = oldLocked.findIndex((o) => o.p.set_id === p.set_id && o.p.piece_id === p.piece_id && o.p.vertices.length === p.vertices.length && o.p.vertices.every((v, j) => Math.abs(v[0] - p.vertices[j][0]) < 0.01 && Math.abs(v[1] - p.vertices[j][1]) < 0.01));
      const lk = k >= 0; if (lk) oldLocked.splice(k, 1);
      return { uid: uidNext.current++, p: q, locked: lk };
    });
    commit({ items: next, removed: [] }); setSel(new Set());
  };
  const save = () => {
    const np = withMarker(plan, markerIdx, pls.map((p) => ({ ...p })), input!);
    setEdit(plan.id, np); onClose(); void revalidate(np);
  };
  const cancel = () => { if (dirty && !confirm("Bỏ các chỉnh sửa chưa lưu?")) return; onClose(); };

  // keyboard
  const kb = useRef<(e: KeyboardEvent) => void>(() => {});
  kb.current = (e) => {
    const t = e.target as HTMLElement; if (t && /INPUT|TEXTAREA|SELECT/.test(t.tagName)) return;
    const mod = e.ctrlKey || e.metaKey;
    if (mod && e.key.toLowerCase() === "z") { e.preventDefault(); e.shiftKey ? redo() : undo(); }
    else if (mod && e.key.toLowerCase() === "y") { e.preventDefault(); redo(); }
    else if (mod && e.key.toLowerCase() === "a") { e.preventDefault(); setSel(new Set(items.map((i) => i.uid))); }
    else if (e.key === "Delete" || e.key === "Backspace") { e.preventDefault(); doDelete(); }
    else if (e.key === "Escape") { if (sel.size) setSel(new Set()); else cancel(); }
    else if (e.key.toLowerCase() === "r" && !mod) doRotate();
    else if (e.key.toLowerCase() === "l" && !mod) doLock(!selItems.every((i) => i.locked));
    else if (e.key.startsWith("Arrow")) { e.preventDefault(); const s = e.shiftKey ? 10 : 1; nudge(e.key === "ArrowLeft" ? -s : e.key === "ArrowRight" ? s : 0, e.key === "ArrowDown" ? -s : e.key === "ArrowUp" ? s : 0); }
  };
  useEffect(() => { const h = (e: KeyboardEvent) => kb.current(e); window.addEventListener("keydown", h); return () => window.removeEventListener("keydown", h); }, []);

  const removedGroups = useMemo(() => { const m = new Map<number, Item[]>(); for (const r of cur.removed) { const g = m.get(r.p.set_id) ?? []; g.push(r); m.set(r.p.set_id, g); } return [...m.entries()]; }, [cur.removed]);
  const vanished = useMemo(() => { const present = new Set(items.map((x) => x.p.set_id)); return removedGroups.filter(([sid]) => !present.has(sid)).map(([sid, g]) => ({ sid, size: g[0].p.size, uids: g.map((x) => x.uid) })); }, [removedGroups, items]);
  const blockReason = vanished.length ? `Bộ ${vanished.map((v) => `${v.sid} (cỡ ${v.size})`).join(", ")} đã bị xóa hết chi tiết, đơn hàng sẽ thiếu bộ. Hãy thêm lại.` : null;
  const one = selItems.length === 1 ? selItems[0] : null;
  const rs = renest.state;

  return createPortal(
    <div className="no-print fixed inset-0 z-50 flex flex-col bg-bg" role="dialog" aria-label="Chỉnh tay sơ đồ" data-testid="editor">
      <div className="flex items-center gap-3 border-b border-line bg-white px-4 py-2">
        <h2 className="text-[15px] font-semibold">Chỉnh tay: sơ đồ {marker.marker_id}</h2>
        <span className="text-[12.5px] text-muted">Phương án: {plan.name}</span>
        {dirty && <Badge kind="warn">Có thay đổi chưa lưu</Badge>}
        <div className="ml-auto flex gap-2">
          <button className="btn" onClick={cancel}><X size={14} />Đóng không lưu</button>
          <button className="btn btn-primary" onClick={save} disabled={!dirty || !!blockReason} title={blockReason ?? undefined} data-testid="save-edit"><Check size={14} />Lưu và kiểm tra lại</button>
        </div>
      </div>
      <div className="flex flex-wrap items-center gap-2 border-b border-line bg-white px-4 py-1.5">
        <div className="flex gap-1">
          <button className="btn btn-sm" onClick={undo} disabled={past.current.length === 0} title="Hoàn tác (Ctrl+Z)"><Undo2 size={14} />Hoàn tác</button>
          <button className="btn btn-sm" onClick={redo} disabled={future.current.length === 0} title="Làm lại (Ctrl+Shift+Z)"><Redo2 size={14} />Làm lại</button>
        </div>
        <div className="h-5 w-px bg-line" />
        <button className="btn btn-sm" onClick={doRotate} disabled={!canRotate} title={settings.mode === "one_way" ? "Chế độ Tất cả 1 chiều không cho xoay" : settings.mode === "per_set" ? "Xoay 180° cả bộ (R)" : "Xoay 180° (R)"} data-testid="rotate"><RotateCw size={14} />{settings.mode === "per_set" ? "Xoay 180° cả bộ" : "Xoay 180°"}</button>
        <button className="btn btn-sm" onClick={() => doLock(true)} disabled={!selItems.length || selItems.every((i) => i.locked)} data-testid="lock"><Lock size={14} />Khóa</button>
        <button className="btn btn-sm" onClick={() => doLock(false)} disabled={!selItems.some((i) => i.locked)}><Unlock size={14} />Mở khóa</button>
        <button className="btn btn-sm btn-danger" onClick={doDelete} disabled={!selItems.length} data-testid="delete"><Trash2 size={14} />Xóa chi tiết</button>
        <div className="h-5 w-px bg-line" />
        <label className="flex items-center gap-1 text-[12.5px]"><input type="checkbox" checked={whole} onChange={(e) => setWhole(e.target.checked)} />Chọn cả bộ</label>
        <label className="flex items-center gap-1 text-[12.5px]"><input type="checkbox" checked={snap} onChange={(e) => setSnap(e.target.checked)} />Bắt dính mép</label>
        <Seg size="sm" value={colorBy} options={[{ v: "size", label: "Màu theo cỡ" }, { v: "set", label: "Màu theo bộ" }]} onChange={setColorBy} />
        <button className={clsx("btn btn-sm", labels && "btn-on")} onClick={() => setLabels(!labels)}>Nhãn</button>
        <div className="ml-auto flex gap-1.5">
          <button className="btn btn-sm" onClick={revert} data-testid="revert">Về kết quả thuật toán</button>
          <button className="btn btn-sm btn-primary" onClick={doRenest} disabled={renest.busy || !!blockReason} title={blockReason ?? undefined} data-testid="renest">{renest.busy ? <Loader2 size={14} className="animate-spin" /> : <Sparkles size={14} />}Tự giác lại phần còn lại</button>
        </div>
      </div>
      {vanished.length > 0 && (
        <div className="border-b border-bad/40 bg-bad-soft px-4 py-1.5 text-[13px] text-bad" role="alert" data-testid="vanished-banner">
          <div className="flex flex-wrap items-center gap-2 font-semibold"><AlertTriangle size={14} />{blockReason}
            {vanished.map((v) => <button key={v.sid} className="btn btn-sm !border-bad/50 !text-bad" onClick={() => restore(v.uids)}><Plus size={12} />Thêm lại bộ {v.sid}</button>)}</div>
          <div className="mt-0.5 font-normal">Không lưu và không giác lại được cho đến khi đủ bộ, vì số bộ từng cỡ phải đúng đơn hàng.</div>
        </div>)}
      {missing.length > 0 && (
        <div className="border-b border-bad/40 bg-bad-soft px-4 py-1.5 text-[13px] text-bad" role="alert">
          <div className="flex items-center gap-1.5 font-semibold" data-testid="missing-banner"><AlertTriangle size={14} />Bộ còn thiếu chi tiết: {missing.length} bộ chưa đủ. Bấm "Thêm lại" ở danh sách bên phải, hoặc bấm "Tự giác lại phần còn lại" để phần mềm tự đặt chi tiết thiếu.</div>
        </div>)}
      <div className="flex min-h-0 flex-1">
        <div className="relative min-w-0 flex-1 p-2">
          {(msg || renest.error) && (
            <div className="absolute left-12 right-12 top-8 z-20 flex items-start justify-between gap-3 rounded border border-bad/50 bg-bad-soft px-3 py-1.5 text-[13px] text-bad shadow" role="alert" data-testid="editor-msg">
              <span>{msg || renest.error}</span><button className="shrink-0 underline" onClick={() => setMsg(null)}>Ẩn</button></div>)}
          <MarkerViewer className="h-full" placements={pls} W={W} length={Math.max(len, 1)} colorBy={colorBy} labels={labels} editable
            locked={lockedIdx} selected={dragSel.size && drag ? dragSel : selIdx} overlap={liveOverlap.overlap} outside={liveOverlap.outside}
            dragOffset={drag ? drag.off : null} onSelect={select} onDragMove={(dx, dy, s) => onDragMove(dx, dy, s)} onDragEnd={onDragEnd}
            canDrag={(i) => !items[i].locked} limitLength={plan.suggested.max_length} limitKind={plan.suggested_source.max_length} fitKey={plan.id + marker.marker_id} />
          {renest.busy && (
            <div className="absolute inset-2 flex items-center justify-center bg-white/60"><div className="card w-[360px] p-4 text-[13px] shadow-lg">
              <div className="mb-1 font-semibold">{rs?.phase || "Đang gửi yêu cầu..."}</div>
              <div className="h-1.5 w-full overflow-hidden rounded bg-line"><div className="h-full bg-accent transition-all" style={{ width: `${Math.round((rs?.progress || 0) * 100)}%` }} /></div>
              <button className="btn btn-sm mt-3" onClick={() => renest.stop()}>Dừng</button></div></div>)}
        </div>
        <aside className="scroll-thin w-[310px] shrink-0 space-y-3 overflow-auto border-l border-line bg-white p-3 text-[13px]">
          <div>
            <div className="h-sec mb-1">Trạng thái sơ đồ (tính tại máy)</div>
            <dl className="num grid grid-cols-2 gap-x-3 gap-y-0.5">
              <dt className="text-muted">Chiều dài</dt><dd className="text-right font-semibold">{fmt(len / 1000)} m</dd>
              <dt className="text-muted">Hiệu suất</dt><dd className="text-right font-semibold">{fmt(eff)}%</dd>
              <dt className="text-muted">Chi tiết</dt><dd className="text-right">{items.length}</dd>
              <dt className="text-muted">Chồng lấn</dt><dd className={clsx("text-right font-semibold", overlapCount ? "text-bad" : "text-good")}>{overlapCount ? `${overlapCount} chi tiết` : "Không"}</dd>
              <dt className="text-muted">Ngoài vải</dt><dd className={clsx("text-right font-semibold", outsideCount ? "text-bad" : "text-good")}>{outsideCount ? `${outsideCount} chi tiết` : "Không"}</dd>
              <dt className="text-muted">Đã khóa</dt><dd className="text-right">{lockedIdx.size}</dd>
            </dl>
          </div>
          <div data-testid="delta">
            <div className="h-sec mb-1">So với kết quả thuật toán</div>
            {missing.length > 0 ? <div className="text-[12.5px] text-muted">Chưa so sánh được vì còn thiếu chi tiết (sơ đồ ngắn hơn chỉ do thiếu rập). Hãy thêm lại hoặc bấm giác lại.</div> : <>
            <dl className="num grid grid-cols-2 gap-x-3 gap-y-0.5">
              <dt className="text-muted">Dài thuật toán</dt><dd className="text-right">{fmt(algo.length_mm / 1000, 3)} m</dd>
              <dt className="text-muted">Chênh chiều dài</dt><dd className={clsx("text-right font-semibold", dLen > 0.5 ? "text-bad" : dLen < -0.5 ? "text-good" : "")}>{sgn(dLen, 1)} mm</dd>
              <dt className="text-muted">Chênh hiệu suất</dt><dd className={clsx("text-right font-semibold", dEff < -0.005 ? "text-bad" : dEff > 0.005 ? "text-good" : "")}>{sgn(dEff, 2)} điểm %</dd>
              <dt className="text-muted">Vải toàn đơn ({layers} lớp)</dt><dd className={clsx("text-right font-semibold", dFab > 0.0005 ? "text-bad" : dFab < -0.0005 ? "text-good" : "")} data-testid="delta-fabric">{dFab > 0.0005 ? "+" : ""}{fmt(dFab, 3)} m</dd>
            </dl>
            <div className="mt-0.5 text-[11.5px] text-muted">{dFab > 0.0005 ? "Chỉnh tay đang tốn thêm vải." : dFab < -0.0005 ? "Chỉnh tay đang tiết kiệm vải." : "Bằng kết quả thuật toán."}</div></>}
          </div>
          <div data-testid="missing-list">
            <div className="h-sec mb-1">Kiểm tra đủ bộ</div>
            {missing.length === 0 ? <div className="flex items-center gap-1 text-good"><Check size={14} />Mọi bộ đều đủ chi tiết.</div> : (
              <ul className="space-y-1.5">
                {missing.map((s) => (
                  <li key={s.set_id} className="rounded border border-bad/40 bg-bad-soft p-1.5 text-bad">
                    <b>Bộ {s.set_id} (cỡ {s.size})</b> còn thiếu: {s.missing.map((m) => `${m.piece_id} (${m.need - m.have})`).join(", ")}
                    {s.extra.length > 0 && <div>Thừa: {s.extra.map((m) => m.piece_id).join(", ")}</div>}
                    <div className="mt-1 flex flex-wrap gap-1">{cur.removed.filter((r) => r.p.set_id === s.set_id).map((r) => <button key={r.uid} className="btn btn-sm !border-bad/50 !text-bad" onClick={() => restore([r.uid])}><Plus size={12} />{r.p.piece_id}</button>)}</div>
                  </li>))}
              </ul>)}
          </div>
          {removedGroups.length > 0 && (
            <div>
              <div className="h-sec mb-1">Chi tiết đã xóa</div>
              <ul className="space-y-1">{removedGroups.map(([sid, g]) => (
                <li key={sid} className="flex items-center justify-between gap-2 rounded border border-line p-1.5"><span>Bộ {sid}: {g.map((x) => x.p.piece_id).join(", ")}</span>
                  <button className="btn btn-sm shrink-0" onClick={() => restore(g.map((x) => x.uid))} data-testid="restore"><Plus size={12} />Thêm lại</button></li>))}</ul>
            </div>)}
          <div>
            <div className="h-sec mb-1">Đang chọn</div>
            {selItems.length === 0 ? <div className="text-muted">Bấm vào chi tiết để chọn. Shift + bấm để chọn thêm. Kéo để di chuyển.</div> : one ? (
              <div>{one.p.piece_id} <span className="text-muted">cỡ {one.p.size}, bộ {one.p.set_id}, góc {one.p.rotation ?? 0}°</span> {one.locked && <Badge kind="neutral">đã khóa</Badge>}</div>
            ) : <div>{selItems.length} chi tiết</div>}
          </div>
          <div className="rounded border border-line bg-surface2 p-2 text-[12px] text-muted">
            Phím tắt: Ctrl+A chọn tất cả, R xoay 180°, L khóa/mở khóa, Delete xóa, mũi tên di chuyển 1 mm (Shift: 10 mm), Ctrl+Z hoàn tác, Alt + kéo hoặc chuột giữa để kéo hình. Chồng lấn/ngoài vải được tô đỏ ngay khi kéo.
          </div>
        </aside>
      </div>
    </div>,
    document.body
  );
}
