import { useMemo } from "react";
import { Download } from "lucide-react";
import type { Decision, JobState } from "../types";
import { Button, Disclosure, fmt } from "./ui";
import { saveBlob } from "../exporters";
import { sortSizes } from "../sizes";
import { setsTight } from "../sizeLabel";
import { maxOf, minOf } from "../safe";

const KIND: Record<string, string> = { fresh: "giác mới", merge: "ghép", cont: "nén tiếp", end: "nén kỹ" };
const mixText = (m: Decision["mix"]) =>
  sortSizes(Object.keys(m))
    .map((s) => setsTight(s, m[s]))
    .join(" + ");
const pct = (v: number, d = 1) => fmt(100 * v, d);
const mean = (a: number[]) => a.reduce((x, y) => x + y, 0) / a.length;

type Point = Decision & { predicted: number; sd: number };
/** Fresh jobs the model gave a number for, in the order they started. */
const predictedOf = (items: Decision[]): Point[] =>
  items.filter((d): d is Point => d.kind === "fresh" && d.predicted != null && d.sd != null);

/** Mean absolute error (percentage points) of the first and the last third of the predictions that have a result. null: fewer than 9. */
export function errorThirds(items: Decision[]) {
  const done = predictedOf(items).filter((d) => d.actual != null);
  if (done.length < 9) return null;
  const k = Math.floor(done.length / 3),
    err = (a: Point[]) => mean(a.map((d) => Math.abs(100 * ((d.actual as number) - d.predicted))));
  return { first: err(done.slice(0, k)), last: err(done.slice(-k)), n: done.length, k };
}

/** Predicted value with its band (line and shaded strip) and the real result (dots), per fresh job in order. */
function GapChart({ pts }: { pts: Point[] }) {
  const w = 460,
    h = 176,
    l = 40,
    r = 10,
    t = 10,
    b = 30;
  const lo = minOf(pts.flatMap((d) => [d.predicted - d.sd, d.actual ?? d.predicted])),
    hi = maxOf(pts.flatMap((d) => [d.predicted + d.sd, d.actual ?? d.predicted]));
  const pad = Math.max((hi - lo) * 0.08, 0.005),
    y0 = Math.max(0, lo - pad),
    y1 = Math.min(1, hi + pad);
  const X = (i: number) => l + (pts.length < 2 ? 0.5 : i / (pts.length - 1)) * (w - l - r),
    Y = (v: number) => t + (1 - (v - y0) / Math.max(y1 - y0, 0.01)) * (h - t - b);
  const ticks = [0, 1, 2, 3].map((i) => y0 + ((y1 - y0) * i) / 3);
  const band = pts
    .map((d, i) => `${X(i).toFixed(1)},${Y(Math.min(y1, d.predicted + d.sd)).toFixed(1)}`)
    .concat(pts.map((d, i) => `${X(i).toFixed(1)},${Y(Math.max(y0, d.predicted - d.sd)).toFixed(1)}`).reverse())
    .join(" ");
  const line = pts.map((d, i) => `${i ? "L" : "M"}${X(i).toFixed(1)},${Y(d.predicted).toFixed(1)}`).join(" ");
  const real = pts.filter((d) => d.actual != null).length;
  return (
    <svg
      viewBox={`0 0 ${w} ${h}`}
      className="w-full max-w-[700px]"
      role="img"
      data-testid="ai-chart"
      aria-label={`Biểu đồ ${pts.length} lần đoán hiệu suất của mô hình, mỗi lần có khoảng sai số, so với hiệu suất thật của ${real} sơ đồ đã giác xong`}
    >
      {ticks.map((v, i) => (
        <g key={i}>
          <line x1={l} x2={w - r} y1={Y(v)} y2={Y(v)} stroke="var(--line)" />
          <text x={l - 6} y={Y(v) + 3.5} textAnchor="end" fontSize="11" fill="var(--muted)">
            {pct(v, 0)}%
          </text>
        </g>
      ))}
      <polygon points={band} fill="var(--accent)" fillOpacity=".16" />
      <path
        d={line}
        fill="none"
        stroke="var(--accent)"
        strokeWidth="1.6"
        strokeDasharray="5 3"
        strokeLinejoin="round"
      />
      {pts.map((d, i) =>
        d.actual == null ? (
          <path key={i} d={`M${X(i) - 3},${Y(d.predicted) - 3}l6,6m0,-6l-6,6`} stroke="var(--warn)" strokeWidth="1.5" />
        ) : (
          <rect
            key={i}
            x={X(i) - 2.6}
            y={Y(d.actual) - 2.6}
            width="5.2"
            height="5.2"
            transform={`rotate(45 ${X(i)} ${Y(d.actual)})`}
            fill="var(--ink)"
            stroke="var(--surface)"
            strokeWidth=".8"
          >
            <title>{`${mixText(d.mix)}: đoán ${pct(d.predicted)}%, giác ra ${pct(d.actual)}%`}</title>
          </rect>
        ),
      )}
      <text x={l} y={h - 14} fontSize="11" fill="var(--muted)">
        lượt giác mới đầu tiên
      </text>
      <text x={w - r} y={h - 14} fontSize="11" textAnchor="end" fill="var(--muted)">
        lượt gần nhất
      </text>
      <g transform={`translate(${l},${h - 3})`} fontSize="10.5" fill="var(--muted)" aria-hidden>
        <line x1="0" x2="16" y1="-3" y2="-3" stroke="var(--accent)" strokeWidth="1.6" strokeDasharray="5 3" />
        <rect x="0" y="-8" width="16" height="10" fill="var(--accent)" fillOpacity=".16" />
        <text x="20" y="0">
          đoán ± sai số
        </text>
        <rect x="104" y="-7" width="5.2" height="5.2" transform="rotate(45 106.6 -4.4)" fill="var(--ink)" />
        <text x="116" y="0">
          kết quả thật
        </text>
        <path d="M200,-7l6,6m0,-6l-6,6" stroke="var(--warn)" strokeWidth="1.5" />
        <text x="211" y="0">
          bị cắt, chưa có kết quả
        </text>
      </g>
    </svg>
  );
}

