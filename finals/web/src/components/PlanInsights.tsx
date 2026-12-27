import { useEffect, useState } from "react";
import { Check, ChevronLeft, ChevronRight, ShieldCheck, TriangleAlert } from "lucide-react";
import { useApp } from "../store";
import { sizeInk } from "../colors";
import { plainSize } from "../sizeLabel";
import { sizesOf } from "../geometry";
import { produced, sum } from "../metrics";
import type { Plan } from "../types";
import { AnimatedNumber, Disclosure, fmt, fmtInt } from "./ui";
import { Hero } from "./Hero";
import { planLabel } from "../planLabel";
import { MarkerViewer } from "./MarkerViewer";
import "./insights.css";
import { maxOf, minOf } from "../safe";

/** The answer as a statement: efficiency and fabric on the dark panel, the marker drawing at full width right under it. */
export function PlanHero({ plan }: { plan: Plan }) {
  const { input, validating, validateError, plans } = useApp();
  const [position, setPosition] = useState(0);
  useEffect(() => {
    setPosition(0);
  }, [plan.id]);
  if (!input) return null;
  const m = plan.metrics;
  const sizes = sizesOf(input);
  const made = produced(plan.markers, sizes);
  const shown = sizes.filter((s) => made[s] || input.order[s]);
  const exact = shown.every((s) => made[s] === (input.order[s] || 0));
  const requested = sum(shown.map((s) => input.order[s] || 0));
  const index = position < plan.markers.length ? position : 0;
  const marker = plan.markers[index];
  const status = validating.has(plan.id) ? (
    <span>Đang kiểm tra…</span>
  ) : validateError ? (
    <span>Chưa xác minh</span>
  ) : plan.validation.ok ? (
    <b className="inline-flex items-center gap-1 hero-ok">
      <ShieldCheck size={15} />
      Hợp lệ
    </b>
  ) : (
    <b className="inline-flex items-center gap-1 hero-bad">
      <TriangleAlert size={15} />
      {plan.validation.errors.length} lỗi
    </b>
  );
  return (
    <Hero
      testid="plan-hero"
      label={<>Hiệu suất sử dụng vải · {planLabel(plan, plans)}</>}
      figure={<AnimatedNumber value={m.efficiency} decimals={2} suffix="%" />}
      stats={[
        {
          label: "Tổng vải",
          value: (
            <>
              <AnimatedNumber value={m.total_fabric_m} decimals={2} />
              <small>m</small>
            </>
          ),
        },
        {
          label: "Vải thừa",
          value: (
            <>
              <AnimatedNumber value={m.waste_m} decimals={2} />
              <small>m</small>
            </>
          ),
        },
        {
          label: "Định mức",
          value: (
            <>
              {fmt(m.consumption_avg_m, 4)}
              <small>m/sp</small>
            </>
          ),
        },
        {
          label: "Sơ đồ · bàn trải",
          value: (
            <>
              {m.n_markers} · {m.n_spreads}
            </>
          ),
        },
      ]}
      aside={
        <>
          <span className="hero-total">
            {exact && <Check size={16} />}
            <b>
              <AnimatedNumber value={sum(Object.values(made))} /> / {fmtInt(requested)} sp
            </b>
            {status}
          </span>
          {shown.map((s) => (
            <span key={s} className={made[s] !== (input.order[s] || 0) ? "hero-bad" : ""}>
              <i style={{ background: sizeInk(s) }} />
              {s}
              {plainSize(s) ? " " : ": "}
              <AnimatedNumber value={made[s]} /> / {fmtInt(input.order[s] || 0)}
            </span>
          ))}
        </>
      }
    >
      {marker && (
        <>
          <div className="hero-body-head">
            <h3>
              Sơ đồ {marker.marker_id}{" "}
              <span className="font-normal text-muted">
                · {fmt(marker.efficiency)}% · {fmt(marker.length_mm / 1000, 3)} m × {sum(marker.spreads)} lớp
              </span>
            </h3>
            <button
              type="button"
              className="hero-more"
              onClick={() =>
                document
                  .querySelector('[data-testid="plan-detail"]')
                  ?.scrollIntoView({
                    behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth",
                    block: "start",
                  })
              }
            >
              Mở sơ đồ để xem và chỉnh
            </button>
            <div className="hero-step">
              <button aria-label="Sơ đồ trước" disabled={!index} onClick={() => setPosition(index - 1)}>
                <ChevronLeft size={17} />
              </button>
              <span>
                {index + 1} / {plan.markers.length}
              </span>
              <button
                aria-label="Sơ đồ tiếp theo"
                disabled={index + 1 >= plan.markers.length}
                onClick={() => setPosition(index + 1)}
              >
                <ChevronRight size={17} />
              </button>
            </div>
          </div>
          <MarkerViewer
            key={plan.id + "/" + index}
            placements={marker.placements}
            W={input.W}
            length={marker.length_mm}
            colorBy="size"
            presentation
            compact
            labels={false}
            className="vt-marker-target h-[clamp(190px,25vh,280px)]"
          />
        </>
      )}
    </Hero>
  );
}

