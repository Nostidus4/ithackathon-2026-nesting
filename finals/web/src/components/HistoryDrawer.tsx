import { ApiError } from "../errors";
import { useCallback, useEffect, useRef, useState } from "react";
import { ArrowLeft, Check, ChevronRight, FolderOpen, GitCompare, History, Pencil, RotateCcw, Trash2, Upload, X, Share2, AlertTriangle } from "lucide-react";
import clsx from "clsx";
import { useApp } from "../store";
import { api } from "../api";
import { dbApi, fmtBytes, fmtDate, KIND_VN, MODE_VN, type CompareRow, type JobRow, type Me, type OrderDetail, type OrderRow } from "../dbApi";
import type { Settings } from "../types";
import { Badge, Button, Drawer, EmptyState, Skeleton, fmt, useToast } from "./ui";
import ShareControl from "./ShareControl";
import { maxOf } from "../safe";

type View = { v: "list" } | { v: "order"; id: number } | { v: "compare"; id: number };
const UNDO_MS = 6000;

/** Message for a delete that failed. "Already gone" (deleted in another tab, or by "Xóa dữ liệu của tôi") is not an error worth a status line. */
const delMsg = (e: unknown) => (e instanceof ApiError && e.status === 404 ? "Mục này đã được xóa từ trước (có thể từ một tab khác)." : (e as Error).message);

/** Soft delete: the row is replaced by an undo line for a few seconds, then the real DELETE is sent (also when the drawer closes). */
function useUndoDelete(commit: (key: string) => Promise<void>, after: () => void) {
  const [pending, setPending] = useState<Record<string, { label: string; t: number }>>({});
  const timers = useRef<Record<string, number>>({}); const commitRef = useRef(commit); commitRef.current = commit; const afterRef = useRef(after); afterRef.current = after;
  const run = useCallback(async (key: string) => { delete timers.current[key]; try { await commitRef.current(key); } finally { setPending((p) => { const n = { ...p }; delete n[key]; return n; }); afterRef.current(); } }, []);
  const schedule = (key: string, label: string) => { setPending((p) => ({ ...p, [key]: { label, t: Date.now() } })); timers.current[key] = window.setTimeout(() => void run(key), UNDO_MS); };
  const undo = (key: string) => { window.clearTimeout(timers.current[key]); delete timers.current[key]; setPending((p) => { const n = { ...p }; delete n[key]; return n; }); };
  useEffect(() => () => { for (const k of Object.keys(timers.current)) { window.clearTimeout(timers.current[k]); void commitRef.current(k); } }, []);
  return { pending, schedule, undo };
}
function UndoRow({ label, onUndo }: { label: string; onUndo: () => void }) {
  return (
    <li className="relative overflow-hidden rounded border border-line bg-surface2 px-3 py-2 text-[13px]" role="status" data-testid="undo-row">
      <div className="flex items-center gap-2"><span className="min-w-0 flex-1 truncate">Đã xóa «{label}».</span><Button size="sm" onClick={onUndo} icon={<RotateCcw size={13} />} data-testid="undo">Hoàn tác</Button></div>
      <i className="undo-bar" aria-hidden style={{ animationDuration: UNDO_MS + "ms" }} />
    </li>
  );
}
function Rename({ value, onSave, label }: { value: string; onSave: (v: string) => Promise<void> | void; label: string }) {
  const [on, setOn] = useState(false); const [v, setV] = useState(value); const [busy, setBusy] = useState(false);
  useEffect(() => setV(value), [value]);
  const done = async () => { const t = v.trim(); if (!t || t === value) { setOn(false); setV(value); return; } setBusy(true); try { await onSave(t); } finally { setBusy(false); setOn(false); } };
  if (!on) return <span className="inline-flex min-w-0 items-center gap-1"><span className="truncate font-semibold">{value}</span><button className="shrink-0 rounded p-1 text-muted hover:text-accent focus-visible:outline focus-visible:outline-2" aria-label={"Đổi tên " + label} title="Đổi tên" onClick={() => setOn(true)}><Pencil size={13} /></button></span>;
  return <input autoFocus className="field !py-0.5" value={v} disabled={busy} maxLength={80} aria-label={"Tên mới của " + label} onChange={(e) => setV(e.target.value)} onBlur={() => void done()} onKeyDown={(e) => { if (e.key === "Enter") void done(); if (e.key === "Escape") { e.stopPropagation(); setOn(false); setV(value); } }} />;
}
const sizesText = (o: Record<string, number>) => ["S", "M", "L", "XL"].filter((s) => o[s]).map((s) => `${s} ${o[s]}`).join(" · ") || "–";
function Loading() { return <div className="space-y-2" aria-busy="true" aria-label="Đang tải">{[0, 1, 2].map((i) => <Skeleton key={i} style={{ height: 64 }} />)}</div>; }
function Failed({ msg, retry }: { msg: string; retry: () => void }) { return <div className="rounded border border-bad/50 bg-bad-soft p-3 text-[13px] text-bad" role="alert"><div className="mb-2 flex items-center gap-1.5 font-semibold"><AlertTriangle size={14} />Không tải được</div>{msg}<div className="mt-2"><Button size="sm" onClick={retry}>Thử lại</Button></div></div>; }

