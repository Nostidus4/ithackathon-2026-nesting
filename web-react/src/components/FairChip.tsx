import { Scale, TriangleAlert } from "lucide-react";
import { useApp } from "../lib/app";
import { fmt } from "../lib/data";
import { cn } from "../lib/utils";

/** Always sits next to any KAS-vs-sparrow number. Switches to the fair result automatically when compare/runs.jsonl is complete. */
export function FairChip({ className }: { className?: string }) {
  const { s, openEvidence } = useApp();
  const fc = s.fair_compare;
  const full = fc?.by_T.filter((r) => r.complete).sort((a, b) => b.T - a.T)[0];
  const part = fc?.by_T.slice().sort((a, b) => b.T - a.T)[0];
  if (full) {
    return (
      <button className={cn("chip text-left", className)} onClick={() => openEvidence("fair")}>
        <Scale className="h-3.5 w-3.5 text-good" aria-hidden />
        Cùng ngân sách {full.T} s (8 luồng mỗi bên): KAS {fmt(full.kas_nub)} vs sparrow {fmt(full.sparrow_nub)} · {full.wins}T/{full.ties}H/{full.losses}B
      </button>
    );
  }
  return (
    <button className={cn("chip chip-warn text-left", className)} onClick={() => openEvidence("fair")}>
      <TriangleAlert className="h-3.5 w-3.5 shrink-0" aria-hidden />
      <span>Chưa cùng ngân sách: sparrow 2 luồng/120 s, KAS 8 luồng/100 s{part ? ` · so sánh công bằng đang chạy (${part.paired}/${part.of} cặp)` : ""}</span>
    </button>
  );
}