function sentence(d: Decision): string {
  const mix = mixText(d.mix);
  if (d.kind === "fresh") {
    if (d.predicted == null)
      return d.actual == null
        ? `Giác mới ${mix}: chưa có số đoán, chưa có kết quả.`
        : `Giác mới ${mix}: giác ra ${pct(d.actual)}%.`;
    const guess = `Đoán ${mix} đạt ${pct(d.predicted)}% (± ${pct(d.sd ?? 0)})`;
    return d.actual == null
      ? `${guess}; lượt này bị cắt hoặc lỗi nên chưa có kết quả.`
      : `${guess}, giác ra ${pct(d.actual)}%${Math.abs(d.actual - d.predicted) > (d.sd ?? 0) * 2 ? " (lệch hơn hai lần sai số)" : ""}.`;
  }
  const what = d.kind === "merge" ? `Ghép ${mix}` : `${d.kind === "cont" ? "Nén tiếp" : "Nén kỹ"} ${mix}`;
  if (d.before == null)
    return d.after == null ? `${what}: chưa có kết quả.` : `${what}: dài ${fmt(d.after / 1000, 3)} m.`;
  if (d.after == null) return `${what}: không tìm được sơ đồ tốt hơn ${fmt(d.before / 1000, 3)} m.`;
  return `${what}: ${fmt(d.before / 1000, 3)} m, ra ${fmt(d.after / 1000, 3)} m${d.better ? ", được giữ lại" : ", không ngắn hơn nên bỏ"}.`;
}