export default function HistoryDrawer({ onClose }: { onClose: () => void }) {
  const [view, setView] = useState<View>({ v: "list" });
  const title = view.v === "list" ? "Lịch sử đã lưu" : view.v === "order" ? "Các lượt tính của đơn" : "So sánh các lần chạy";
  return (
    <Drawer title={title} onClose={onClose}>
      <div key={view.v + ("id" in view ? view.id : "")} className="nep-rise space-y-3" data-testid={"history-" + view.v}>
        {view.v === "list" && <OrderList open={(id) => setView({ v: "order", id })} onClose={onClose} />}
        {view.v === "order" && <OrderView id={view.id} back={() => setView({ v: "list" })} compare={() => setView({ v: "compare", id: view.id })} onClose={onClose} />}
        {view.v === "compare" && <Compare id={view.id} back={() => setView({ v: "order", id: view.id })} />}
      </div>
    </Drawer>
  );
}

function Notice() {
  return <p className="rounded bg-surface2 px-3 py-2 text-[12.5px] leading-snug text-muted">Đây là lịch sử đã lưu trên máy chủ này cho riêng trình duyệt của bạn, không cần tài khoản. Mỗi kết quả ghi rõ ngày giờ tính. Bấm tính lại một đơn luôn tính mới từ đầu, không dùng lại kết quả cũ.</p>;
}

