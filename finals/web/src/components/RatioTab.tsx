import { numOrNull, parseNum } from "../numParse";
import { useEffect, useMemo, useRef, useState } from "react";
import { Download, Play, Square, Wand2, Trash2, Minus, Plus } from "lucide-react";
import { LOST_TEXT } from "../jobs";
import clsx from "clsx";
import { useApp } from "../store";
import { sizesOf } from "../geometry";
import { download, markerDxf, markerSvg, safeName } from "../exporters";
import { sizeInk } from "../colors";
import { setsTight } from "../sizeLabel";
import { MarkerViewer } from "./MarkerViewer";
import { Badge, Progress, Seg, fmt } from "./ui";
import { sum } from "../metrics";
import type { Mix, Plan, SizeName } from "../types";

interface Run {
  id: string;
  label: string;
  auto: boolean;
  counts: Record<SizeName, number>;
  plan: Plan;
  mixes: Mix[] | null;
  t: number;
}
const mixText = (c: Record<SizeName, number>, sizes: SizeName[]) =>
  sizes
    .filter((s) => (c[s] || 0) > 0)
    .map((s) => setsTight(s, c[s]))
    .join(" + ");

/** What the tab remembers while the user is on another tab (module scope: the tab itself unmounts). Reset when another input is loaded. */
const KEEP: {
  input: unknown;
  auto: boolean;
  vals: Record<string, string>;
  runs: Run[];
  shown: string | null;
  colorBy: "size" | "set";
  budget: number;
} = { input: null, auto: true, vals: {}, runs: [], shown: null, colorBy: "size", budget: 30 };

