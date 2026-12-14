import { useEffect, useMemo, useState } from "react";
import { useApp } from "../lib/app";
import { defsFromPieces, drawableFromDoc, loadLayout, loadReplay } from "../lib/data";
import type { LayoutDoc, ReplayDoc } from "../types";

/** Layout (+ optional real replay) of the story's hero instance. */
export function useHero() {
  const { s } = useApp();
  const hero = s.story.hero_instance;
  const [doc, setDoc] = useState<LayoutDoc | null>(null);
  const [replay, setReplay] = useState<ReplayDoc | null | undefined>(undefined);
  useEffect(() => {
    if (!hero) return; let ok = true;
    loadLayout(hero).then((d) => ok && setDoc(d)).catch(() => ok && setDoc(null));
    loadReplay(hero, !!s.replay?.[hero]).then((r) => ok && setReplay(r)).catch(() => ok && setReplay(null));
    return () => { ok = false; };
  }, [hero, s]);
  const defs = useMemo(() => (doc ? defsFromPieces(doc.pieces) : null), [doc]);
  const kasKey = s.story.headline.kas_key;
  const kas = useMemo(() => (doc && defs && doc.runs[kasKey] ? drawableFromDoc(doc, doc.runs[kasKey].pl, undefined, defs) : null), [doc, defs, kasKey]);
  const acc = useMemo(() => (doc && defs && doc.runs.kas_acc2?.blocks ? drawableFromDoc(doc, doc.runs.kas_acc2.pl, doc.runs.kas_acc2.blocks.blocks, defs) : null), [doc, defs]);
  return { hero, doc, defs, kas, acc, replay, kasKey };
}
