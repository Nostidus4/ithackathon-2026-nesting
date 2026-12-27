import { Timer } from "lucide-react";
import type { JobState } from "../types";
import { maxOf } from "../safe";
import { milestones, minutes, withFinal } from "../milestones";
import { fmt } from "./ui";

/** At which second the shown result was found, and how the run got there. */
export function FoundAt({ st }: { st: JobState }) {
  const plans = st.plans ?? [];
  const m = milestones(
    plans.length ? withFinal(st.trace, maxOf(plans.map((p) => p.metrics.efficiency)), st.elapsed_s) : st.trace,
  );
  if (!m) return null;
  const long = minutes(m.best.t);
  const steps = [
    { name: "Kết quả đầu tiên", p: m.first },
    ...(m.near ? [{ name: "Còn cách mức cuối dưới 1 điểm", p: m.near }] : []),
    { name: "Kết quả tốt nhất", p: m.best },
  ];
  return (
    <section className="found-at" data-testid="found-at" aria-label="Thời điểm ra kết quả">
      <p>
        <Timer size={17} aria-hidden />
        <span>
          Ra kết quả tốt nhất ở <b>giây thứ {fmt(m.best.t, 1)}</b>
          {long && ` (${long})`}
        </span>
      </p>
      {m.best.t > m.first.t && (
        <ol>
          {steps.map((s) => (
            <li key={s.name}>
              <span>{s.name}</span>
              <b>
                {fmt(s.p.t, 1)} giây · {fmt(s.p.efficiency)}%
              </b>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