/** "AI đã học gì?": the log of what the online model predicted before each job and what the job gave. Only real, recorded numbers. */
export default function AiLearning({ st }: { st: JobState }) {
  const dec = st.decisions;
  const items = dec?.items;
  const pts = useMemo(() => predictedOf(items ?? []), [items]);
  const thirds = useMemo(() => errorThirds(items ?? []), [items]);
  if (!dec || !items?.length || !pts.length) return null;
  const counts = dec.counts,
    total = Object.values(counts).reduce((a, b) => a + b, 0);
  const cut = pts.filter((d) => d.actual == null).length,
    real = pts.length - cut;
  const summary = thirds
    ? thirds.last < thirds.first
      ? `sai số đoán giảm từ ${fmt(thirds.first)} xuống ${fmt(thirds.last)} điểm %`
      : `sai số đoán không giảm (${fmt(thirds.first)} rồi ${fmt(thirds.last)} điểm %)`
    : `${total} lượt giác ghi lại`;
  const recent = [
    ...items.filter((d) => d.kind === "fresh").slice(-4),
    ...items.filter((d) => d.kind !== "fresh").slice(-2),
  ].sort((a, b) => b.t - a.t);
  const save = () =>
    saveBlob(
      `nhat_ky_AI_${st.job_id}.json`,
      new Blob(
        [
          JSON.stringify(
            {
              job_id: st.job_id,
              note: "Nhật ký thật của mô hình học trực tuyến trong lượt tính này. predicted, sd, actual là hiệu suất (0 đến 1); before, after là chiều dài sơ đồ (mm). Không làm mượt, không lọc.",
              counts,
              kept: items.length,
              cap: dec.cap,
              decisions: items,
            },
            null,
            1,
          ),
        ],
        { type: "application/json;charset=utf-8" },
      ),
    );
  return (
    <section className="card px-4 py-2" aria-label="AI đã học gì?" data-testid="ai-learning">
      <Disclosure
        title={
          <span className="flex flex-col whitespace-normal sm:flex-row sm:items-baseline sm:gap-3">
            <span>AI đã học gì?</span>
            <span className="text-[12.5px] font-normal text-muted">{summary}</span>
          </span>
        }
        testid="ai-learning-disc"
      >
        <div className="space-y-4 pb-3 pt-3 text-[13.5px] leading-relaxed">
          <p className="text-muted">
            Trước mỗi lần giác một tỷ lệ cỡ mới, mô hình thống kê của phần mềm đoán hiệu suất sơ đồ sẽ đạt. Sau khi giác
            xong, số thật được ghi lại và mô hình học từ đó. Dưới đây là số đoán và số thật của lượt tính này, chưa
            chỉnh sửa gì.
          </p>
          <div>
            <div className="h-sec mb-1">Đoán so với thật, {pts.length} lượt giác mới</div>
            <GapChart pts={pts} />
            {cut > 0 && (
              <p className="mt-1 text-[12.5px] text-muted">{cut} lượt bị cắt hoặc lỗi nên không có số thật.</p>
            )}
          </div>
          <dl className="grid gap-x-6 gap-y-2 sm:grid-cols-2" data-testid="ai-figures">
            <div>
              <dt className="h-sec">Sai số đoán trung bình</dt>
              <dd className="num text-[13.5px]">
                {thirds ? (
                  <>
                    Một phần ba đầu <b>{fmt(thirds.first)}</b> điểm %, một phần ba cuối <b>{fmt(thirds.last)}</b> điểm
                    %.{" "}
                    {thirds.last < thirds.first
                      ? "Sai số đã giảm."
                      : "Sai số không giảm, mô hình chưa đoán chính xác hơn trong lượt này."}
                  </>
                ) : (
                  <span className="text-muted">Cần ít nhất 9 lượt đã có kết quả để so sánh ({real} lượt hiện có).</span>
                )}
              </dd>
            </div>
            <div>
              <dt className="h-sec">Đã thử</dt>
              <dd className="num text-[13.5px]">
                {Object.entries(counts)
                  .map(([k, v]) => `${fmt(v, 0)} ${KIND[k] ?? k}`)
                  .join(", ")}
                {total > items.length ? `. Danh sách giữ ${items.length} lượt gần nhất.` : "."}
              </dd>
            </div>
          </dl>
          <div>
            <div className="h-sec mb-1">Vài lượt gần nhất</div>
            <ul className="space-y-1" data-testid="ai-recent">
              {recent.map((d, i) => (
                <li key={i} className="num">
                  <span className="text-muted">{fmt(d.t, 0)} s · </span>
                  {sentence(d)}
                </li>
              ))}
            </ul>
          </div>
          <p className="rounded border border-line bg-surface2 p-2.5 text-[13px]" data-testid="ai-limit">
            <b>AI không quyết định:</b> sơ đồ hợp lệ hay không và mọi con số hiệu suất do bộ kiểm tra độc lập tính từ
            tọa độ các chi tiết. Mô hình chỉ gợi ý nên thử tỷ lệ cỡ nào trước.
          </p>
          <Button onClick={save} icon={<Download size={15} />} data-testid="ai-download">
            Tải nhật ký AI (JSON)
          </Button>
        </div>
      </Disclosure>
    </section>
  );
}
