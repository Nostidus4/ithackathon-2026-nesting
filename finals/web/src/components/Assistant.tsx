import { useCallback, useEffect, useRef, useState } from "react";
import { Check, HelpCircle, Sparkles, Wand2, X } from "lucide-react";
import clsx from "clsx";
import { useApp } from "../store";
import type { Mode, Settings } from "../types";
import { Badge, Button, Disclosure, Seg, Switch } from "./ui";

/** Vietnamese assistant. Tab 1 turns a sentence into a proposal (old -> new) applied only after confirmation; tab 2 answers questions about the finished plan.
 *  Works without a key (basic mode). Answers from the model are labelled; the user can switch the AI off, then nothing leaves the server. */
interface Change { key: string; label: string; old_text: string; new_text: string; value: unknown; warn?: string }
interface SettingsReply { source: "ai" | "basic"; ai_note: string | null; question: string | null; changes: Change[]; notes: string[]; found: boolean }
interface AskReply { source: "ai" | "basic"; text: string; ai_note: string | null }
interface Status { ai_available: boolean; provider: string | null; model: string | null; max_text: number; max_question: number }

const SET_EXAMPLES = ["Bàn cắt 8 mét, tối đa 80 lớp, mỗi sơ đồ không quá 6 bộ, cho xoay tự do, chạy 1 phút", "Bàn cắt 9 m, mỗi bộ 1 chiều, để máy tự đề xuất số lớp", "Đơn hàng S 100, M 200, L 150, XL 50, chạy 3 phút"];
const ASK_EXAMPLES = ["Vì sao chọn phương án này?", "Phương án 2 khác gì?", "Sơ đồ nào phí vải nhất?"];
const LS_AI = "assistant.useAi", LS_OPEN = "assistant.open";

async function post<T>(url: string, body: unknown): Promise<T> {
  const ctl = new AbortController(); const timer = setTimeout(() => ctl.abort(), 20000);
  try {
    const r = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal: ctl.signal });
    if (!r.ok) { let m = `Máy chủ trả lỗi ${r.status}`; try { const b = await r.json(); if (typeof b.detail === "string") m = b.detail; } catch { /* ignore */ } throw new Error(m); }
    return (await r.json()) as T;
  } catch (e) {
    if (e instanceof DOMException && e.name === "AbortError") throw new Error("Trợ lý phản hồi quá chậm. Bạn vẫn có thể điền thông số bằng tay.");
    if (e instanceof TypeError) throw new Error("Không kết nối được máy chủ. Bạn vẫn có thể điền thông số bằng tay.");
    throw e;
  } finally { clearTimeout(timer); }
}
const readBool = (k: string, d: boolean) => { try { const v = localStorage.getItem(k); return v == null ? d : v === "1"; } catch { return d; } };
const writeBool = (k: string, v: boolean) => { try { localStorage.setItem(k, v ? "1" : "0"); } catch { /* private mode */ } };

