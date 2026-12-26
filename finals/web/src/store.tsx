import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";
import type { Input, JobKind, JobRequest, Limits, Plan, PieceRot, Placement, Settings, SizeName, Validation, Mode } from "./types";
import { useJob, type JobHandle } from "./jobs";
import { api } from "./api";
import { toResultFile } from "./metrics";

export const DEFAULT_SETTINGS: Settings = {
  mode: "one_way", pieceRot: {},
  limits: { max_layers: { auto: true, value: "" }, max_sets: { auto: true, value: "" }, max_length: { auto: true, value: "" } },
  timeBudget: 3,
};

interface Ctx {
  input: Input | null; inputName: string; loadInput: (i: Input, name: string) => void; clearInput: () => void;
  settings: Settings; patchSettings: (p: Partial<Settings>) => void;
  limitErrors: Partial<Record<keyof Limits, string>>;
  limits: () => Limits; pieceRotList: () => PieceRot[];
  buildRequest: (kind: JobKind, extra?: { counts?: Record<SizeName, number> | null; placements?: Placement[]; locked?: number[]; time_budget_s?: number }) => JobRequest | null;
  planJob: JobHandle; ratioJob: JobHandle;
  selectedId: string | null; setSelectedId: (id: string | null) => void;
  plans: Plan[]; edited: Set<string>; originals: Plan[];
  setEdit: (id: string, p: Plan | null) => void;
  validating: Set<string>; revalidate: (p: Plan) => Promise<void>; validateError: string | null;
  report: boolean; setReport: (b: boolean) => void;
  runKey: number;
}
const C = createContext<Ctx>(null as unknown as Ctx);
export const useApp = () => useContext(C);

export function AppProvider({ children }: { children: ReactNode }) {
  const [input, setInput] = useState<Input | null>(null); const [inputName, setInputName] = useState("");
  const [settings, setSettings] = useState<Settings>(DEFAULT_SETTINGS);
  const planJob = useJob(), ratioJob = useJob();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [edits, setEdits] = useState<Record<string, Plan>>({});
  const [validating, setValidating] = useState<Set<string>>(new Set()); const [validateError, setValidateError] = useState<string | null>(null);
  const [report, setReport] = useState(false); const [runKey, setRunKey] = useState(0);

  const loadInput = useCallback((i: Input, name: string) => {
    planJob.reset(); ratioJob.reset(); setEdits({}); setSelectedId(null); setInput(i); setInputName(name);
    setSettings((s) => ({ ...s, pieceRot: {} })); setRunKey((k) => k + 1);
  }, [planJob, ratioJob]);
  const clearInput = useCallback(() => { planJob.reset(); ratioJob.reset(); setEdits({}); setSelectedId(null); setInput(null); setInputName(""); }, [planJob, ratioJob]);
  const patchSettings = useCallback((p: Partial<Settings>) => setSettings((s) => ({ ...s, ...p })), []);

  const parsed = useMemo(() => {
    const errs: Partial<Record<keyof Limits, string>> = {}; const out: Limits = { max_layers: null, max_sets: null, max_length: null };
    (["max_layers", "max_sets", "max_length"] as const).forEach((k) => {
      const l = settings.limits[k]; if (l.auto) return;
      const v = Number(l.value.replace(",", "."));
      if (l.value.trim() === "" || !isFinite(v) || v <= 0) errs[k] = "Nhập số dương hoặc chọn Tự đề xuất";
      else if (k !== "max_length" && !Number.isInteger(v)) errs[k] = "Phải là số nguyên";
      else out[k] = v;
    });
    return { errs, out };
  }, [settings.limits]);

  const limits = useCallback(() => parsed.out, [parsed]);
  const pieceRotList = useCallback((): PieceRot[] => {
    if (settings.mode !== "free") return [];
    return Object.entries(settings.pieceRot).filter(([, a]) => a !== "auto").map(([k, a]) => { const [size, ...rest] = k.split("|"); return { size, id: rest.join("|"), angle: a as 0 | 180 }; });
  }, [settings]);

  const buildRequest: Ctx["buildRequest"] = useCallback((kind, extra) => {
    if (!input || Object.keys(parsed.errs).length) return null;
    const req: JobRequest = { kind, input, name: inputName || "input", mode: settings.mode, limits: parsed.out, time_budget_s: extra?.time_budget_s ?? settings.timeBudget * 60 };
    const pr = pieceRotList(); if (settings.mode === "free" && pr.length) req.piece_rot = pr;
    if (kind === "marker") req.counts = extra?.counts ?? null;
    if (kind === "renest") { req.placements = extra?.placements; req.locked = extra?.locked ?? []; }
    return req;
  }, [input, inputName, parsed, settings, pieceRotList]);

  const originals = planJob.state?.plans ?? [];
  const plans = useMemo(() => originals.map((p) => edits[p.id] ?? p), [originals, edits]);
  const edited = useMemo(() => new Set(Object.keys(edits)), [edits]);
  const setEdit = useCallback((id: string, p: Plan | null) => setEdits((e) => { const n = { ...e }; if (p) n[id] = p; else delete n[id]; return n; }), []);

  const revalidate = useCallback(async (p: Plan) => {
    if (!input) return;
    setValidating((s) => new Set(s).add(p.id)); setValidateError(null);
    try {
      const v: Validation = await api.validate({ input, result: toResultFile(p.markers), mode: settings.mode, limits: parsed.out, piece_rot: settings.mode === "free" ? pieceRotList() : undefined });
      setEdits((e) => (e[p.id] ? { ...e, [p.id]: { ...e[p.id], validation: v } } : e));
    } catch (e) { setValidateError((e as Error).message); }
    finally { setValidating((s) => { const n = new Set(s); n.delete(p.id); return n; }); }
  }, [input, settings.mode, parsed, pieceRotList]);

  const v: Ctx = { input, inputName, loadInput, clearInput, settings, patchSettings, limitErrors: parsed.errs, limits, pieceRotList, buildRequest, planJob, ratioJob, selectedId, setSelectedId, plans, edited, originals, setEdit, validating, revalidate, validateError, report, setReport, runKey };
  return <C.Provider value={v}>{children}</C.Provider>;
}
export type { Mode };
