import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { AlertTriangle, Check, PanelRight, X, Plus } from "lucide-react";
import { createPortal } from "react-dom";
import { useApp } from "../store";
import { useGrow } from "./grow";
import type { Placement, Plan, Pt } from "../types";
import {
  bbox,
  bboxCenter,
  conflictsFromPairs,
  outsideSet,
  overlapPairs,
  rot180,
  translate,
  type BBox,
} from "../geometry";
import { markerLength, setStatus, withMarker } from "../metrics";
import { area } from "../geometry";
import { MarkerViewer } from "./MarkerViewer";
import { AnimatedNumber, Badge, Modal, useToast } from "./ui";
import { dbApi } from "../dbApi";
import { useJob } from "../jobs";
import { noDot } from "../errors";
import { maxOf, minOf } from "../safe";
import type { Item, Snap } from "./editor/types";
import { snapDelta as snapDeltaFor } from "./editor/snap";
import { EditorToolbar } from "./editor/EditorToolbar";
import { EditorSide } from "./editor/EditorSide";

export function EditorModal({
  plan,
  markerIdx,
  onClose: onCloseNow,
}: {
  plan: Plan;
  markerIdx: number;
  onClose: () => void;
}) {
  const grow = useGrow<HTMLDivElement>();
  const onClose = () => grow.close(onCloseNow);
  const { input, settings, buildRequest, setEdit, revalidate, originals } = useApp();
  const marker = plan.markers[markerIdx];
  const algo = originals.find((p) => p.id === plan.id)?.markers.find((m) => m.marker_id === marker.marker_id) ?? marker; // the algorithm's own result, before any manual edit
  const initial = useRef<Snap>({
    items: marker.placements.map((p, i) => ({ uid: i, p, locked: false })),
    removed: [],
  });
  const [cur, setCur] = useState<Snap>(initial.current);
  const hist = useRef<{ snap: Snap; label: string }[]>([{ snap: initial.current, label: "Kết quả ban đầu" }]);
  const [hi, setHi] = useState(0);
  const hiRef = useRef(0);
  hiRef.current = hi;
  const [glide, setGlide] = useState(false);
  const glideT = useRef(0);
  const [help, setHelp] = useState(false);
  const [panel, setPanel] = useState(false);
  const [guides, setGuides] = useState<{ x?: number; y?: number }[]>([]);
  const withGlide = () => {
    setGlide(true);
    window.clearTimeout(glideT.current);
    glideT.current = window.setTimeout(() => setGlide(false), 1200);
  };
  const [sel, setSel] = useState<Set<number>>(new Set());
  const [colorBy, setColorBy] = useState<"size" | "set">("size");
  const [labels, setLabels] = useState(true);
  const [whole, setWhole] = useState(settings.mode === "per_set");
  const [snap, setSnap] = useState(true);
  const [drag, setDrag] = useState<{
    off: [number, number];
    pairs: [number, number][];
    out: Set<number>;
  } | null>(null);
  const dragBase = useRef<{ pairs: [number, number][] } | null>(null);
  const toast = useToast();
  const [vName, setVName] = useState("");
  const [vNote, setVNote] = useState("");
  const { planJob } = useApp();
  const renest = useJob();
  const [msg, setMsg] = useState<string | null>(null);
  const uidNext = useRef(marker.placements.length + 1000);
  const dirty = hi > 0;

  const W = input!.W;
  const items = cur.items;
  const pls = useMemo(() => items.map((i) => i.p), [items]);
  const boxes = useMemo<BBox[]>(() => pls.map((p) => bbox(p.vertices)), [pls]);
  const uidIdx = useMemo(() => {
    const m = new Map<number, number>();
    items.forEach((it, i) => m.set(it.uid, i));
    return m;
  }, [items]);
  const conf = useMemo(() => conflictsFromPairs(overlapPairs(pls, boxes), outsideSet(boxes, W)), [pls, boxes, W]);
  const status = useMemo(() => setStatus(pls, input!), [pls, input]);
  const missing = status.filter((s) => !s.complete);

  const selIdx = useMemo(() => {
    const s = new Set<number>();
    for (const u of sel) {
      const i = uidIdx.get(u);
      if (i !== undefined) s.add(i);
    }
    return s;
  }, [sel, uidIdx]);
  const lockedIdx = useMemo(() => {
    const s = new Set<number>();
    items.forEach((it, i) => {
      if (it.locked) s.add(i);
    });
    return s;
  }, [items]);

  const commit = useCallback((next: Snap, label = "Chỉnh sửa") => {
    hist.current = [...hist.current.slice(0, hiRef.current + 1), { snap: next, label }];
    setHi(hist.current.length - 1);
    setCur(next);
  }, []);
  const goto = (i: number) => {
    if (i < 0 || i >= hist.current.length || i === hiRef.current) return;
    withGlide();
    setHi(i);
    setCur(hist.current[i].snap);
    setSel(new Set());
  };
  const undo = () => goto(hiRef.current - 1);
  const redo = () => goto(hiRef.current + 1);

  const liveOverlap = drag ? conflictsFromPairs([...(dragBase.current?.pairs ?? []), ...drag.pairs], drag.out) : conf;
  const overlapCount = liveOverlap.overlap.size,
    outsideCount = liveOverlap.outside.size;

  // live metrics
  const len = markerLength(pls);
  const areaSum = useMemo(() => pls.reduce((s, p) => s + area(p.vertices), 0), [pls]);
  const eff = len > 0 ? (areaSum / (len * W)) * 100 : 0;
  const layers = marker.spreads.reduce((a, b) => a + b, 0);
  const dLen = len - algo.length_mm;
  const dEff = eff - algo.efficiency;
  const dFab = (dLen * layers) / 1000;

  // --- drag ---
  const snapDelta = (dx: number, dy: number, scale: number) => snapDeltaFor(boxes, dragSel, W, snap, dx, dy, scale);
  const onDragMove = (dx: number, dy: number, scale: number) => {
    const {
      d: [sx, sy],
      g,
    } = snapDelta(dx, dy, scale);
    setGuides(g);
    if (!dragBase.current) {
      dragBase.current = {
        pairs: conf.pairs.filter(([a, b]) => !dragSel.has(a) && !dragSel.has(b)),
      };
    }
    const tp = pls.map((p, i) => (dragSel.has(i) ? { ...p, vertices: translate(p.vertices, sx, sy) } : p));
    const tb = boxes.map((b, i) =>
      dragSel.has(i) ? { x0: b.x0 + sx, x1: b.x1 + sx, y0: b.y0 + sy, y1: b.y1 + sy } : b,
    );
    setDrag({
      off: [sx, sy],
      pairs: overlapPairs(tp, tb, dragSel),
      out: outsideSet(tb, W),
    });
  };
  const onDragEnd = (moved: boolean) => {
    const d = drag;
    dragBase.current = null;
    setDrag(null);
    setGuides([]);
    if (!moved || !d) return;
    if (Math.abs(d.off[0]) < 1e-9 && Math.abs(d.off[1]) < 1e-9) return;
    const next = items.map((it) =>
      sel.has(it.uid) && !it.locked
        ? {
            ...it,
            p: {
              ...it.p,
              vertices: translate(it.p.vertices, d.off[0], d.off[1]).map(
                ([x, y]) => [Math.round(x * 1000) / 1000, Math.round(y * 1000) / 1000] as Pt,
              ),
            },
          }
        : it,
    );
    commit({ items: next, removed: cur.removed }, "Kéo chi tiết");
  };
  // locked pieces are not moved: viewer shows only unlocked as moving
  const dragSel = useMemo(() => {
    const s = new Set<number>();
    for (const i of selIdx) if (!items[i].locked) s.add(i);
    return s;
  }, [selIdx, items]);

  const select = (idx: number | null, additive: boolean) => {
    setMsg(null);
    if (idx === null) {
      setSel(new Set());
      return;
    }
    const it = items[idx];
    const group = whole ? items.filter((x) => x.p.set_id === it.p.set_id).map((x) => x.uid) : [it.uid];
    setSel((s) => {
      const n = additive ? new Set(s) : new Set<number>();
      const on = group.every((u) => n.has(u));
      for (const u of group) {
        if (additive && on) n.delete(u);
        else n.add(u);
      }
      return n;
    });
  };

  /** Turning "Chọn cả bộ" on also widens what is already selected: a click on a selected piece does not select it again. */
  const toggleWhole = (on: boolean) => {
    setWhole(on);
    if (!on || !sel.size) return;
    const sets = new Set(items.filter((x) => sel.has(x.uid)).map((x) => x.p.set_id));
    setSel(new Set(items.filter((x) => sets.has(x.p.set_id)).map((x) => x.uid)));
  };

  // --- operations ---
  const selItems = items.filter((i) => sel.has(i.uid));
  const canRotate = settings.mode !== "one_way" && selItems.some((i) => !i.locked);
  const rotFixed = (p: Placement) =>
    settings.mode === "free" &&
    settings.pieceRot[p.size + "|" + p.piece_id] !== undefined &&
    settings.pieceRot[p.size + "|" + p.piece_id] !== "auto";
  const doRotate = () => {
    if (!canRotate) {
      // the button stays clickable and says why nothing turns
      setMsg(
        settings.mode === "one_way"
          ? "Chế độ “Tất cả 1 chiều” giữ mọi chi tiết cùng một hướng nên không xoay được. Muốn xoay, hãy đổi Chiều hướng giác sang “Tự do” hoặc “Mỗi bộ 1 chiều” rồi tính lại."
          : selItems.length
            ? "Chi tiết đang chọn đã khóa. Bấm L để mở khóa rồi xoay."
            : "Hãy bấm chọn một chi tiết trước, rồi bấm Xoay 180°.",
      );
      return;
    }
    setMsg(null);
    const targets = selItems.filter((i) => !i.locked);
    let groups: Item[][];
    if (settings.mode === "per_set") {
      const sets = new Set(targets.map((t) => t.p.set_id));
      groups = [...sets].map((s) => items.filter((i) => i.p.set_id === s));
      if (groups.some((g) => g.some((i) => i.locked))) {
        setMsg("Bộ có chi tiết đã khóa nên không xoay được cả bộ.");
        return;
      }
      // every piece of the set turns about its own centre: they are spread over the marker, one common centre would throw them across it
      const n = groups.flat().length;
      groups = groups.flat().map((i) => [i]);
      setMsg(
        `Chế độ “Mỗi bộ 1 chiều”: ${n} chi tiết của bộ cùng xoay tại chỗ. Nếu có chỗ chồng nhau, bấm “Tự giác lại phần còn lại”.`,
      );
    } else {
      groups = targets.map((t) => [t]);
      const fx = targets.filter((t) => rotFixed(t.p));
      if (fx.length) {
        setMsg(
          `Chi tiết ${fx[0].p.piece_id} đã được đặt cố định ${settings.pieceRot[fx[0].p.size + "|" + fx[0].p.piece_id]}° trong cài đặt, không xoay được.`,
        );
        groups = groups.filter((g) => !rotFixed(g[0].p));
        if (!groups.length) return;
      }
    }
    const repl = new Map<number, Placement>();
    for (const g of groups) {
      const bb = g.map((i) => bbox(i.p.vertices));
      const u = {
        x0: minOf(bb.map((b) => b.x0)),
        y0: minOf(bb.map((b) => b.y0)),
        x1: maxOf(bb.map((b) => b.x1)),
        y1: maxOf(bb.map((b) => b.y1)),
      };
      const c = bboxCenter(u);
      for (const i of g)
        repl.set(i.uid, {
          ...i.p,
          vertices: rot180(i.p.vertices, c).map(
            ([x, y]) => [Math.round(x * 1000) / 1000, Math.round(y * 1000) / 1000] as Pt,
          ),
          rotation: (i.p.rotation ?? 0) === 0 ? 180 : 0,
        });
    }
    commit(
      {
        items: items.map((i) => (repl.has(i.uid) ? { ...i, p: repl.get(i.uid)! } : i)),
        removed: cur.removed,
      },
      "Xoay 180°",
    );
  };
  const doLock = (lock: boolean) => {
    if (!selItems.length) return;
    commit(
      {
        items: items.map((i) => (sel.has(i.uid) ? { ...i, locked: lock } : i)),
        removed: cur.removed,
      },
      lock ? `Khóa ${selItems.length} chi tiết` : `Mở khóa ${selItems.length} chi tiết`,
    );
  };
  const doDelete = () => {
    const del = selItems.filter((i) => !i.locked);
    if (!del.length) {
      if (selItems.length) setMsg("Chi tiết đã khóa, hãy mở khóa trước khi xóa.");
      return;
    }
    setMsg(null);
    const ids = new Set(del.map((d) => d.uid));
    commit(
      {
        items: items.filter((i) => !ids.has(i.uid)),
        removed: [...cur.removed, ...del],
      },
      `Xóa ${del.length} chi tiết`,
    );
    setSel(new Set());
  };
  const restore = (uids: number[]) => {
    const back = cur.removed.filter((r) => uids.includes(r.uid));
    if (!back.length) return;
    withGlide();
    commit(
      {
        items: [...items, ...back],
        removed: cur.removed.filter((r) => !uids.includes(r.uid)),
      },
      `Thêm lại ${back.length} chi tiết`,
    );
    setSel(new Set(back.map((b) => b.uid)));
  };
  const revert = () => {
    if (
      !confirm(
        "Khôi phục sơ đồ về kết quả gốc của thuật toán? Các chỉnh sửa hiện tại vẫn hoàn tác được bằng nút Hoàn tác.",
      )
    )
      return;
    withGlide();
    commit(
      {
        items: algo.placements.map((p) => ({
          uid: uidNext.current++,
          p,
          locked: false,
        })),
        removed: [],
      },
      "Về kết quả thuật toán",
    );
    setSel(new Set());
    setMsg(null);
  };
  const nudge = useCallback(
    (dx: number, dy: number) => {
      if (!sel.size) return;
      commit(
        {
          items: items.map((i) =>
            sel.has(i.uid) && !i.locked
              ? {
                  ...i,
                  p: { ...i.p, vertices: translate(i.p.vertices, dx, dy) },
                }
              : i,
          ),
          removed: cur.removed,
        },
        "Dịch chuyển bằng phím",
      );
    },
    [sel, items, cur.removed, commit],
  );

  const doRenest = async () => {
    const req = buildRequest("renest", {
      placements: pls.map((p) => ({ ...p, marker_id: marker.marker_id })),
      locked: [...lockedIdx],
      time_budget_s: 15,
    });
    if (!req) {
      setMsg("Chưa có dữ liệu hoặc giới hạn nhập chưa hợp lệ.");
      return;
    }
    setMsg(null);
    const st = await renest.start(req);
    if (!st) return;
    if (st.status !== "done" || !st.plans[0]) {
      setMsg(st.error || "Máy chủ không giác lại được.");
      return;
    }
    const res = st.plans[0].markers[0].placements;
    const oldLocked = items.filter((i) => i.locked).slice();
    const next: Item[] = res.map((p) => {
      const q: Placement = { ...p, marker_id: marker.marker_id };
      const k = oldLocked.findIndex(
        (o) =>
          o.p.set_id === p.set_id &&
          o.p.piece_id === p.piece_id &&
          o.p.vertices.length === p.vertices.length &&
          o.p.vertices.every(
            (v, j) => Math.abs(v[0] - p.vertices[j][0]) < 0.01 && Math.abs(v[1] - p.vertices[j][1]) < 0.01,
          ),
      );
      const lk = k >= 0;
      if (lk) oldLocked.splice(k, 1);
      return { uid: uidNext.current++, p: q, locked: lk };
    });
    withGlide();
    commit({ items: next, removed: [] }, "Giác lại phần còn lại");
    setSel(new Set());
  };
  const save = () => {
    const np = withMarker(
      plan,
      markerIdx,
      pls.map((p) => ({ ...p })),
      input!,
    );
    setEdit(plan.id, np);
    onClose();
    void revalidate(np);
    // also keep it on the server as a version of this plan (the server validates it on its own); the local edit stays either way
    const jobId = planJob.state?.status === "done" ? planJob.state.job_id : null;
    if (jobId) {
      dbApi
        .saveVersion(jobId, plan.id, {
          markers: [
            {
              marker_id: marker.marker_id,
              placements: pls.map((p) => ({
                ...p,
                marker_id: marker.marker_id,
              })),
            },
          ],
          name: vName.trim() || undefined,
          note: vNote.trim() || undefined,
        })
        .then((v) => {
          window.dispatchEvent(new CustomEvent("versions:changed"));
          toast(
            v.validation.ok
              ? `Đã lưu bản ${v.id}, máy chủ kiểm tra: hợp lệ.`
              : `Đã lưu bản ${v.id} nhưng máy chủ báo ${v.validation.errors.length} lỗi, bản này chưa hợp lệ.`,
            v.validation.ok ? "good" : "bad",
          );
        })
        .catch((e) =>
          toast(
            "Chưa lưu được lên máy chủ: " + noDot((e as Error).message) + ". Bản chỉnh vẫn còn trong trình duyệt.",
            "bad",
          ),
        );
    }
  };
  const cancel = () => {
    if (dirty && !confirm("Bỏ các chỉnh sửa chưa lưu?")) return;
    onClose();
  };

  // keyboard
  const kb = useRef<(e: KeyboardEvent) => void>(() => {});
  kb.current = (e) => {
    const t = e.target as HTMLElement;
    if (t && /INPUT|TEXTAREA|SELECT/.test(t.tagName)) return;
    const mod = e.ctrlKey || e.metaKey;
    if (mod && e.key.toLowerCase() === "z") {
      e.preventDefault();
      e.shiftKey ? redo() : undo();
    } else if (mod && e.key.toLowerCase() === "y") {
      e.preventDefault();
      redo();
    } else if (mod && e.key.toLowerCase() === "a") {
      e.preventDefault();
      setSel(new Set(items.map((i) => i.uid)));
    } else if (e.key === "Delete" || e.key === "Backspace") {
      e.preventDefault();
      doDelete();
    } else if (e.key === "?") {
      e.preventDefault();
      setHelp((h) => !h);
    } else if (e.key === "Escape") {
      if (help) setHelp(false);
      else if (sel.size) setSel(new Set());
      else cancel();
    } else if (e.key.toLowerCase() === "r" && !mod) doRotate();
    else if (e.key.toLowerCase() === "l" && !mod) doLock(!selItems.every((i) => i.locked));
    else if (e.key.startsWith("Arrow")) {
      e.preventDefault();
      const s = e.shiftKey ? 10 : 1;
      nudge(
        e.key === "ArrowLeft" ? -s : e.key === "ArrowRight" ? s : 0,
        e.key === "ArrowDown" ? -s : e.key === "ArrowUp" ? s : 0,
      );
    }
  };
  useEffect(() => {
    const h = (e: KeyboardEvent) => kb.current(e);
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, []);
  useEffect(() => {
    if (!dirty) return;
    const h = (e: BeforeUnloadEvent) => {
      e.preventDefault();
      e.returnValue = "";
    };
    window.addEventListener("beforeunload", h);
    return () => window.removeEventListener("beforeunload", h);
  }, [dirty]);

  const removedGroups = useMemo(() => {
    const m = new Map<number, Item[]>();
    for (const r of cur.removed) {
      const g = m.get(r.p.set_id) ?? [];
      g.push(r);
      m.set(r.p.set_id, g);
    }
    return [...m.entries()];
  }, [cur.removed]);
  const vanished = useMemo(() => {
    const present = new Set(items.map((x) => x.p.set_id));
    return removedGroups
      .filter(([sid]) => !present.has(sid))
      .map(([sid, g]) => ({
        sid,
        size: g[0].p.size,
        uids: g.map((x) => x.uid),
      }));
  }, [removedGroups, items]);
  // savings are claimed only for a layout that is valid and complete: nothing outside or overlapping, every set whole, no set gone
  const problems = [
    items.length === 0 && "đã xóa hết chi tiết",
    vanished.length > 0 && items.length > 0 && "có bộ bị xóa hết chi tiết",
    missing.length > 0 && "có bộ chưa đủ chi tiết",
    overlapCount > 0 && "có chi tiết chồng lên nhau",
    outsideCount > 0 && "có chi tiết nằm ngoài vải",
  ].filter(Boolean) as string[];
  const valid = problems.length === 0;
  const blockReason = vanished.length
    ? `Bộ ${vanished.map((v) => `${v.sid} (cỡ ${v.size})`).join(", ")} đã bị xóa hết chi tiết, đơn hàng sẽ thiếu bộ. Hãy thêm lại.`
    : null;
  // an invalid layout is never saved: it would replace a valid plan. Nesting the rest again stays possible, it is the way out.
  const saveBlock = blockReason ?? (valid ? null : `Chưa lưu được: ${problems.join(", ")}.`);
  const one = selItems.length === 1 ? selItems[0] : null;
  const rs = renest.state;

  return createPortal(
    <div
      ref={grow.ref}
      className="no-print fixed inset-0 z-50 flex flex-col bg-bg"
      role="dialog"
      aria-label="Chỉnh tay sơ đồ"
      data-testid="editor"
    >
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 border-b border-line bg-white px-3 py-2 sm:px-4">
        <h2 className="whitespace-nowrap text-[15px] font-semibold">Chỉnh tay: sơ đồ {marker.marker_id}</h2>
        <span className="hidden text-[12.5px] text-muted sm:inline">Phương án: {plan.name}</span>
        {dirty && (
          <Badge kind={saveBlock ? "bad" : "warn"}>
            <span data-testid="edit-state">
              {saveBlock && !vanished.length ? saveBlock : "Có thay đổi chưa lưu"}
            </span>
          </Badge>
        )}
        {dirty && valid && Math.abs(dFab) > 0.0005 && (
          <Badge kind={dFab < 0 ? "good" : "bad"}>
            <span data-testid="saved-chip">
              {dFab < 0 ? "Tiết kiệm " : "Tốn thêm "}
              <AnimatedNumber value={Math.abs(dFab) * 100} decimals={0} duration={500} /> cm vải cả đơn
            </span>
          </Badge>
        )}
        <div className="ml-auto flex gap-2">
          <button className="btn whitespace-nowrap lg:hidden" onClick={() => setPanel(true)}>
            <PanelRight size={14} />
            Thông tin
          </button>
          <button className="btn whitespace-nowrap" onClick={cancel} aria-label="Đóng không lưu">
            <X size={14} />
            <span className="hidden sm:inline">Đóng không lưu</span>
          </button>
          <button
            className="btn btn-primary whitespace-nowrap"
            onClick={save}
            disabled={!dirty || !!saveBlock}
            title={saveBlock ?? undefined}
            data-testid="save-edit"
          >
            <Check size={14} />
            Lưu<span className="hidden sm:inline"> và kiểm tra lại</span>
          </button>
        </div>
      </div>
      <EditorToolbar
        canUndo={hi > 0}
        canRedo={hi < hist.current.length - 1}
        undo={undo}
        redo={redo}
        canRotate={canRotate}
        rotateLabel={settings.mode === "per_set" ? "Xoay 180° cả bộ" : "Xoay 180°"}
        rotateTitle={
          settings.mode === "one_way"
            ? "Chế độ Tất cả 1 chiều không cho xoay"
            : settings.mode === "per_set"
              ? "Xoay 180° cả bộ (R)"
              : "Xoay 180° (R)"
        }
        doRotate={doRotate}
        hasSel={selItems.length > 0}
        canLock={selItems.length > 0 && !selItems.every((i) => i.locked)}
        canUnlock={selItems.some((i) => i.locked)}
        doLock={doLock}
        doDelete={doDelete}
        whole={whole}
        setWhole={toggleWhole}
        snap={snap}
        setSnap={setSnap}
        colorBy={colorBy}
        setColorBy={setColorBy}
        labels={labels}
        setLabels={setLabels}
        openHelp={() => setHelp(true)}
        revert={revert}
        doRenest={doRenest}
        renestBusy={renest.busy}
        blockReason={blockReason}
      />
      {vanished.length > 0 && (
        <div
          className="border-b border-bad/40 bg-bad-soft px-4 py-1.5 text-[13px] text-bad"
          role="alert"
          data-testid="vanished-banner"
        >
          <div className="flex flex-wrap items-center gap-2 font-semibold">
            <AlertTriangle size={14} />
            {blockReason}
            {vanished.map((v) => (
              <button key={v.sid} className="btn btn-sm !border-bad/50 !text-bad" onClick={() => restore(v.uids)}>
                <Plus size={12} />
                Thêm lại bộ {v.sid}
              </button>
            ))}
          </div>
          <div className="mt-0.5 font-normal">
            Không lưu và không giác lại được cho đến khi đủ bộ, vì số bộ từng cỡ phải đúng đơn hàng.
          </div>
        </div>
      )}
      {missing.length > 0 && (
        <div className="border-b border-bad/40 bg-bad-soft px-4 py-1.5 text-[13px] text-bad" role="alert">
          <div className="flex items-center gap-1.5 font-semibold" data-testid="missing-banner">
            <AlertTriangle size={14} />
            Bộ còn thiếu chi tiết: {missing.length} bộ chưa đủ. Bấm "Thêm lại" ở danh sách bên phải, hoặc bấm "Tự giác
            lại phần còn lại" để phần mềm tự đặt chi tiết thiếu.
          </div>
        </div>
      )}
      <div className="flex min-h-0 flex-1 flex-col lg:flex-row">
        <div className="relative min-h-[260px] min-w-0 flex-1 p-2">
          {(msg || renest.error) && (
            <div
              className="absolute left-12 right-12 top-8 z-20 flex items-start justify-between gap-3 rounded border border-bad/50 bg-bad-soft px-3 py-1.5 text-[13px] text-bad shadow"
              role="alert"
              data-testid="editor-msg"
            >
              <span>{msg || renest.error}</span>
              <button className="shrink-0 underline" onClick={() => setMsg(null)}>
                Ẩn
              </button>
            </div>
          )}
          <MarkerViewer
            className="h-full"
            fillHeight={3.5}
            placements={pls}
            W={W}
            length={Math.max(len, 1)}
            colorBy={colorBy}
            labels={labels}
            editable
            locked={lockedIdx}
            selected={dragSel.size && drag ? dragSel : selIdx}
            overlap={liveOverlap.overlap}
            outside={liveOverlap.outside}
            dragOffset={drag ? drag.off : null}
            overlapPairs={liveOverlap.pairs}
            guides={guides}
            animateChanges={glide}
            onSelect={select}
            onDragMove={(dx, dy, s) => onDragMove(dx, dy, s)}
            onDragEnd={onDragEnd}
            canDrag={(i) => !items[i].locked}
            limitLength={plan.suggested.max_length}
            limitKind={plan.suggested_source.max_length}
            fitKey={plan.id + marker.marker_id}
          />
          {renest.busy && (
            <div className="absolute inset-2 flex items-center justify-center bg-white/60">
              <div className="card w-[360px] max-w-[90%] p-4 text-[13px] shadow-lg">
                <div className="mb-1 font-semibold">{rs?.phase || "Đang gửi yêu cầu..."}</div>
                <div className="h-1.5 w-full overflow-hidden rounded bg-line">
                  <div
                    className="h-full bg-accent transition-all"
                    style={{
                      width: `${Math.round((rs?.progress || 0) * 100)}%`,
                    }}
                  />
                </div>
                <button className="btn btn-sm mt-3" onClick={() => renest.stop()}>
                  Dừng
                </button>
              </div>
            </div>
          )}
        </div>
        <EditorSide
          open={panel}
          onClose={() => setPanel(false)}
          selItems={selItems}
          one={one}
          len={len}
          eff={eff}
          itemCount={items.length}
          overlapCount={overlapCount}
          outsideCount={outsideCount}
          lockedCount={lockedIdx.size}
          valid={valid}
          problems={problems}
          algoLen={algo.length_mm}
          dLen={dLen}
          dEff={dEff}
          dFab={dFab}
          layers={layers}
          vanishedCount={vanished.length}
          missing={missing}
          removed={cur.removed}
          removedGroups={removedGroups}
          restore={restore}
          vName={vName}
          setVName={setVName}
          vNote={vNote}
          setVNote={setVNote}
          history={hist.current}
          hi={hi}
          goto={goto}
        />
      </div>
      {help && (
        <Modal
          title="Phím tắt khi chỉnh tay"
          onClose={() => setHelp(false)}
          footer={
            <button className="btn btn-primary" onClick={() => setHelp(false)}>
              Đã rõ
            </button>
          }
        >
          <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1.5 text-[13.5px]">
            {(
              [
                ["Bấm", "Chọn một chi tiết (Shift hoặc Ctrl để chọn thêm)"],
                ["Kéo", "Di chuyển chi tiết đang chọn; vạch hồng là mép đang dính"],
                ["Ctrl + A", "Chọn tất cả"],
                ["R", "Xoay 180°"],
                ["L", "Khóa hoặc mở khóa"],
                ["Delete", "Xóa chi tiết"],
                ["Mũi tên", "Dịch 1 mm (giữ Shift: 10 mm)"],
                ["Ctrl + Z", "Hoàn tác"],
                ["Ctrl + Shift + Z", "Làm lại"],
                ["Alt + kéo hoặc chuột giữa", "Kéo hình"],
                ["+ / -  /  0  /  F", "Phóng to, thu nhỏ, vừa khung, toàn màn hình"],
                ["Esc", "Bỏ chọn, rồi đóng"],
                ["?", "Mở bảng này"],
              ] as [string, string][]
            ).map(([k, v]) => (
              <div key={k} className="contents">
                <dt className="font-mono text-[12.5px] font-semibold">{k}</dt>
                <dd className="text-muted">{v}</dd>
              </div>
            ))}
          </dl>
        </Modal>
      )}
    </div>,
    document.body,
  );
}

export default EditorModal;