export function RatioTab() {
  const { input, inputName, buildRequest, ratioJob, limitErrors, settings } = useApp();
  const same = KEEP.input === input;
  const [auto, setAuto] = useState(same ? KEEP.auto : true);
  const [vals, setVals] = useState<Record<string, string>>(same ? KEEP.vals : {});
  const [colorBy, setColorBy] = useState<"size" | "set">(same ? KEEP.colorBy : "size");
  const [runs, setRuns] = useState<Run[]>(same ? KEEP.runs : []);
  const [shown, setShown] = useState<string | null>(same ? KEEP.shown : null);
  const [budget, setBudget] = useState(KEEP.budget);
  const first = useRef(true);
  useEffect(() => {
    Object.assign(KEEP, { input, auto, vals, runs, shown, colorBy, budget });
  }, [input, auto, vals, runs, shown, colorBy, budget]);
  const nextAuto = useRef(true);
  const sizes = useMemo(() => (input ? sizesOf(input).filter((s) => (input.order[s] || 0) > 0) : []), [input]);
  useEffect(() => {
    // "2 bộ S, 3 bộ M" typed to the assistant: fill the boxes (the assistant asks first and only then sends this event)
    const h = (e: Event) => {
      const d = (e as CustomEvent<Record<string, number>>).detail || {};
      setVals(Object.fromEntries(sizes.map((s) => [s, String(d[s] ?? 0)])));
      setAuto(false);
    };
    window.addEventListener("assistant:sets", h);
    return () => window.removeEventListener("assistant:sets", h);
  }, [sizes]);
  const nums = sizes.map((s) => {
    const t = (vals[s] ?? "").trim();
    const r = t === "" ? { value: 0 } : parseNum(t, { integer: true, min: 0, max: 1000 });
    const n = "value" in r ? r.value : 0;
    return { s, n, bad: !("value" in r) };
  });
  const total = sum(nums.map((x) => x.n));
  const anyBad = nums.some((x) => x.bad);
  const maxSets = !settings.limits.max_sets.auto ? numOrNull(settings.limits.max_sets.value) : null;
  const err = !input
    ? "Hãy nạp dữ liệu đầu vào trong bảng điều khiển."
    : Object.keys(limitErrors).length
      ? "Giá trị giới hạn chưa hợp lệ."
      : !auto && anyBad
        ? "Số bộ phải là số nguyên không âm."
        : !auto && total < 1
          ? "Nhập ít nhất 1 bộ cho một cỡ."
          : !auto && maxSets && total > maxSets
            ? `Tổng ${total} bộ vượt giới hạn ${maxSets} bộ trên một sơ đồ.`
            : null;
  const run = () => {
    const c = auto ? null : Object.fromEntries(nums.map((x) => [x.s, x.n]));
    const r = buildRequest("marker", { counts: c, time_budget_s: budget });
    if (r) {
      nextAuto.current = auto;
      void ratioJob.start(r);
    }
  };
  const st = ratioJob.state;
  // keep every finished run so typed and proposed counts can be compared side by side
  useEffect(() => {
    if (!st || st.status !== "done" || !st.plans[0]) return;
    setRuns((rs) => {
      if (rs.some((r) => r.id === st.job_id)) return rs;
      const m = st.plans[0].markers[0];
      const wasAuto = st.mixes ? st.mixes.length > 0 : nextAuto.current; // a reopened run knows what it was from its own data
      return [
        ...rs,
        {
          id: st.job_id,
          label: wasAuto ? "Phần mềm đề xuất" : "Tôi nhập",
          auto: wasAuto,
          counts: m.counts,
          plan: st.plans[0],
          mixes: st.mixes ?? null,
          t: Date.now(),
        },
      ];
    });
    setShown(st.job_id);
  }, [st]);
  useEffect(() => {
    if (first.current) {
      first.current = false;
      if (same) return;
    }
    setRuns([]);
    setShown(null);
    setVals({});
  }, [input]); // a new input starts a new comparison
  const cur = runs.find((r) => r.id === shown) ?? runs[runs.length - 1];
  const lastAuto = [...runs].reverse().find((r) => r.auto);
  const useProposal = () => {
    if (!lastAuto) return;
    setVals(Object.fromEntries(sizes.map((s) => [s, String(lastAuto.counts[s] || 0)])));
    setAuto(false);
  };
  const plan = cur?.plan;
  const m = plan?.markers[0];
  const perSet = (r: Run) => r.plan.markers[0].length_mm / Math.max(1, sum(Object.values(r.plan.markers[0].counts)));
  const ref = lastAuto ?? runs[0];
  const live = ratioJob.busy ? st?.preview : null;
  return (
    <div className="space-y-4">
      <div className="ratio-form">
        <h2>Giác theo tỷ lệ cỡ</h2>
        <Seg
          value={auto ? "auto" : "manual"}
          options={[
            { v: "manual", label: "Tự nhập" },
            { v: "auto", label: "Tự động" },
          ]}
          onChange={(v) => setAuto(v === "auto")}
        />
        <p>
          {auto
            ? "Phần mềm giác thử nhiều tỷ lệ phối cỡ trên một sơ đồ và chọn tỷ lệ tốn ít vải nhất cho mỗi bộ."
            : "Chọn số bộ của từng cỡ trên một sơ đồ."}
        </p>
        {input && (
          <p className="!mt-1 text-[12.5px] text-muted" data-testid="ratio-explain">
            {auto ? (
              <>
                Số dưới đây là tổng đặt hàng của từng cỡ, chỉ để tham khảo; nó không phải số bộ sẽ giác. Số bộ trên sơ
                đồ do phần mềm chọn
                {maxSets ? (
                  <>, và không được vượt giới hạn {maxSets} bộ/sơ đồ ở bên trái</>
                ) : (
                  <>; muốn khống chế, đặt “Số bộ tối đa / sơ đồ” ở mục Giới hạn bên trái</>
                )}
                .
              </>
            ) : (
              <>
                Số trong ô là số bộ (mỗi bộ gồm đủ chi tiết của một cỡ) đặt lên cùng một sơ đồ
                {maxSets ? <>; tổng không được vượt {maxSets} bộ theo giới hạn bên trái</> : null}.
              </>
            )}
          </p>
        )}
        {input && (
          <div className="counts nep-rise" key={auto ? "auto" : "manual"} style={{ ["--i" as string]: 0 }}>
            {nums.map((x) => {
              const count = x.bad ? 0 : x.n;
              const change = (n: number) => setVals({ ...vals, [x.s]: String(n) });
              return (
                <div key={x.s}>
                  <label htmlFor={auto ? undefined : "cnt-" + x.s}>
                    <i style={{ background: sizeInk(x.s) }} />
                    {x.s}
                  </label>
                  {auto ? (
                    <strong>
                      {input.order[x.s]} <small>sp</small>
                    </strong>
                  ) : (
                    <div className="count-input">
                      <button aria-label={"Giảm cỡ " + x.s} disabled={!count} onClick={() => change(count - 1)}>
                        <Minus size={16} />
                      </button>
                      <input
                        id={"cnt-" + x.s}
                        className={x.bad ? "text-bad" : ""}
                        inputMode="numeric"
                        placeholder="0"
                        value={vals[x.s] ?? ""}
                        onChange={(e) => setVals({ ...vals, [x.s]: e.target.value })}
                      />
                      <button aria-label={"Tăng cỡ " + x.s} onClick={() => change(count + 1)}>
                        <Plus size={16} />
                      </button>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
        {!auto && input && !anyBad && (
          <div className="mb-4 text-muted">
            Tổng <b className="text-fg">{total}</b> bộ
          </div>
        )}
        <div className="flex flex-wrap items-center gap-3">
          <button className="btn btn-primary" onClick={run} disabled={!!err || ratioJob.busy} data-testid="run-ratio">
            <Play size={14} fill="currentColor" />
            {ratioJob.busy ? "Đang giác..." : "Giác sơ đồ"}
          </button>
          {ratioJob.busy && (
            <button
              className="btn"
              onClick={() => void ratioJob.stop()}
              disabled={ratioJob.stopping || st?.status === "queued"}
              data-testid="stop-ratio"
            >
              <Square size={13} />
              {ratioJob.stopping ? "Đang dừng..." : "Dừng sớm"}
            </button>
          )}
          {lastAuto && !ratioJob.busy && (
            <button
              className="btn"
              onClick={useProposal}
              data-testid="use-proposal"
              title="Điền số bộ đề xuất vào các ô nhập để chỉnh và so sánh"
            >
              <Wand2 size={14} />
              Dùng tỷ lệ đề xuất ({mixText(lastAuto.counts, sizes)})
            </button>
          )}
          <div className="ml-auto flex items-center gap-2 text-[13px] text-muted">
            <span>Chạy tối đa</span>
            <Seg
              size="sm"
              label="Thời gian chạy"
              value={budget}
              options={[
                { v: 15, label: "15 giây" },
                { v: 30, label: "30 giây" },
                { v: 60, label: "1 phút" },
                { v: 120, label: "2 phút" },
              ]}
              onChange={setBudget}
            />
          </div>
          {err && <span className="basis-full text-[13px] text-muted">{err}</span>}
        </div>
      </div>
      {ratioJob.reconnecting && (
        <div className="rounded border border-warn/50 bg-warn-soft p-2 text-[13px] text-warn" role="status">
          {LOST_TEXT}...
        </div>
      )}
      {ratioJob.error && (
        <div className="rounded border border-bad/50 bg-bad-soft p-3 text-[13px] text-bad" role="alert">
          {ratioJob.error}
        </div>
      )}
      {st && (st.status === "error" || st.status === "infeasible") && (
        <div className="rounded border border-bad/50 bg-bad-soft p-3 text-[13px] text-bad" role="alert">
          <b>Không giác được: </b>
          {st.error}
        </div>
      )}
      {ratioJob.busy && (
        <div className="space-y-2" data-testid="ratio-busy" role="status">
          <Progress value={st?.progress ?? 0} label="Tiến độ giác" indeterminate={st?.status === "queued"} />
          <div className="flex flex-wrap items-baseline justify-between gap-x-4 text-[13px]">
            {st?.status === "queued" ? (
              <span data-testid="queue-note">
                <b>Đang xếp hàng:</b> còn {st.ahead ?? 0} lượt tính chạy trước. Máy chủ chỉ tính một lượt một lúc để mỗi
                lượt dùng hết sức máy.
              </span>
            ) : (
              <>
                <span>
                  <b>{st?.phase || "Đang gửi yêu cầu..."}</b>{" "}
                  <span className="num text-muted">
                    {Math.round((st?.progress ?? 0) * 100)}% · {Math.round(st?.elapsed_s ?? 0)} / {budget} giây
                  </span>
                </span>
                {live && (
                  <span className="num text-muted">
                    Sơ đồ tốt nhất hiện có: {mixText(live.counts, sizes)}, dài{" "}
                    <b className="text-fg">{fmt(live.length_mm / 1000)} m</b>, hiệu suất{" "}
                    <b className="text-fg">{fmt(live.efficiency)}%</b>
                  </span>
                )}
              </>
            )}
          </div>
          {live && input && (
            <div className="overflow-hidden rounded-md shadow-[var(--shadow-card)]">
              <MarkerViewer
                className="h-[clamp(240px,40vh,460px)] border-0"
                placements={live.placements}
                W={input.W}
                length={live.length_mm}
                colorBy={colorBy}
                labels={false}
                compact
                presentation
                fitKey={"live" + st?.job_id}
              />
            </div>
          )}
        </div>
      )}
      {cur && cur.mixes && cur.mixes.length > 0 && input && (
        <div className="card p-4" data-testid="mix-table">
          <h3 className="h-sec mb-1">Vì sao chọn tỷ lệ {mixText(cur.counts, sizes)}</h3>
          <p className="mb-2 max-w-3xl text-[13px] text-muted">
            Đây là các tỷ lệ cỡ mà phần mềm đã giác thật trong lần chạy này, xếp theo hiệu suất giảm dần (hiệu suất cao
            hơn nghĩa là ít vải hơn cho mỗi bộ). Số liệu là kết quả sau lần giác thăm dò; sơ đồ được chọn còn được nén
            thêm nên kết quả cuối có thể tốt hơn con số ở đây.
          </p>
          <table className="tbl">
            <thead>
              <tr>
                <th>Tỷ lệ cỡ</th>
                <th>Số bộ</th>
                <th>Dài (m)</th>
                <th>Hiệu suất (%)</th>
                <th>Vải mỗi bộ (mm)</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {cur.mixes.slice(0, 12).map((x, i) => (
                <tr key={i} className={clsx(x.chosen && "bg-accent-soft font-semibold")}>
                  <td>{mixText(x.counts, sizes)}</td>
                  <td className="num">{x.sets}</td>
                  <td className="num">{fmt(x.length_mm / 1000, 3)}</td>
                  <td className="num">{fmt(x.efficiency)}</td>
                  <td className="num">{fmt(x.mm_per_set, 1)}</td>
                  <td>{x.chosen && <Badge kind="info">Đã chọn</Badge>}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {cur.mixes.length > 12 && (
            <div className="mt-1 text-[12px] text-muted">Hiển thị 12 trên {cur.mixes.length} tỷ lệ đã giác.</div>
          )}
        </div>
      )}
      {runs.length > 1 && input && (
        <div className="card p-4" data-testid="compare-table">
          <div className="mb-1 flex items-center justify-between">
            <h3 className="h-sec">So sánh các lần giác</h3>
            <button
              className="btn btn-sm"
              onClick={() => {
                setRuns([]);
                setShown(null);
              }}
            >
              <Trash2 size={13} />
              Xóa lịch sử
            </button>
          </div>
          <table className="tbl">
            <thead>
              <tr>
                <th>Lần</th>
                <th>Nguồn</th>
                <th>Số bộ</th>
                <th>Dài (m)</th>
                <th>Hiệu suất (%)</th>
                <th>Vải mỗi bộ (mm)</th>
                <th>So với đề xuất</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {runs.map((r, i) => {
                const mk = r.plan.markers[0];
                const d = ref && r !== ref ? ((perSet(r) - perSet(ref)) / perSet(ref)) * 100 : null;
                return (
                  <tr key={r.id} className={clsx(r === cur && "bg-accent-soft")}>
                    <td className="num">{i + 1}</td>
                    <td>{r.label}</td>
                    <td className="num">{mixText(r.counts, sizes)}</td>
                    <td className="num">{fmt(mk.length_mm / 1000, 3)}</td>
                    <td className="num">{fmt(mk.efficiency)}</td>
                    <td className="num">{fmt(perSet(r), 1)}</td>
                    <td className={clsx("num", d !== null && (d < -0.005 ? "text-good" : d > 0.005 ? "text-bad" : ""))}>
                      {d === null ? "mốc" : `${d > 0 ? "+" : ""}${fmt(d)}% vải/bộ`}
                    </td>
                    <td>
                      <button className="btn btn-sm" onClick={() => setShown(r.id)} disabled={r === cur}>
                        Xem
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      {plan && m && input && (
        <div className="card" data-testid="ratio-result">
          <div className="flex flex-wrap items-center gap-x-6 gap-y-2 border-b border-line px-4 py-3">
            <div>
              <div className="text-[12px] text-muted">Số bộ trên sơ đồ</div>
              <div className="num text-[15px] font-semibold">
                {sizesOf(input)
                  .filter((s) => (m.counts[s] || 0) > 0)
                  .map((s) => `${s}: ${m.counts[s]}`)
                  .join(" · ")}
              </div>
            </div>
            <div>
              <div className="text-[12px] text-muted">Chiều dài sơ đồ</div>
              <div className="num text-[22px] font-semibold leading-tight">
                {fmt(m.length_mm / 1000)} <span className="text-[13px] font-normal text-muted">m</span>
              </div>
            </div>
            <div>
              <div className="text-[12px] text-muted">Hiệu suất</div>
              <div className="num text-[22px] font-semibold leading-tight">
                {fmt(m.efficiency)} <span className="text-[13px] font-normal text-muted">%</span>
              </div>
            </div>
            <div>
              <div className="text-[12px] text-muted">Số chi tiết</div>
              <div className="num text-[15px] font-semibold">{m.placements.length}</div>
            </div>
            <div>
              {plan.validation.ok ? (
                <Badge kind="good">Hợp lệ</Badge>
              ) : (
                <Badge kind="bad">Không hợp lệ ({plan.validation.errors.length} lỗi)</Badge>
              )}
            </div>
            <div className="ml-auto flex flex-wrap items-center gap-1.5">
              <Seg
                size="sm"
                value={colorBy}
                options={[
                  { v: "size", label: "Màu theo cỡ" },
                  { v: "set", label: "Màu theo bộ" },
                ]}
                onChange={setColorBy}
              />
              <button
                className="btn btn-sm"
                onClick={() =>
                  download(safeName(inputName + "_tyle") + ".svg", markerSvg(m, input.W, { colorBy }), "image/svg+xml")
                }
              >
                <Download size={13} />
                SVG
              </button>
              <button
                className="btn btn-sm"
                onClick={() =>
                  download(safeName(inputName + "_tyle") + ".dxf", markerDxf(m, input.W), "application/dxf")
                }
              >
                <Download size={13} />
                DXF
              </button>
            </div>
          </div>
          {!plan.validation.ok && (
            <ul className="list-disc space-y-0.5 border-b border-line bg-bad-soft px-8 py-2 text-[13px] text-bad">
              {plan.validation.errors.slice(0, 6).map((e, i) => (
                <li key={i}>{e.message}</li>
              ))}
            </ul>
          )}
          <MarkerViewer
            className="h-[340px] border-0"
            placements={m.placements}
            W={input.W}
            length={m.length_mm}
            colorBy={colorBy}
            labels
            compact={false}
            fitKey={cur?.id}
          />
        </div>
      )}
    </div>
  );
}