export function Assistant() {
  const { input, inputName, loadInput, settings, patchSettings, planJob, selectedId, edited } = useApp();
  const [open, setOpen] = useState(() => readBool(LS_OPEN, true)); const [useAi, setUseAi] = useState(() => readBool(LS_AI, true));
  const [tab, setTab] = useState<"set" | "ask">("set"); const [status, setStatus] = useState<Status | null>(null);
  const [text, setText] = useState(""); const [q, setQ] = useState("");
  const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null);
  const [rep, setRep] = useState<SettingsReply | null>(null); const [applied, setApplied] = useState<string | null>(null); const [ans, setAns] = useState<AskReply | null>(null);
  const taRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => { fetch("/api/assistant/status").then((r) => (r.ok ? r.json() : null)).then((s) => setStatus(s)).catch(() => setStatus(null)); }, []);
  const aiOn = useAi && !!status?.ai_available;
  const st = planJob.state; const canAsk = !!st && st.plans.length > 0 && (st.status === "done" || st.status === "running");

  const current = useCallback(() => {
    const num = (l: Settings["limits"]["max_layers"]) => (l.auto || !isFinite(Number(l.value.replace(",", "."))) || l.value.trim() === "" ? null : Number(l.value.replace(",", ".")));
    return { mode: settings.mode, limits: { max_length: num(settings.limits.max_length), max_layers: num(settings.limits.max_layers), max_sets: num(settings.limits.max_sets) },
      time_budget_min: settings.timeBudget, W: input?.W ?? null, order: input?.order ?? {} };
  }, [settings, input]);

  const submitSettings = async (s = text) => {
    if (!s.trim() || busy) return; setBusy(true); setErr(null); setRep(null); setApplied(null);
    try { setRep(await post<SettingsReply>("/api/assistant/settings", { text: s, current: current(), use_ai: useAi })); } catch (e) { setErr((e as Error).message); } finally { setBusy(false); }
  };
  const submitAsk = async (s = q) => {
    if (!s.trim() || busy || !st) return; setBusy(true); setErr(null); setAns(null);
    try { setAns(await post<AskReply>("/api/assistant/ask", { question: s, job_id: st.job_id, plan_id: selectedId, edited: edited.size > 0, use_ai: useAi })); } catch (e) { setErr((e as Error).message); } finally { setBusy(false); }
  };

  const apply = () => {
    if (!rep) return; const done: string[] = []; const patch: Partial<Settings> = {}; const limits = { ...settings.limits };
    for (const c of rep.changes) {
      if (c.key === "mode") { patch.mode = c.value as Mode; done.push(c.label); }
      else if (c.key === "max_length" || c.key === "max_layers" || c.key === "max_sets") { limits[c.key] = c.value == null ? { auto: true, value: "" } : { auto: false, value: String(c.value) }; done.push(c.label); }
      else if (c.key === "time_budget") { patch.timeBudget = c.value as number; done.push(c.label); }
    }
    patchSettings({ ...patch, limits });
    for (const c of rep.changes) {
      if (c.key === "sets_per_size") { window.dispatchEvent(new CustomEvent("assistant:sets", { detail: c.value })); done.push(c.label); }
      if (c.key === "order" && input) { loadInput({ ...input, order: c.value as Record<string, number> }, inputName); done.push(c.label); }
    }
    setApplied(`Đã áp dụng ${done.length} thay đổi: ${done.join(", ").toLowerCase()}.`); setRep(null);
    // tells the sidebar which fields to highlight for a moment: ids are the setting keys of the proposal
    window.dispatchEvent(new CustomEvent("settings:applied", { detail: rep.changes.map((c) => c.key) }));
  };
  const noInput = !input && !!rep?.changes.some((c) => c.key === "order");
  const toggleAi = (v: boolean) => { setUseAi(v); writeBool(LS_AI, v); };

  const modeBadge = aiOn ? <Badge kind="info"><Sparkles size={11} />AI: Google Gemini</Badge> : <Badge kind="neutral">Chế độ cơ bản</Badge>;
  const sw = status?.ai_available ? (
    <span title="Tắt thì không gửi gì ra ngoài máy chủ của phần mềm"><Switch checked={useAi} onChange={toggleAi} label="Dùng AI" /></span>) : null;
  return (
    <section className="border-b border-line px-4 py-3" aria-label="Trợ lý" data-testid="assistant">
      <Disclosure open={open} onToggle={(o) => { setOpen(o); writeBool(LS_OPEN, o); }} testid="assistant-toggle"
        title={<span className="flex items-center gap-2"><span className="h-sec">Trợ lý</span>{status && modeBadge}</span>}>
        <div className="space-y-2 pb-1 pt-2">
          {sw}
          <Seg size="sm" value={tab} onChange={(v) => { setTab(v); setErr(null); }} options={[{ v: "set", label: "Điền thông số" }, { v: "ask", label: "Hỏi về kết quả" }]} />
          {tab === "set" ? (
            <div className="space-y-2">
              <textarea ref={taRef} className="field resize-none" rows={2} maxLength={status?.max_text ?? 400} value={text} placeholder="Ví dụ: Bàn cắt 8 mét, tối đa 80 lớp, cho xoay tự do, chạy 1 phút"
                onChange={(e) => setText(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); void submitSettings(); } }} aria-label="Mô tả thông số bằng lời" data-testid="assistant-text" />
              <div className="flex flex-wrap items-center gap-1.5">
                <Button variant="primary" size="sm" disabled={!text.trim()} loading={busy} onClick={() => void submitSettings()} icon={<Wand2 size={13} />} data-testid="assistant-go">{busy ? "Đang hiểu..." : "Đề xuất thông số"}</Button>
                <span className="text-[11.5px] text-muted">Enter để gửi</span>
              </div>
              {busy && <Thinking label="Đang đọc câu của bạn" />}
              <Examples items={SET_EXAMPLES} onPick={(s) => { setText(s); void submitSettings(s); }} />
              {rep && <div className="nep-rise"><Proposal rep={rep} noInput={noInput} onApply={apply} onCancel={() => setRep(null)} /></div>}
              {applied && <div className="nep-rise flex items-start gap-1.5 rounded border border-good/40 bg-good-soft px-2 py-1.5 text-[12.5px]" role="status" data-testid="assistant-applied"><Check size={14} className="mt-0.5 shrink-0 text-good" />{applied}</div>}
            </div>
          ) : (
            <div className="space-y-2">
              <div className="flex gap-1.5">
                <input className="field" maxLength={status?.max_question ?? 300} value={q} placeholder={canAsk ? "Hỏi về phương án đang xem" : "Chạy tính kế hoạch trước để hỏi"} disabled={!canAsk}
                  onChange={(e) => setQ(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter") void submitAsk(); }} aria-label="Câu hỏi về kết quả" data-testid="assistant-q" />
                <Button variant="primary" size="sm" disabled={!canAsk || !q.trim()} loading={busy} onClick={() => void submitAsk()} data-testid="assistant-ask">Hỏi</Button>
              </div>
              {!canAsk && <div className="text-[12px] text-muted">Hỏi được sau khi có kế hoạch. Bấm "Tính kế hoạch" trước.</div>}
              {canAsk && <Examples items={ASK_EXAMPLES} onPick={(s) => { setQ(s); void submitAsk(s); }} />}
              {busy && <Thinking label="Đang đối chiếu số liệu" />}
              {ans && (
                <div className="nep-rise rounded border border-line bg-surface2 px-2.5 py-2 text-[13px] leading-snug" data-testid="assistant-answer">
                  <div className="mb-1 flex items-center gap-1.5">
                    {ans.source === "ai" ? <Badge kind="info"><Sparkles size={11} />Do AI tạo</Badge> : <Badge kind="neutral">Trả lời mẫu từ số liệu thật</Badge>}
                    {ans.source === "ai" && <span className="text-[11.5px] text-muted">Số liệu đã được máy đối chiếu với kết quả</span>}
                  </div>
                  {ans.text}
                  {ans.ai_note && <div className="mt-1 text-[11.5px] text-muted">{ans.ai_note}</div>}
                  {edited.size > 0 && <div className="mt-1 text-[11.5px] text-muted">Số liệu là của phương án gốc do thuật toán tạo, chưa tính phần bạn chỉnh tay.</div>}
                </div>)}
            </div>
          )}
          {err && <div className="rounded border border-bad/50 bg-bad-soft px-2 py-1.5 text-[12.5px] text-bad" role="alert" data-testid="assistant-error">{err}</div>}
          <p className="text-[11.5px] leading-snug text-muted" data-testid="assistant-privacy">
            {aiOn ? "Khi bật AI, câu bạn gõ và số liệu kế hoạch (hiệu suất, số mét vải, số sơ đồ, số lớp; không có hình dạng rập, không có tên file) được gửi tới Google Gemini. Câu trả lời do AI tạo, có thể sai; mọi con số được máy đối chiếu lại, không khớp thì dùng câu trả lời mẫu. Tắt công tắc nếu không muốn gửi."
              : status?.ai_available ? "Đã tắt AI: không có gì được gửi ra ngoài, trợ lý dùng bộ đọc câu cơ bản chạy ngay trên máy chủ."
              : "Chế độ cơ bản: trợ lý đọc câu bằng quy tắc có sẵn trên máy chủ, không gửi dữ liệu ra ngoài. Khi có khóa AI, phần hiểu câu tự do và diễn đạt sẽ dùng Google Gemini."}
          </p>
        </div>
      </Disclosure>
    </section>
  );
}

