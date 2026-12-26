import { useEffect, useState } from "react";
import { Check, ChevronLeft, ChevronRight, ShieldCheck, TriangleAlert } from "lucide-react";
import { useApp } from "../store";
import { sizeColor } from "../colors";
import { sizesOf } from "../geometry";
import { produced, sum } from "../metrics";
import type { Plan } from "../types";
import { AnimatedNumber, fmt, fmtInt } from "./ui";
import { MarkerViewer } from "./MarkerViewer";
import "./insights.css";

export function PlanSummary({plan}: {plan: Plan}) {
  const { input, validating, validateError } = useApp(); const [on, setOn] = useState(false);
  useEffect(() => { const r = requestAnimationFrame(() => setOn(true)); return () => cancelAnimationFrame(r); }, []);
  if (!input) return null;
  const m = plan.metrics;
  const sizes = sizesOf(input);
  const made = produced(plan.markers, sizes);
  const shown = sizes.filter(s => made[s] || input.order[s]);
  const exact = shown.every(s => made[s] === (input.order[s] || 0));
  const requested = sum(shown.map(s => input.order[s] || 0));
  const maximum = Math.max(1,...shown.flatMap(s => [input.order[s] || 0,made[s]]));
  return <div className="plan-summary">
    <div className="fabric-chart">
      <div className="output-title"><h3>Hiệu suất sử dụng vải</h3><span>{fmt(m.consumption_avg_m,4)} m/sp</span></div>
      <div className="balance"><strong data-vt-eff><AnimatedNumber value={m.efficiency} decimals={2} suffix="%" /></strong><b><AnimatedNumber value={m.total_fabric_m} decimals={2} suffix=" m" /></b></div>
      <div className="cloth-bar" aria-hidden>
        <div style={{width: on ? Math.max(0, Math.min(100, m.efficiency))+"%" : "0%"}}/>
      </div>
      <div className="balance-key">
        <span>Vải dùng <b><AnimatedNumber value={m.total_fabric_m - m.waste_m} decimals={2} suffix=" m" /></b></span>
        <span>Vải thừa <b><AnimatedNumber value={m.waste_m} decimals={2} suffix=" m" /></b></span>
      </div>
    </div>
    <div className="output-chart">
      <div className="output-title">
        <h3>Sản lượng theo cỡ</h3>
        <b className={exact ? "text-good" : "text-bad"}>{exact && <Check size={16}/>} <AnimatedNumber value={sum(Object.values(made))} /> / {fmtInt(requested)} sp</b>
      </div>
      {shown.map(s => {
        const order = input.order[s] || 0;
        return <div className="size-line" key={s}>
          <b>{s}</b>
          <div className="plot-track">
            <div style={{width: on ? made[s]/maximum*100+"%" : "0%",background:sizeColor(s)}}/>
            <i style={{left:order/maximum*100+"%"}}/>
          </div>
          <span className={made[s] !== order ? "text-bad" : ""}><AnimatedNumber value={made[s]} /> / {fmtInt(order)}</span>
        </div>;
      })}
      <div className="output-note">
        <span>Đã xếp / Đặt hàng</span>
        {validating.has(plan.id) ? "Đang kiểm tra…" : validateError ? "Chưa xác minh" :
          plan.validation.ok ? <b className="text-good"><ShieldCheck size={15}/>Hợp lệ</b> :
          <b className="text-bad"><TriangleAlert size={15}/>{plan.validation.errors.length} lỗi</b>}
      </div>
    </div>
  </div>;
}

const views = ["Vải thêm", "Sơ đồ", "Bàn trải"] as const;
export function PlanInsights({plan}: {plan: Plan}) {
  const { plans, setSelectedId, input, edited } = useApp();
  const [view,setView] = useState<typeof views[number]>("Vải thêm");
  const [position,setPosition] = useState(0);
  if (!input || !plans.length) return null;
  const minimum = Math.min(...plans.map(p => p.metrics.total_fabric_m));
  const values = plans.map(({metrics:m}) => view === "Vải thêm" ? m.total_fabric_m-minimum : view === "Sơ đồ" ? m.n_markers : m.n_spreads);
  const max = Math.max(...values);
  const index = position < plan.markers.length ? position : 0;
  const marker = plan.markers[index];
  const fabric = marker ? marker.length_mm * sum(marker.spreads) / 1000 : 0;
  return <div className="insights">
    <div className="compare-plot">
      <div className="plot-title">
        <h3>So sánh phương án</h3>
        <div role="group" aria-label="Chỉ tiêu so sánh">
          {views.map(v => <button key={v} aria-pressed={view === v} onClick={() => setView(v)}>{v}</button>)}
        </div>
      </div>
      {view === "Vải thêm" && <p>So với mức thấp nhất {fmt(minimum)} m</p>}
      {plans.map((p,i) => <button key={p.id} className="plot-row" aria-pressed={plan.id === p.id}
        onClick={() => {setPosition(0); setSelectedId(p.id);}}>
        <span>{p.name}{edited.has(p.id) && " · Đã chỉnh"}{!p.validation.ok && " · Có lỗi"}</span>
        <b>{view === "Vải thêm" ? (values[i] === 0 ? "Ít nhất" : values[i] < .005 ? "< 0,01 m" : "+" + fmt(values[i]) + " m") : fmtInt(values[i])}</b>
        <div className="plot-track"><div style={{width:(max ? values[i]/max*100 : 0)+"%"}}/></div>
      </button>)}
    </div>
    {marker && <div className="plot-preview">
      <div className="plot-title">
        <h3>Sơ đồ {marker.marker_id} <span>· {fmt(marker.efficiency)}%</span></h3>
        <div className="marker-step">
          <button aria-label="Sơ đồ trước" disabled={!index} onClick={() => setPosition(index-1)}><ChevronLeft size={17}/></button>
          {index+1} / {plan.markers.length}
          <button aria-label="Sơ đồ tiếp theo" disabled={index+1 >= plan.markers.length} onClick={() => setPosition(index+1)}><ChevronRight size={17}/></button>
        </div>
      </div>
      <MarkerViewer key={plan.id + "/" + index} placements={marker.placements} W={input.W} length={marker.length_mm}
        colorBy="size" presentation compact labels={false} className="vt-marker-target h-[210px] rounded-md" />
      <div className="plot-caption"><span>{fmt(marker.length_mm/1000,3)} m × {sum(marker.spreads)} lớp</span><b>{fmt(fabric)} m vải</b></div>
    </div>}
  </div>;
}