function OrderList({ open, onClose }: { open: (id: number) => void; onClose: () => void }) {
  const { loadInput } = useApp(); const toast = useToast();
  const [rows, setRows] = useState<OrderRow[] | null>(null); const [err, setErr] = useState<string | null>(null); const [me, setMe] = useState<Me | null>(null);
  const load = useCallback(() => { setErr(null); dbApi.orders().then(setRows).catch((e) => setErr((e as Error).message)); dbApi.me().then(setMe).catch(() => setMe(null)); }, []);
  useEffect(load, [load]);
  const del = useUndoDelete(async (k) => { try { await dbApi.deleteOrder(+k); } catch (e) { toast(delMsg(e), "bad"); } }, load);
  // do not show "Đã xóa ... Hoàn tác" for an order that cannot be deleted: look first (a running job blocks it, or it is already gone)
  const askDelete = async (o: OrderRow) => {
    try { const d = await dbApi.order(o.order_id); if (d.jobs.some((j) => j.status === "running" || j.status === "queued")) { toast("Đơn này đang có lượt tính chạy hoặc đang chờ. Hãy dừng trước khi xóa.", "bad"); return; } }
    catch (e) { toast(delMsg(e), "bad"); load(); return; }
    del.schedule(String(o.order_id), o.name);
  };
  const loadOrder = async (o: OrderRow) => { try { const inp = await dbApi.orderInput(o.order_id); loadInput(inp, o.name); toast(`Đã nạp đơn «${o.name}». Bấm Tính kế hoạch để tính lại.`, "good"); onClose(); } catch (e) { toast((e as Error).message, "bad"); } };
  return (
    <>
      <Notice />
      {err ? <Failed msg={err} retry={load} /> : !rows ? <Loading /> : rows.length === 0 && Object.keys(del.pending).length === 0 ? (
        <EmptyState icon={<History size={28} />} title="Chưa có gì được lưu">Sau khi bạn bấm Tính kế hoạch, đơn hàng và kết quả sẽ hiện ở đây để mở lại hoặc so sánh.</EmptyState>
      ) : (
        <ul className="space-y-2" data-testid="order-list">
          {rows.map((o) => del.pending[o.order_id] ? <UndoRow key={o.order_id} label={o.name} onUndo={() => del.undo(String(o.order_id))} /> : (
            <li key={o.order_id} className="rounded border border-line p-3 text-[13px] transition-colors hover:border-line-strong" data-testid="order-row">
              <div className="flex items-center gap-2"><Rename value={o.name} label="đơn hàng" onSave={async (n) => { try { await dbApi.renameOrder(o.order_id, n); load(); } catch (e) { toast((e as Error).message, "bad"); } }} /></div>
              <div className="num mt-0.5 text-muted">{sizesText(o.order)} · khổ {o.W} mm</div>
              <div className="mt-0.5 text-muted">{o.n_jobs} lượt tính{o.best_efficiency != null && <> · tốt nhất <b className="num text-fg">{fmt(o.best_efficiency)}%</b></>} · dùng gần nhất {fmtDate(o.last_used)}</div>
              <div className="mt-2 flex flex-wrap gap-1.5">
                <Button size="sm" variant="primary" icon={<ChevronRight size={13} />} onClick={() => open(o.order_id)} data-testid="open-order">Các lượt tính</Button>
                <Button size="sm" icon={<Upload size={13} />} onClick={() => void loadOrder(o)} data-testid="load-order">Nạp đơn này</Button>
                <Button size="sm" variant="ghost" className="!text-bad" icon={<Trash2 size={13} />} onClick={() => void askDelete(o)} aria-label={"Xóa đơn " + o.name}>Xóa</Button>
              </div>
            </li>))}
        </ul>)}
      <Storage me={me} onWiped={() => { load(); }} />
    </>
  );
}

function Storage({ me, onWiped }: { me: Me | null; onWiped: () => void }) {
  const toast = useToast(); const [ask, setAsk] = useState(false); const [busy, setBusy] = useState(false);
  const wipe = async () => { setBusy(true); try { await dbApi.deleteMe(); setAsk(false); toast("Đã xóa toàn bộ dữ liệu của bạn trên máy chủ.", "good"); onWiped(); } catch (e) { toast((e as Error).message, "bad"); } finally { setBusy(false); } };
  return (
    <section className="space-y-2 border-t border-line pt-3 text-[12.5px] text-muted" aria-label="Dữ liệu đã lưu" data-testid="storage">
      <h3 className="h-sec">Dữ liệu của bạn</h3>
      {me ? <p>Đang lưu {me.stored.orders} đơn, {me.stored.jobs} lượt tính, {me.stored.plans} phương án ({fmtBytes(me.stored.bytes)}). Giữ tối đa {me.limits.retention_days} ngày và {me.limits.max_jobs} lượt tính gần nhất; lượt cũ hơn tự bị xóa.{!me.saving && <b className="text-bad"> Máy chủ đang không ghi được đĩa nên kết quả mới chỉ giữ tạm.</b>}</p> : <p>Không đọc được thông tin lưu trữ.</p>}
      {!ask ? <Button size="sm" variant="danger" icon={<Trash2 size={13} />} onClick={() => setAsk(true)} data-testid="wipe">Xóa dữ liệu của tôi</Button> : (
        <div className="rounded border border-bad/50 bg-bad-soft p-3 text-bad" role="alertdialog" aria-label="Xác nhận xóa dữ liệu" data-testid="wipe-confirm">
          <p className="font-semibold">Xóa hết đơn hàng, kết quả, bản chỉnh tay và link chia sẻ của trình duyệt này?</p>
          <p className="mt-0.5">Việc này không hoàn tác được. Các lượt tính đang chạy sẽ bị dừng.</p>
          <div className="mt-2 flex gap-1.5"><Button size="sm" variant="danger" loading={busy} onClick={() => void wipe()} data-testid="wipe-yes">Xóa tất cả</Button><Button size="sm" onClick={() => setAsk(false)}>Giữ lại</Button></div>
        </div>)}
    </section>
  );
}

