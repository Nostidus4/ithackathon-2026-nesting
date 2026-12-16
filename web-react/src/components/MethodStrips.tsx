/* Small multiples: the same instance packed by several methods (real runs from layouts/<set>.json), with the kit count beside each. */
import { useEffect, useMemo, useState } from "react";
import { useApp } from "../lib/app";
import { defsFromPieces, drawableFromDoc, loadLayout } from "../lib/data";
import type { LayoutDoc } from "../types";
import { LayoutCanvas } from "../viewer/LayoutCanvas";
import { ViewStore } from "../viewer/viewStore";
import { Skeleton } from "./ui/misc";
import { cn } from "../lib/utils";

const COL: Record<string, string> = { shelf: "var(--c-clay)", base_C: "var(--c-olive)", base_A: "var(--c-indigo)", base_B: "var(--c-teal)", sparrow_a120: "var(--rival-fill)", kas_new_s0: "var(--kas)" };
const NAME: Record<string, string> = { shelf: "Xếp kệ", base_C: "Tối thiểu chồng lấn", base_A: "NFP-BLF + tìm kiếm", base_B: "Ghép module", sparrow_a120: "sparrow", kas_new_s0: "KAS" };

export function MethodStrips({ set, keys, kasKey, negative = false }: { set: string; keys: string[]; kasKey: string; negative?: boolean }) {
  const { s, theme, reduceMotion } = useApp();
  const [doc, setDoc] = useState<LayoutDoc | null>(null);
  useEffect(() => { let ok = true; loadLayout(set).then((d) => ok && setDoc(d)); return () => { ok = false; }; }, [set]);
  const defs = useMemo(() => (doc ? defsFromPieces(doc.pieces) : null), [doc]);
  const rows = useMemo(() => (doc && defs ? keys.filter((k) => doc.runs[k]).map((k) => ({ k, run: doc.runs[k], dr: drawableFromDoc(doc, doc.runs[k].pl, undefined, defs) })).sort((a, b) => a.run.n - b.run.n) : []), [doc, defs, keys]);
  const stores = useMemo(() => rows.map(() => new ViewStore(s.fabric.L, s.fabric.W)), [rows, s.fabric]);
  if (!doc) return <Skeleton className="h-[420px] w-full" />;
  return (
    <ol className="border-t-2 border-[var(--ink)]">
      {rows.map(({ k, run, dr }, i) => {
        const kas = k === kasKey;
        const m = s.methods.find((x) => x.key === k);
        return (
          <li key={k} className="grid grid-cols-[minmax(0,1fr)_56px] items-center gap-x-3 gap-y-2 border-b border-line py-3 sm:grid-cols-[minmax(96px,150px)_minmax(0,1fr)_56px] sm:gap-5">
            <div className="text-[13.5px] leading-snug">
              <b className="flex items-center gap-2 font-semibold"><i className="h-2.5 w-2.5 shrink-0" style={{ background: COL[k] ?? "var(--text)" }} />{NAME[k] ?? m?.short_label ?? k}</b>
              <span className="text-muted">{run.wall ? `${vd0(run.wall)} giây` : "tức thì"}</span>
            </div>
            <div className="relative order-last col-span-2 aspect-[4.02/1] min-w-0 sm:order-none sm:col-span-1">
              <LayoutCanvas drawable={dr} store={stores[i]} theme={theme} colorBy="kit" bare interactive={false} reduceMotion={reduceMotion}
                accentKit={kas ? Math.max(...dr.items.map((x) => x.kit)) : null} negative={negative} label={`${NAME[k] ?? k}: ${run.n} bộ`} />
            </div>
            <p className="numeral text-right text-[44px]" style={{ color: kas ? "var(--kas)" : COL[k] ?? "var(--text)" }}>{run.n}<span className="block pt-1 text-[12px] font-normal tracking-normal text-muted" style={{ fontStretch: "100%" }}>bộ</span></p>
          </li>);
      })}
    </ol>
  );
}
const vd0 = (x: number) => Math.round(x).toLocaleString("vi-VN");

/** One real layout printed as a negative: pieces solid ink, waste white. */
export function NegativeMarker({ set, runKey, className }: { set: string; runKey: string; className?: string }) {
  const { s, theme, reduceMotion } = useApp();
  const [doc, setDoc] = useState<LayoutDoc | null>(null);
  useEffect(() => { let ok = true; loadLayout(set).then((d) => ok && setDoc(d)); return () => { ok = false; }; }, [set]);
  const dr = useMemo(() => (doc?.runs[runKey] ? drawableFromDoc(doc, doc.runs[runKey].pl) : null), [doc, runKey]);
  const store = useMemo(() => new ViewStore(s.fabric.L, s.fabric.W), [s.fabric]);
  if (!dr) return <Skeleton className={cn("aspect-[4/1] w-full", className)} />;
  return <div className={cn("relative aspect-[4.02/1] w-full", className)}><LayoutCanvas drawable={dr} store={store} theme={theme} colorBy="kit" bare negative interactive={false} reduceMotion={reduceMotion} label={`Sơ đồ ${set} in âm bản`} /></div>;
}
