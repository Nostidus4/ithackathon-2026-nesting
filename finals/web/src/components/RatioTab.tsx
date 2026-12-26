import { useMemo, useState } from "react";
import { Download, Play } from "lucide-react";
import { useApp } from "../store";
import { sizesOf } from "../geometry";
import { download, markerDxf, markerSvg, safeName } from "../exporters";
import { sizeColor } from "../colors";
import { MarkerViewer } from "./MarkerViewer";
import { Badge, Seg, fmt } from "./ui";
import { sum } from "../metrics";

export function RatioTab() {
  const { input, inputName, buildRequest, ratioJob, limitErrors, settings } = useApp();
  const [auto, setAuto] = useState(true); const [vals, setVals] = useState<Record<string, string>>({});
  const [colorBy, setColorBy] = useState<"size" | "set">("size");
  const sizes = useMemo(() => (input ? sizesOf(input).filter((s) => (input.order[s] || 0) > 0) : []), [input]);
  const nums = sizes.map((s) => { const t = (vals[s] ?? "").trim(); const n = t === "" ? 0 : Number(t); return { s, n, bad: t !== "" && (!Number.isInteger(n) || n < 0) }; });
  const total = sum(nums.map((x) => x.n)); const anyBad = nums.some((x) => x.bad);
  const maxSets = !settings.limits.max_sets.auto ? Number(settings.limits.max_sets.value) : null;
  const err = !input ? "Hãy nạp dữ liệu đầu vào ở cột bên trái." : Object.keys(limitErrors).length ? "Giá trị giới hạn chưa hợp lệ." : !auto && anyBad ? "Số bộ phải là số nguyên không âm." : !auto && total < 1 ? "Nhập ít nhất 1 bộ cho một cỡ." : !auto && maxSets && total > maxSets ? `Tổng ${total} bộ vượt giới hạn ${maxSets} bộ trên một sơ đồ.` : null;
  const run = () => { const c = auto ? null : Object.fromEntries(nums.map((x) => [x.s, x.n])); const r = buildRequest("marker", { counts: c, time_budget_s: 30 }); if (r) void ratioJob.start(r); };
  const st = ratioJob.state; const plan = st?.status === "done" ? st.plans[0] : undefined; const m = plan?.markers[0];
  return (
    <div className="space-y-4">
      <div className="card p-4">
        <div className="mb-3 flex flex-wrap items-center gap-3"><h2 className="text-[15px] font-semibold">Giác sơ đồ theo tỷ lệ cỡ</h2>
          <Seg value={auto ? "auto" : "manual"} options={[{ v: "manual", label: "Tôi nhập số bộ" }, { v: "auto", label: "Phần mềm gợi ý" }]} onChange={(v) => setAuto(v === "auto")} /></div>
        <p className="mb-3 max-w-3xl text-[13px] text-muted">{auto ? "Phần mềm tự đề xuất số bộ của từng cỡ trên một sơ đồ, rồi giác và cho biết chiều dài, hiệu suất." : "Nhập số bộ của từng cỡ trên một sơ đồ. Phần mềm giác sơ đồ và cho biết chiều dài, hiệu suất."} Chiều hướng và giới hạn lấy theo cài đặt ở cột bên trái.</p>
        {!auto && (
          <div className="mb-3 flex flex-wrap gap-3">
            {nums.map((x) => (
              <div key={x.s}><label className="mb-0.5 block text-[12px] text-muted" htmlFor={"cnt-" + x.s}><span className="mr-1 inline-block h-2 w-2" style={{ background: sizeColor(x.s) }} />Số bộ cỡ {x.s}</label>
                <input id={"cnt-" + x.s} className={"field num w-24 font-mono " + (x.bad ? "border-bad" : "")} inputMode="numeric" placeholder="0" value={vals[x.s] ?? ""} onChange={(e) => setVals({ ...vals, [x.s]: e.target.value })} /></div>))}
            <div className="self-end pb-1.5 text-[13px] text-muted">Tổng: <b className="text-fg">{total}</b> bộ</div>
          </div>)}
        <div className="flex items-center gap-3"><button className="btn btn-primary" onClick={run} disabled={!!err || ratioJob.busy} data-testid="run-ratio"><Play size={14} fill="currentColor" />{ratioJob.busy ? "Đang giác..." : "Giác sơ đồ"}</button>{err && <span className="text-[13px] text-muted">{err}</span>}</div>
      </div>
      {ratioJob.error && <div className="rounded border border-bad/50 bg-bad-soft p-3 text-[13px] text-bad" role="alert">{ratioJob.error}</div>}
      {st && (st.status === "error" || st.status === "infeasible") && <div className="rounded border border-bad/50 bg-bad-soft p-3 text-[13px] text-bad" role="alert"><b>Không giác được: </b>{st.error}</div>}
      {ratioJob.busy && <div className="card p-3 text-[13px]">{st?.phase || "Đang gửi yêu cầu..."} ({Math.round((st?.progress ?? 0) * 100)}%)</div>}
      {plan && m && input && (
        <div className="card" data-testid="ratio-result">
          <div className="flex flex-wrap items-center gap-x-6 gap-y-2 border-b border-line px-4 py-3">
            <div><div className="text-[12px] text-muted">Số bộ trên sơ đồ</div><div className="num text-[15px] font-semibold">{sizesOf(input).filter((s) => (m.counts[s] || 0) > 0).map((s) => `${s}: ${m.counts[s]}`).join(" · ")}</div></div>
            <div><div className="text-[12px] text-muted">Chiều dài sơ đồ</div><div className="num text-[22px] font-semibold leading-tight">{fmt(m.length_mm / 1000)} <span className="text-[13px] font-normal text-muted">m</span></div></div>
            <div><div className="text-[12px] text-muted">Hiệu suất</div><div className="num text-[22px] font-semibold leading-tight">{fmt(m.efficiency)} <span className="text-[13px] font-normal text-muted">%</span></div></div>
            <div><div className="text-[12px] text-muted">Số chi tiết</div><div className="num text-[15px] font-semibold">{m.placements.length}</div></div>
            <div>{plan.validation.ok ? <Badge kind="good">Hợp lệ</Badge> : <Badge kind="bad">Không hợp lệ ({plan.validation.errors.length} lỗi)</Badge>}</div>
            <div className="ml-auto flex flex-wrap items-center gap-1.5">
              <Seg size="sm" value={colorBy} options={[{ v: "size", label: "Màu theo cỡ" }, { v: "set", label: "Màu theo bộ" }]} onChange={setColorBy} />
              <button className="btn btn-sm" onClick={() => download(safeName(inputName + "_tyle") + ".svg", markerSvg(m, input.W, { colorBy }), "image/svg+xml")}><Download size={13} />SVG</button>
              <button className="btn btn-sm" onClick={() => download(safeName(inputName + "_tyle") + ".dxf", markerDxf(m, input.W), "application/dxf")}><Download size={13} />DXF</button>
            </div>
          </div>
          {!plan.validation.ok && <ul className="list-disc space-y-0.5 border-b border-line bg-bad-soft px-8 py-2 text-[13px] text-bad">{plan.validation.errors.slice(0, 6).map((e, i) => <li key={i}>{e.message}</li>)}</ul>}
          <MarkerViewer className="h-[340px] border-0" placements={m.placements} W={input.W} length={m.length_mm} colorBy={colorBy} labels compact={false} fitKey={st?.job_id} />
        </div>)}
    </div>
  );
}
