import { memo, useEffect, useRef, useState } from "react";
import { planLabel } from "../planLabel";
import { Presentation, X, Download, Tags, Blend, Check } from "lucide-react";
import { useApp } from "../store";
import { fmt } from "./ui";
import { MarkerViewer } from "./MarkerViewer";
import type { MarkerT, Plan } from "../types";
import { sum } from "../metrics";
import { download, markerSvg, safeName } from "../exporters";
import { sizeInk, wash } from "../colors";
import { sortSizes } from "../sizes";
import "./showcase.css";

const MarkerStrip = memo(function MarkerStrip({ marker, width }: { marker: MarkerT; width: number }) {
  return (
    <svg
      aria-hidden
      viewBox={`0 0 ${marker.length_mm} ${width}`}
      preserveAspectRatio="none"
      style={{ aspectRatio: `${marker.length_mm} / ${width}` }}
    >
      <g transform={`translate(0 ${width}) scale(1 -1)`}>
        {marker.placements.map((p, i) => (
          <polygon key={i} fill={wash(sizeInk(p.size), 0.35)} points={p.vertices.join(" ")} />
        ))}
      </g>
    </svg>
  );
});

const noMotion = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
/** The stage grows out of the Trình chiếu button and shrinks back into it (transform and opacity only). */
function animateStage(d: HTMLDialogElement | null, r: DOMRect | null, rev: boolean, done?: () => void) {
  if (!d || !r || noMotion()) {
    done?.();
    return;
  }
  d.getAnimations().forEach((a) => a.cancel());
  const sx = Math.max(0.05, r.width / innerWidth),
    sy = Math.max(0.05, r.height / innerHeight);
  d.style.transformOrigin = "0 0";
  const a = d.animate(
    [
      { transform: `translate(${r.left}px, ${r.top}px) scale(${sx}, ${sy})`, opacity: 0.2 },
      { transform: "none", opacity: 1 },
    ],
    {
      duration: rev ? 220 : 320,
      easing: "cubic-bezier(.22,1,.36,1)",
      direction: rev ? "reverse" : "normal",
      fill: rev ? "forwards" : "none",
    },
  );
  a.onfinish = () => done?.();
}
export default function Present({ plan }: { plan: Plan }) {
  const { input, inputName, plans, setSelectedId, validating, validateError } = useApp();
  const dialog = useRef<HTMLDialogElement>(null);
  const [open, show] = useState(false);
  const [index, select] = useState(0);
  const [focus, highlight] = useState("");
  const [labels, showLabels] = useState(true);
  const [patterns, showPatterns] = useState(false);
  const origin = useRef<DOMRect | null>(null);
  const opener = useRef<HTMLElement | null>(null);
  const closeStage = () => {
    const d = dialog.current;
    if (!d) return;
    animateStage(d, origin.current, true, () => d.close());
  };
  const [dir, setDir] = useState<"l" | "r" | "">("");
  const list = useRef<HTMLDivElement>(null);
  const go = (i: number) => {
    const n = plan.markers.length;
    const t = Math.max(0, Math.min(n - 1, i));
    if (t === index) return;
    setDir(t > index ? "r" : "l");
    highlight("");
    select(t);
  };
  useEffect(() => {
    list.current
      ?.querySelector<HTMLElement>('[aria-pressed="true"]')
      ?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [index, plan.id, open]);
  const onKeys = (e: React.KeyboardEvent) => {
    if ((e.target as HTMLElement).closest("input,textarea,select")) return;
    if (e.key === "ArrowRight" || e.key === "PageDown") {
      go(index + 1);
      e.preventDefault();
    } else if (e.key === "ArrowLeft" || e.key === "PageUp") {
      go(index - 1);
      e.preventDefault();
    } else if (e.key === "Home") {
      go(0);
      e.preventDefault();
    } else if (e.key === "End") {
      go(plan.markers.length - 1);
      e.preventDefault();
    } else if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      const k = plans.findIndex((p) => p.id === plan.id) + (e.key === "ArrowDown" ? 1 : -1);
      const t = plans[k];
      if (t) {
        setDir("");
        highlight("");
        select(0);
        setSelectedId(t.id);
      }
      e.preventDefault();
    }
  };
  const m = plan.markers[index] ?? plan.markers[0];
  const metrics = plan.metrics;
  if (!input || !m) return null;
  const tools = (
    <>
      <button
        className="vbtn"
        aria-pressed={labels}
        title="Nhãn chi tiết"
        aria-label="Nhãn chi tiết"
        onClick={() => showLabels(!labels)}
      >
        <Tags size={18} />
      </button>
      <button
        className="vbtn"
        aria-pressed={patterns}
        title="Hoa văn theo cỡ"
        aria-label="Hoa văn theo cỡ"
        onClick={() => showPatterns(!patterns)}
      >
        <Blend size={18} />
      </button>
    </>
  );
  return (
    <>
      <button
        className="btn btn-sm"
        onClick={(e) => {
          opener.current = e.currentTarget;
          origin.current = e.currentTarget.getBoundingClientRect();
          show(true);
          const d = dialog.current;
          d?.showModal();
          animateStage(d, origin.current, false);
        }}
      >
        <Presentation size={15} />
        Trình chiếu
      </button>
      <dialog
        className="stage"
        ref={dialog}
        onClose={() => {
          show(false);
          highlight("");
          setDir("");
          opener.current?.focus();
        }}
        onCancel={(e) => {
          e.preventDefault();
          closeStage();
        }}
        onKeyDown={onKeys}
        aria-label="Trình chiếu kế hoạch cắt"
      >
        {open && (
          <>
            <div className="stage-heading">
              <img src="/images/nep.svg?v=2" width="80" alt="Nếp" />
              <h2>Đơn {inputName}</h2>
              <span className="mr-auto font-semibold">
                {validating.has(plan.id) ? (
                  "Đang kiểm tra…"
                ) : validateError ? (
                  "Chưa xác minh"
                ) : plan.validation.ok ? (
                  <span className="studio-valid">
                    <Check size={16} /> Hợp lệ
                  </span>
                ) : (
                  <span className="text-bad">{plan.validation.errors.length} lỗi</span>
                )}
              </span>
              <button
                className="btn studio-save"
                title="Xuất sơ đồ đầy đủ dạng SVG"
                aria-label="Xuất SVG"
                onClick={() =>
                  download(
                    safeName(inputName + "_" + plan.id + "_SD" + m.marker_id) + ".svg",
                    markerSvg(m, input.W, { labels }),
                    "image/svg+xml",
                  )
                }
              >
                <Download size={16} /> SVG
              </button>
              <button className="btn" onClick={closeStage}>
                <X size={16} />
                Đóng
              </button>
            </div>
            <div className="stage-plans">
              {plans.map((p) => (
                <button
                  key={p.id}
                  aria-pressed={plan.id === p.id}
                  onClick={() => {
                    highlight("");
                    select(0);
                    setSelectedId(p.id);
                  }}
                >
                  {planLabel(p, plans)}
                </button>
              ))}
            </div>
            <div className="stage-work">
              <div
                key={plan.id}
                ref={list}
                className="marker-list"
                role="group"
                aria-label="Chọn sơ đồ (phím mũi tên trái và phải)"
              >
                {plan.markers.map((a, i) => (
                  <button key={a.marker_id} aria-pressed={a === m} onClick={() => go(i)}>
                    <b>{String(a.marker_id).padStart(2, "0")}</b>
                    <MarkerStrip marker={a} width={input.W} />
                    <span className="sr-only">
                      Sơ đồ {a.marker_id} · {fmt(a.length_mm / 1000)} m
                    </span>
                  </button>
                ))}
              </div>
              <div className="stage-sheet">
                <section key={index} className={"stage-board" + (dir ? " slide-" + dir : "")}>
                  <div className="stage-legend">
                    <strong>Sơ đồ {String(m.marker_id).padStart(2, "0")}</strong>
                    <span className="studio-dim">
                      {fmt(m.length_mm / 1000)} × {fmt(input.W / 1000)} m
                    </span>
                    <span className="studio-count">
                      {m.placements.length} chi tiết · {sum(m.spreads)} lớp
                    </span>
                    <span className="stage-hint" aria-hidden>
                      ← → đổi sơ đồ · ↑ ↓ đổi phương án
                    </span>
                    <span className="sr-only" role="status" aria-live="polite">
                      Sơ đồ {m.marker_id} trên {plan.markers.length}
                    </span>
                  </div>
                  <MarkerViewer
                    key={plan.id + "/" + index}
                    placements={m.placements}
                    W={input.W}
                    length={m.length_mm}
                    colorBy="size"
                    presentation
                    sideTools={tools}
                    patterns={patterns}
                    highlightSize={focus}
                    labels={labels}
                    className="stage-canvas"
                  />
                </section>
                <div className="stage-foot">
                  <div className="size-filters">
                    {sortSizes(Object.keys(m.counts))
                      .filter((s) => m.counts[s])
                      .map((s) => {
                        const n = m.counts[s];
                        return (
                          <button
                            key={s}
                            title={"Làm nổi bật cỡ " + s}
                            aria-pressed={focus === s}
                            onClick={() => highlight(focus === s ? "" : s)}
                          >
                            <i style={{ background: wash(sizeInk(s)), boxShadow: `inset 0 0 0 1.5px ${sizeInk(s)}` }} />
                            {s} × {n}
                          </button>
                        );
                      })}
                  </div>
                </div>
              </div>
            </div>
            <div className="stats stats-marker" data-testid="stage-marker-stats">
              <div>
                Hiệu suất sơ đồ {String(m.marker_id).padStart(2, "0")}
                <b>{fmt(m.efficiency)}%</b>
              </div>
              <div>
                Chiều dài sơ đồ<b>{fmt(m.length_mm / 1000)} m</b>
              </div>
              <div>
                Số lớp / Bàn trải
                <b>
                  {sum(m.spreads)} / {m.spreads.length}
                </b>
              </div>
              <div>
                Vải cho sơ đồ này<b>{fmt((m.length_mm / 1000) * sum(m.spreads))} m</b>
              </div>
            </div>
            <div className="stats stats-order">
              <div>
                Hiệu suất cả đơn<b>{fmt(metrics.efficiency)}%</b>
              </div>
              <div>
                Tổng vải cả đơn<b>{fmt(metrics.total_fabric_m)} m</b>
              </div>
              <div>
                Định mức cả đơn<b>{fmt(metrics.consumption_avg_m, 4)} m/sp</b>
              </div>
              <div>
                Tổng sơ đồ / Bàn trải
                <b>
                  {metrics.n_markers} / {metrics.n_spreads}
                </b>
              </div>
            </div>
          </>
        )}
      </dialog>
    </>
  );
}