function OrderView({ id, back, compare, onClose }: { id: number; back: () => void; compare: () => void; onClose: () => void }) {
  const { loadInput, patchSettings, planJob, ratioJob } = useApp(); const toast = useToast();
  const [o, setO] = useState<OrderDetail | null>(null); const [err, setErr] = useState<string | null>(null); const [opening, setOpening] = useState<string | null>(null); const [showScratch, setShowScratch] = useState(false);
  const load = useCallback(() => { setErr(null); dbApi.order(id).then(setO).catch((e) => setErr((e as Error).message)); }, [id]);
  useEffect(load, [load]);
  const del = useUndoDelete(async (k) => { try { await dbApi.deleteJob(k); } catch (e) { toast(delMsg(e), "bad"); } }, load);
  const reopen = async (j: JobRow) => {
    if (!o) return; setOpening(j.job_id);
    try {
      const [inp, st] = await Promise.all([dbApi.orderInput(o.order_id), api.job(j.job_id)]);
      loadInput(inp, o.name);
      const L = j.settings.limits; const lim = (v: number | null) => (v == null ? { auto: true, value: "" } : { auto: false, value: String(v) });
      patchSettings({ mode: j.settings.mode as Settings["mode"], timeBudget: j.settings.time_budget_s / 60, limits: { max_layers: lim(L.max_layers), max_sets: lim(L.max_sets), max_length: lim(L.max_length) } } as Partial<Settings>);
      window.setTimeout(() => {
        if (j.kind === "plan") planJob.load(st); else { ratioJob.load(st); window.dispatchEvent(new CustomEvent("app:tab", { detail: "ratio" })); }
        toast(`Đang xem kết quả đã lưu lúc ${fmtDate(j.created_at)}. Bấm ${j.kind === "plan" ? "Tính kế hoạch" : "Giác sơ đồ"} để tính lại từ đầu.`, "info");
      }, 60);
      onClose();
    } catch (e) { toast((e as Error).message, "bad"); } finally { setOpening(null); }
  };
  if (err) return <><BackBtn back={back} /><Failed msg={err} retry={load} /></>;
  if (!o) return <><BackBtn back={back} /><Loading /></>;
  const scratch = o.jobs.filter((j) => j.kind === "renest"); const jobs = showScratch ? o.jobs : o.jobs.filter((j) => j.kind !== "renest");   // "Giác lại" from the editor is scratch work: quiet by default
  return (
    <>
      <BackBtn back={back} />
      <div className="flex items-center gap-2"><Rename value={o.name} label="đơn hàng" onSave={async (n) => { try { await dbApi.renameOrder(o.order_id, n); load(); } catch (e) { toast((e as Error).message, "bad"); } }} /></div>
      <div className="num text-[13px] text-muted">{sizesText(o.order)} · khổ {o.W} mm</div>
      <div className="flex flex-wrap gap-1.5">
        <Button size="sm" icon={<Upload size={13} />} onClick={async () => { try { loadInput(await dbApi.orderInput(o.order_id), o.name); toast(`Đã nạp đơn «${o.name}».`, "good"); onClose(); } catch (e) { toast((e as Error).message, "bad"); } }}>Nạp đơn này</Button>
        <Button size="sm" variant="primary" icon={<GitCompare size={13} />} onClick={compare} disabled={jobs.length === 0} data-testid="to-compare">So sánh các lần chạy</Button>
      </div>
      {jobs.length === 0 && Object.keys(del.pending).length === 0 ? <EmptyState title="Đơn này chưa có lượt tính">Bấm Tính kế hoạch để tạo kết quả đầu tiên.</EmptyState> : (
        <ul className="space-y-2" data-testid="job-list">
          {jobs.map((j) => del.pending[j.job_id] ? <UndoRow key={j.job_id} label={j.name} onUndo={() => del.undo(j.job_id)} /> : (
            <li key={j.job_id} className="rounded border border-line p-3 text-[13px]" data-testid="job-row">
              <div className="flex flex-wrap items-center gap-2"><Rename value={j.name} label="lượt tính" onSave={async (n) => { try { await dbApi.renameJob(j.job_id, n); load(); } catch (e) { toast((e as Error).message, "bad"); } }} />
                <Badge kind={j.outcome === "ok" || j.status === "done" ? "good" : j.status === "running" || j.status === "queued" ? "info" : "warn"}>{j.status === "done" ? "Xong" : j.status === "running" ? "Đang chạy" : j.status === "queued" ? "Đang chờ" : j.status === "error" ? "Lỗi" : j.status}</Badge></div>
              <div className="mt-0.5 text-muted">Tính lúc <b className="text-fg">{fmtDate(j.created_at)}</b> · {KIND_VN[j.kind] ?? j.kind} · {MODE_VN[j.settings.mode] ?? j.settings.mode}</div>
              <div className="num mt-0.5 text-muted">{j.efficiency != null ? <>Hiệu suất {fmt(j.efficiency)}%{j.total_fabric_m != null && <> · {fmt(j.total_fabric_m)} m vải</>}{j.n_markers != null && <> · {j.n_markers} sơ đồ</>}</> : "Chưa có kết quả"} · {Math.round(j.elapsed_s)} giây</div>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {(j.kind === "plan" || j.kind === "marker") && j.status === "done" && <Button size="sm" variant="primary" icon={<FolderOpen size={13} />} loading={opening === j.job_id} onClick={() => void reopen(j)} data-testid="reopen-job">Mở kết quả này</Button>}
                {j.status !== "running" && j.status !== "queued" && <Button size="sm" variant="ghost" className="!text-bad" icon={<Trash2 size={13} />} onClick={() => del.schedule(j.job_id, j.name)} aria-label={"Xóa lượt " + j.name}>Xóa</Button>}
              </div>
            </li>))}
        </ul>)}
      {scratch.length > 0 && <button className="text-[12.5px] text-muted underline" onClick={() => setShowScratch((v) => !v)} data-testid="toggle-scratch">{showScratch ? "Ẩn" : "Hiện"} {scratch.length} lần giác lại trong trình chỉnh tay (chưa lưu thành phiên bản)</button>}
    </>
  );
}
const BackBtn = ({ back }: { back: () => void }) => <Button size="sm" variant="ghost" icon={<ArrowLeft size={14} />} onClick={back} data-testid="history-back">Quay lại</Button>;

