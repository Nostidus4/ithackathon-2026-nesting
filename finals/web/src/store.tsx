import { parseNum } from "./numParse";
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import type {
  Input,
  JobKind,
  JobRequest,
  Limits,
  Plan,
  PieceRot,
  Placement,
  Settings,
  SizeName,
  Validation,
  Mode,
} from "./types";
import { useJob, type JobHandle } from "./jobs";
import { api } from "./api";
import { toResultFile } from "./metrics";
import { setSizeOrder } from "./colors";
import { sizesOf } from "./geometry";
import { remapRotKeys, renamesBetween } from "./orderEdit";

export const DEFAULT_SETTINGS: Settings = {
  mode: "free",
  pieceRot: {},
  limits: {
    max_layers: { auto: true, value: "" },
    max_sets: { auto: true, value: "" },
    max_length: { auto: true, value: "" },
  },
  timeBudget: 10, // minutes; the "10 minutes" choice is sent as MAX_BUDGET_S so that search, tail and saving end below the 10 minute limit
};

export const MAX_BUDGET_S = 570; // same as CUTPLAN_MAX_BUDGET_S in server/settings.py
const KEY = "cutplan.session.v1";
interface Saved {
  input: Input | null;
  inputName: string;
  original?: Input | null;
  settings: Settings;
  planJob: string | null;
  ratioJob: string | null;
}
function loadSaved(): Saved | null {
  try {
    const t = sessionStorage.getItem(KEY);
    return t ? (JSON.parse(t) as Saved) : null;
  } catch {
    return null;
  }
}

interface Ctx {
  input: Input | null;
  inputName: string;
  inputNotes: string[];
  loadInput: (i: Input, name: string, notes?: string[]) => void;
  clearInput: () => void;
  /** the order as loaded from the file (to compare with the edited one) */
  original: Input | null;
  /** replace the order by an edited one (names, quantities); results of the old order are dropped */
  editOrder: (next: Input) => void;
  settings: Settings;
  patchSettings: (p: Partial<Settings>) => void;
  limitErrors: Partial<Record<keyof Limits, string>>;
  limits: () => Limits;
  pieceRotList: () => PieceRot[];
  buildRequest: (
    kind: JobKind,
    extra?: {
      counts?: Record<SizeName, number> | null;
      placements?: Placement[];
      locked?: number[];
      time_budget_s?: number;
    },
  ) => JobRequest | null;
  planJob: JobHandle;
  ratioJob: JobHandle;
  selectedId: string | null;
  setSelectedId: (id: string | null) => void;
  plans: Plan[];
  edited: Set<string>;
  originals: Plan[];
  setEdit: (id: string, p: Plan | null) => void;
  validating: Set<string>;
  revalidate: (p: Plan) => Promise<void>;
  validateError: string | null;
  report: boolean;
  setReport: (b: boolean) => void;
  runKey: number;
}
const C = createContext<Ctx>(null as unknown as Ctx);
export const useApp = () => useContext(C);