/** Three plans as selectable cards; the rest behind a disclosure. */
export function PlanInsights({ plan }: { plan: Plan }) {
  const { plans, setSelectedId, edited } = useApp();
  if (!plans.length) return null;
  const minimum = minOf(plans.map((p) => p.metrics.total_fabric_m));
  let shown = plans.slice(0, 3);
  if (!shown.some((p) => p.id === plan.id)) shown = [...shown.slice(0, 2), plan];
  const rest = plans.filter((p) => !shown.some((q) => q.id === p.id));
  const effSpread = maxOf(plans.map((p) => p.metrics.efficiency)) - minOf(plans.map((p) => p.metrics.efficiency));
  const fabSpread = maxOf(plans.map((p) => p.metrics.total_fabric_m)) - minimum;
  const longestOf = (p: Plan) => Math.max(maxOf(p.markers.map((m) => m.length_mm)), 0) / 1000;
  const same = plans.length > 1 && fabSpread / Math.max(minimum, 1) < 0.01;
  const join = (f: (p: Plan) => string) => shown.map(f).join(" / ");
  const diffs = [
    `số sơ đồ (${join((p) => String(p.metrics.n_markers))})`,
    `số bàn trải (${join((p) => String(p.metrics.n_spreads))})`,
    `sơ đồ dài nhất (${join((p) => fmt(longestOf(p)))} m)`,
  ];
  const extra = (p: Plan) => {
    const d = p.metrics.total_fabric_m - minimum;
    return d < 0.005 ? "Ít vải nhất" : "+" + fmt(d) + " m vải";
  };
  return (
    <section aria-label="Chọn phương án" data-testid="plan-picker">
      <div className="picker-head">
        <h3>Phương án</h3>
        <span>{plans.length} phương án, chọn một để xem sơ đồ</span>
      </div>
      {same && (
        <p className="picker-note" data-testid="plans-close">
          Các phương án gần như bằng nhau: hiệu suất chỉ chênh {fmt(effSpread)} điểm phần trăm, vải chênh{" "}
          {fmt(fabSpread)} m (dưới 1%). Điểm khác nhau thật là {diffs.join("; ")}.
        </p>
      )}
      <div className="picker-row">
        {shown.map((p) => (
          <button
            key={p.id}
            className="pick"
            aria-pressed={plan.id === p.id}
            data-testid="plan-pick"
            onClick={() => setSelectedId(p.id)}
          >
            <span className="pick-name flex-wrap !justify-start">
              <span className="min-w-0 break-words">{planLabel(p, plans)}</span>
              {p.recommended && <span className="pick-tag shrink-0 ml-auto">Đề xuất</span>}
            </span>
            <span className="pick-eff">
              <AnimatedNumber value={p.metrics.efficiency} decimals={2} />
              <small>%</small>
            </span>
            <small className="line">
              {fmt(p.metrics.total_fabric_m)} m · {extra(p)}
            </small>
            <small className="line">
              {p.metrics.n_markers} sơ đồ · {p.metrics.n_spreads} bàn trải · dài nhất {fmt(longestOf(p))} m
              {edited.has(p.id) && " · Đã chỉnh"}
              {!p.validation.ok && " · Có lỗi"}
            </small>
          </button>
        ))}
      </div>
      {rest.length > 0 && (
        <div className="picker-more quiet-more">
          <Disclosure title={`Xem thêm ${rest.length} phương án`}>
            <div className="pb-1 pt-1">
              {rest.map((p) => (
                <button key={p.id} className="row" aria-pressed={plan.id === p.id} onClick={() => setSelectedId(p.id)}>
                  <span className="truncate">
                    {planLabel(p, plans)}
                    {edited.has(p.id) && " · Đã chỉnh"}
                    {!p.validation.ok && " · Có lỗi"}
                  </span>
                  <span>{fmt(p.metrics.efficiency)}%</span>
                  <span>{extra(p)}</span>
                </button>
              ))}
            </div>
          </Disclosure>
        </div>
      )}
    </section>
  );
}