function Compare({ id, back }: { id: number; back: () => void }) {
  const [d, setD] = useState<{ order: OrderRow; plans: CompareRow[] } | null>(null); const [err, setErr] = useState<string | null>(null); const [sh, setSh] = useState<string | null>(null);
  const load = useCallback(() => { setErr(null); dbApi.compare(id).then(setD).catch((e) => setErr((e as Error).message)); }, [id]);
  useEffect(load, [load]);
  if (err) return <><BackBtn back={back} /><Failed msg={err} retry={load} /></>;
  if (!d) return <><BackBtn back={back} /><Loading /></>;
  const skipped = d.plans.filter((p) => p.job_kind !== "plan" && p.source !== "edited").length;   // a single-marker ratio run covers a few sets, not the order: not comparable
  const plans = d.plans.filter((p) => p.job_kind === "plan" || p.source === "edited"); const best = plans.find((p) => p.valid); const maxF = Math.max(maxOf(plans.map((p) => p.total_fabric_m)), 1);
  const key = (p: CompareRow) => p.job_id + p.code;
  return (
    <>
      <BackBtn back={back} />
      <h3 className="text-[15px] font-semibold">{d.order.name}</h3>
      <p className="text-[12.5px] text-muted">Mỗi lượt tính lấy phương án tốt nhất của nó, cộng các bản chỉnh tay đã lưu. Hợp lệ xếp trước, ít vải nhất lên đầu. Mỗi dòng ghi ngày tính.</p>
      {skipped > 0 && <p className="text-[12px] text-muted" data-testid="compare-skipped">{skipped} lần giác theo cỡ không đưa vào bảng vì chỉ phủ một sơ đồ, không phủ cả đơn.</p>}
      {plans.length === 0 ? <EmptyState title="Chưa có phương án để so sánh">Hãy tính kế hoạch cho đơn này.</EmptyState> : (
        <ul className="space-y-2" data-testid="compare-list">
          {plans.map((p) => {
            const isBest = best && key(p) === key(best); const dF = best ? p.total_fabric_m - best.total_fabric_m : 0;
            return (
              <li key={key(p)} className={clsx("rounded border p-3 text-[13px]", isBest ? "border-good/60 bg-good-soft" : "border-line")} data-testid="compare-row" data-best={isBest ? "1" : undefined}>
                <div className="flex flex-wrap items-center gap-2">
                  {isBest && <Badge kind="good"><Check size={11} />Tốt nhất</Badge>}
                  <b>{p.source === "edited" ? `Bản chỉnh tay ${p.code}` : p.name}</b>
                  {!p.valid && <Badge kind="bad"><X size={11} />Chưa hợp lệ</Badge>}
                  <span className="text-muted">{p.job_name} · {fmtDate(p.job_created_at)}</span>
                </div>
                <div className="my-1.5 h-1.5 overflow-hidden rounded bg-line" aria-hidden><div className={clsx("h-full origin-left", isBest ? "bg-good" : "bg-accent")} style={{ width: `${(p.total_fabric_m / maxF) * 100}%` }} /></div>
                <dl className="num grid grid-cols-2 gap-x-3 gap-y-0.5 text-muted sm:grid-cols-3">
                  <div><dt className="inline">Vải: </dt><dd className="inline font-semibold text-fg">{fmt(p.total_fabric_m)} m</dd>{best && !isBest && p.valid && dF >= 0.005 && <span className="ml-1 text-bad">(+{fmt(dF)})</span>}</div>
                  <div><dt className="inline">Hiệu suất: </dt><dd className="inline font-semibold text-fg">{fmt(p.efficiency)}%</dd></div>
                  <div><dt className="inline">Sơ đồ: </dt><dd className="inline text-fg">{p.n_markers}</dd></div>
                  <div><dt className="inline">Bàn trải: </dt><dd className="inline text-fg">{p.n_spreads}</dd></div>
                  <div><dt className="inline">Định mức: </dt><dd className="inline text-fg">{fmt(p.consumption_avg_m, 4)} m/sp</dd></div>
                  <div><dt className="inline">Chế độ: </dt><dd className="inline text-fg">{MODE_VN[p.settings.mode] ?? p.settings.mode}</dd></div>
                </dl>
                {p.note && <p className="mt-1">{p.note}</p>}
                <div className="mt-1.5 flex flex-wrap gap-1.5">
                  <a className="btn btn-sm" href={`/api/jobs/${p.job_id}/export?plan=${p.code}`} download>File kết quả</a>
                  <Button size="sm" variant="ghost" icon={<Share2 size={13} />} onClick={() => setSh(sh === key(p) ? null : key(p))} aria-expanded={sh === key(p)}>Chia sẻ</Button>
                </div>
                {sh === key(p) && <div className="mt-2 border-t border-line pt-2"><ShareControl jobId={p.job_id} code={p.code} shared={p.shared} onChange={load} /></div>}
              </li>);
          })}
        </ul>)}
    </>
  );
}