export function AppProvider({ children }: { children: ReactNode }) {
  const saved = useRef<Saved | null | undefined>(undefined);
  if (saved.current === undefined) saved.current = loadSaved(); // survives a page reload (same tab)
  const [input, setInput] = useState<Input | null>(saved.current?.input ?? null);
  const [inputName, setInputName] = useState(saved.current?.inputName ?? "");
  const [original, setOriginal] = useState<Input | null>(saved.current?.original ?? saved.current?.input ?? null);
  const [inputNotes, setInputNotes] = useState<string[]>([]);
  if (input) setSizeOrder(sizesOf(input)); // colours of sizes follow the sizes of the order
  const [settings, setSettings] = useState<Settings>(saved.current?.settings ?? DEFAULT_SETTINGS);
  const planJob = useJob(),
    ratioJob = useJob();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [edits, setEdits] = useState<Record<string, Plan>>({});
  const [validating, setValidating] = useState<Set<string>>(new Set());
  const [validateError, setValidateError] = useState<string | null>(null);
  const [report, setReport] = useState(false);
  const [runKey, setRunKey] = useState(0);

  const planId = planJob.state?.job_id ?? planJob.jobId(),
    ratioId = ratioJob.state?.job_id ?? ratioJob.jobId();
  const ids = useRef<{ plan: string | null; ratio: string | null }>({
    plan: saved.current?.planJob ?? null,
    ratio: saved.current?.ratioJob ?? null,
  });
  if (planId) ids.current.plan = planId;
  if (ratioId) ids.current.ratio = ratioId;
  useEffect(() => {
    // resume the jobs that were running or finished before the reload
    const sv = saved.current;
    if (!sv?.input) return;
    if (sv.planJob) void planJob.attach(sv.planJob).catch(() => {});
    if (sv.ratioJob) void ratioJob.attach(sv.ratioJob).catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  useEffect(() => {
    try {
      sessionStorage.setItem(
        KEY,
        JSON.stringify({
          input,
          inputName,
          original,
          settings,
          planJob: ids.current.plan,
          ratioJob: ids.current.ratio,
        } satisfies Saved),
      );
    } catch {
      /* storage full or blocked: skip */
    }
  }, [input, inputName, original, settings, planId, ratioId]);

  const loadInput = useCallback(
    (i: Input, name: string, notes: string[] = []) => {
      setInputNotes(notes);
      planJob.reset();
      ratioJob.reset();
      ids.current = { plan: null, ratio: null };
      setEdits({});
      setSelectedId(null);
      setInput(i);
      setOriginal(i);
      setInputName(name);
      setSettings((s) => ({ ...s, pieceRot: {} }));
      setRunKey((k) => k + 1);
    },
    [planJob, ratioJob],
  );
  const clearInput = useCallback(() => {
    planJob.reset();
    ratioJob.reset();
    ids.current = { plan: null, ratio: null };
    setEdits({});
    setSelectedId(null);
    setInput(null);
    setOriginal(null);
    setInputName("");
    setInputNotes([]);
  }, [planJob, ratioJob]);
  const editOrder = useCallback(
    (next: Input) => {
      if (!input) return;
      const map = renamesBetween(input, next);
      planJob.reset(); // a plan of the old order must never be shown for the new one
      ratioJob.reset();
      ids.current = { plan: null, ratio: null };
      setEdits({});
      setSelectedId(null);
      setInput(next);
      setSettings((s) => ({ ...s, pieceRot: remapRotKeys(s.pieceRot, map) }));
      setRunKey((k) => k + 1);
    },
    [input, planJob, ratioJob],
  );
  const patchSettings = useCallback((p: Partial<Settings>) => setSettings((s) => ({ ...s, ...p })), []);

  const parsed = useMemo(() => {
    const errs: Partial<Record<keyof Limits, string>> = {};
    const out: Limits = { max_layers: null, max_sets: null, max_length: null };
    (["max_layers", "max_sets", "max_length"] as const).forEach((k) => {
      const l = settings.limits[k];
      if (l.auto) return;
      const r = parseNum(l.value, { integer: k !== "max_length", min: 1e-9, max: LIMIT_MAX[k] });
      if (r.empty) errs[k] = "Nhập một số dương hoặc chọn Đề xuất";
      else if ("error" in r) errs[k] = r.error === "Phải từ 1e-9 trở lên." ? "Phải là số lớn hơn 0." : r.error;
      else out[k] = r.value;
    });
    return { errs, out };
  }, [settings.limits]);

  const limits = useCallback(() => parsed.out, [parsed]);
  const pieceRotList = useCallback((): PieceRot[] => {
    if (settings.mode !== "free") return [];
    return Object.entries(settings.pieceRot)
      .filter(([, a]) => a !== "auto")
      .map(([k, a]) => {
        const [size, ...rest] = k.split("|");
        return { size, id: rest.join("|"), angle: a as 0 | 180 };
      });
  }, [settings]);

  const buildRequest: Ctx["buildRequest"] = useCallback(
    (kind, extra) => {
      if (!input || Object.keys(parsed.errs).length) return null;
      const req: JobRequest = {
        kind,
        input,
        name: inputName || "input",
        mode: settings.mode,
        limits: parsed.out,
        time_budget_s: extra?.time_budget_s ?? Math.min(settings.timeBudget * 60, MAX_BUDGET_S),
      };
      const pr = pieceRotList();
      if (settings.mode === "free" && pr.length) req.piece_rot = pr;
      if (kind === "marker") req.counts = extra?.counts ?? null;
      if (kind === "renest") {
        req.placements = extra?.placements;
        req.locked = extra?.locked ?? [];
      }
      return req;
    },
    [input, inputName, parsed, settings, pieceRotList],
  );

  const originals = planJob.state?.plans ?? [];
  const plans = useMemo(() => originals.map((p) => edits[p.id] ?? p), [originals, edits]);
  const edited = useMemo(() => new Set(Object.keys(edits)), [edits]);
  const setEdit = useCallback(
    (id: string, p: Plan | null) =>
      setEdits((e) => {
        const n = { ...e };
        if (p) n[id] = p;
        else delete n[id];
        return n;
      }),
    [],
  );

  const revalidate = useCallback(
    async (p: Plan) => {
      if (!input) return;
      setValidating((s) => new Set(s).add(p.id));
      setValidateError(null);
      try {
        const v: Validation = await api.validate({
          input,
          result: toResultFile(p.markers),
          mode: settings.mode,
          limits: parsed.out,
          piece_rot: settings.mode === "free" ? pieceRotList() : undefined,
        });
        setEdits((e) => (e[p.id] ? { ...e, [p.id]: { ...e[p.id], validation: v } } : e));
      } catch (e) {
        setValidateError((e as Error).message);
      } finally {
        setValidating((s) => {
          const n = new Set(s);
          n.delete(p.id);
          return n;
        });
      }
    },
    [input, settings.mode, parsed, pieceRotList],
  );

  const v: Ctx = {
    input,
    inputName,
    inputNotes,
    loadInput,
    clearInput,
    original,
    editOrder,
    settings,
    patchSettings,
    limitErrors: parsed.errs,
    limits,
    pieceRotList,
    buildRequest,
    planJob,
    ratioJob,
    selectedId,
    setSelectedId,
    plans,
    edited,
    originals,
    setEdit,
    validating,
    revalidate,
    validateError,
    report,
    setReport,
    runKey,
  };
  return <C.Provider value={v}>{children}</C.Provider>;
}
export type { Mode };
/** Same bounds as server/schemas.py LimitsIn. */
export const LIMIT_MAX = { max_layers: 10_000, max_sets: 1_000, max_length: 1_000_000 } as const;