function Thinking({ label }: { label: string }) {
  return <div className="flex items-center gap-2 text-[12.5px] text-muted" role="status" aria-live="polite"><span className="think-dots" aria-hidden><i /><i /><i /></span>{label}…</div>;
}

function Examples({ items, onPick }: { items: string[]; onPick: (s: string) => void }) {
  return (
    <div className="flex flex-col gap-1" aria-label="Câu ví dụ">
      {items.map((s) => <button key={s} title={s} className="block w-full truncate rounded border border-dashed border-line-strong px-2 py-1 text-left text-[12px] leading-snug text-muted hover:border-accent hover:text-accent" onClick={() => onPick(s)} data-testid="assistant-example"><HelpCircle size={11} className="mr-1 inline align-[-1px]" />{s}</button>)}
    </div>
  );
}

function Proposal({ rep, noInput, onApply, onCancel }: { rep: SettingsReply; noInput: boolean; onApply: () => void; onCancel: () => void }) {
  const ref = useRef<HTMLButtonElement>(null); useEffect(() => { ref.current?.focus(); }, [rep]);
  const label = rep.source === "ai" ? <Badge kind="info"><Sparkles size={11} />Do AI đề xuất</Badge> : <Badge kind="neutral">Đọc bằng quy tắc cơ bản</Badge>;
  return (
    <div className={clsx("rounded border px-2.5 py-2 text-[12.5px]", rep.question ? "border-warn/50 bg-warn-soft" : "border-line bg-surface2")} data-testid="assistant-proposal">
      <div className="mb-1 flex items-center gap-1.5">{label}</div>
      {rep.ai_note && <div className="mb-1 text-[11.5px] text-muted">{rep.ai_note}</div>}
      {rep.question && <div className="font-medium" data-testid="assistant-question">{rep.question}</div>}
      {!rep.question && rep.changes.length > 0 && (
        <table className="w-full text-[12.5px]"><thead><tr className="text-left text-[11.5px] text-muted"><th className="py-0.5 pr-2 font-medium">Thông số</th><th className="py-0.5 pr-2 font-medium">Hiện tại</th><th className="py-0.5 font-medium">Mới</th></tr></thead>
          <tbody>{rep.changes.map((c) => <tr key={c.key} className="border-t border-line align-top"><td className="py-1 pr-2">{c.label}{c.warn && <div className="text-[11px] text-muted">{c.warn}</div>}</td><td className="py-1 pr-2 text-muted">{c.old_text}</td><td className="py-1 font-semibold text-accent">{c.new_text}</td></tr>)}</tbody></table>)}
      {!rep.question && rep.changes.length === 0 && !rep.found && <div>Mình chưa thấy thông số nào trong câu này. Thử nêu bàn cắt, số lớp, số bộ, chiều hướng hoặc thời gian chạy.</div>}
      {rep.notes.map((n) => <div key={n} className="mt-1 text-muted">{n}</div>)}
      {noInput && <div className="mt-1 text-bad">Hãy nạp file đơn hàng trước khi đổi số lượng.</div>}
      <div className="mt-2 flex gap-1.5">
        {!rep.question && rep.changes.length > 0 && <button ref={ref} className="btn btn-primary btn-sm" onClick={onApply} disabled={noInput} data-testid="assistant-apply"><Check size={13} />Áp dụng</button>}
        <button className="btn btn-sm" onClick={onCancel} data-testid="assistant-dismiss"><X size={13} />{rep.question ? "Đóng" : "Bỏ qua"}</button>
      </div>
    </div>
  );
}
