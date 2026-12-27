import { memo, useMemo, useState } from "react";
import clsx from "clsx";
import { Check, Download, FileArchive } from "lucide-react";
import { useApp } from "../store";
import type { MarkerT, Plan } from "../types";
import { sizesOf } from "../geometry";
import { sum } from "../metrics";
import { sizeInk, wash } from "../colors";
import { plainSize, setsTight } from "../sizeLabel";
import { markerDxf, markerSvg, planCsv, resultJson, safeName, saveBlob } from "../exporters";
import { zip } from "../zip";
import { Button, Dialog, fmt, fmtInt } from "./ui";
import "./export.css";

type Format = "dxf" | "svg" | "png";
const FORMATS: { v: Format; name: string; use: string }[] = [
  { v: "dxf", name: "DXF", use: "Máy cắt và phần mềm CAD, đúng kích thước mm" },
  { v: "svg", name: "SVG", use: "Bản vẽ nét, phóng to không vỡ" },
  { v: "png", name: "PNG", use: "Hình ảnh để gửi tin nhắn hoặc chèn báo cáo" },
];

/** The drawing as a picture 2400 px wide. */
async function markerPng(m: MarkerT, W: number): Promise<Blob> {
  const svg = markerSvg(m, W);
  const box = /viewBox="([^"]+)"/.exec(svg)![1].split(" ").map(Number);
  const w = 2400,
    h = Math.max(1, Math.round((w * box[3]) / box[2]));
  const url = URL.createObjectURL(
    new Blob([svg.replace("<svg ", `<svg width="${w}" height="${h}" `)], { type: "image/svg+xml" }),
  );
  try {
    const img = new Image();
    img.src = url;
    await img.decode();
    const c = document.createElement("canvas");
    c.width = w;
    c.height = h;
    const g = c.getContext("2d")!;
    g.fillStyle = "#fff";
    g.fillRect(0, 0, w, h);
    g.drawImage(img, 0, 0, w, h);
    return await new Promise((ok, no) =>
      c.toBlob((b) => (b ? ok(b) : no(new Error("Trình duyệt không tạo được hình PNG."))), "image/png"),
    );
  } finally {
    URL.revokeObjectURL(url);
  }
}

const Thumb = memo(function Thumb({ m, W, longest }: { m: MarkerT; W: number; longest: number }) {
  return (
    <svg className="xp-thumb" viewBox={`0 0 ${longest} ${W}`} preserveAspectRatio="xMinYMid meet" aria-hidden>
      <g transform={`translate(0 ${W}) scale(1 -1)`}>
        <rect
          width={m.length_mm}
          height={W}
          fill="#fff"
          stroke="var(--line-strong)"
          vectorEffect="non-scaling-stroke"
        />
        {m.placements.map((p, i) => (
          <polygon
            key={i}
            points={p.vertices.join(" ")}
            fill={wash(sizeInk(p.size), 0.3)}
            stroke={sizeInk(p.size)}
            strokeWidth=".7"
            vectorEffect="non-scaling-stroke"
          />
        ))}
      </g>
    </svg>
  );
});

/** Choose markers and formats, see each sheet, get everything with one click: one file as it is, several as one ZIP. */
/** Part of a file name: "2S-1M" for letters, "41x2-42x1" for other names; with many sizes only how many. */
const mixName = (ss: string[], m: MarkerT) =>
  ss.length > 6
    ? `${ss.length}-co`
    : ss.map((s) => (plainSize(s) ? m.counts[s] + s : `${safeName(s)}x${m.counts[s]}`)).join("-");
export default function ExportDialog({ plan, onClose }: { plan: Plan; onClose: () => void }) {
  const { input, inputName } = useApp();
  const [off, setOff] = useState<Set<number>>(new Set());
  const [formats, setFormats] = useState<Set<Format>>(new Set(["dxf"]));
  const [docs, setDocs] = useState(true);
  const [step, setStep] = useState<{ done: number; all: number } | null>(null);
  const [saved, setSaved] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const longest = useMemo(() => Math.max(...plan.markers.map((m) => m.length_mm)), [plan]);
  if (!input) return null;
  const sizes = sizesOf(input);
  const picked = plan.markers.filter((m) => !off.has(m.marker_id));
  const count = picked.length * formats.size + (docs ? 2 : 0);
  const flip = <T,>(s: Set<T>, v: T) => {
    const n = new Set(s);
    if (!n.delete(v)) n.add(v);
    return n;
  };
  const touch = () => {
    setSaved(null);
    setError(null);
  };
  const base = safeName(inputName || "don_hang");
  const fileName = (m: MarkerT, f: string) =>
    `${base}_so-do-${String(m.marker_id).padStart(2, "0")}_${mixName(
      sizes.filter((s) => m.counts[s]),
      m,
    )}_${(m.length_mm / 1000).toFixed(2)}m_${sum(m.spreads)}-lop.${f}`;
  const run = async () => {
    touch();
    setStep({ done: 0, all: count });
    try {
      const files: { name: string; data: string | Blob }[] = [];
      for (const m of picked)
        for (const f of FORMATS) {
          if (!formats.has(f.v)) continue;
          files.push({
            name: fileName(m, f.v),
            data:
              f.v === "dxf"
                ? markerDxf(m, input.W)
                : f.v === "svg"
                  ? markerSvg(m, input.W)
                  : await markerPng(m, input.W),
          });
          setStep({ done: files.length, all: count });
          await new Promise((r) => setTimeout(r)); // lets the bar move
        }
      if (docs)
        files.push(
          { name: `${base}_ke-hoach-cat.csv`, data: planCsv(plan, input) },
          { name: `${base}_ket-qua.json`, data: resultJson(plan) },
        );
      const name = files.length === 1 ? files[0].name : `${base}_so-do-cat.zip`;
      const one = files[0].data;
      saveBlob(name, files.length > 1 ? await zip(files) : typeof one === "string" ? new Blob([one]) : one);
      setSaved(name);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setStep(null);
    }
  };
  const all = picked.length === plan.markers.length;
  return (
    <Dialog
      title="Xuất sơ đồ"
      wide
      onClose={onClose}
      footer={
        <div className="xp-foot">
          <p role="status" className={clsx(error ? "text-bad" : saved ? "text-good" : "text-muted")}>
            {error ? (
              `Chưa xuất được: ${error}`
            ) : saved ? (
              <>
                <Check size={15} className="mr-1 inline" />
                Đã tải {saved}
              </>
            ) : step ? (
              `Đang tạo ${step.done} / ${step.all} file`
            ) : count ? (
              `${count} file${count > 1 ? ", gói trong một file ZIP" : ""}`
            ) : (
              "Chọn ít nhất một sơ đồ và một định dạng"
            )}
          </p>
          <Button
            variant="primary"
            onClick={run}
            disabled={!count}
            loading={!!step}
            icon={count > 1 ? <FileArchive size={16} /> : <Download size={16} />}
            data-testid="export-go"
          >
            {saved ? "Tải lại" : "Tải về"}
          </Button>
        </div>
      }
    >
      <div data-testid="export-dialog">
        <div className="xp-formats" role="group" aria-label="Định dạng">
          {FORMATS.map((f) => (
            <button
              key={f.v}
              aria-pressed={formats.has(f.v)}
              onClick={() => {
                touch();
                setFormats((s) => flip(s, f.v));
              }}
            >
              <i aria-hidden>
                <Check size={13} />
              </i>
              <b>{f.name}</b>
              <span>{f.use}</span>
            </button>
          ))}
        </div>
        <label className="xp-docs">
          <input
            type="checkbox"
            checked={docs}
            onChange={() => {
              touch();
              setDocs((d) => !d);
            }}
          />
          Kèm bảng kế hoạch cắt (CSV) và file kết quả (JSON)
        </label>
        <div className="xp-head">
          <h3>
            Đã chọn {picked.length} / {plan.markers.length} sơ đồ
          </h3>
          <button
            onClick={() => {
              touch();
              setOff(all ? new Set(plan.markers.map((m) => m.marker_id)) : new Set());
            }}
          >
            {all ? "Bỏ chọn hết" : "Chọn hết"}
          </button>
        </div>
        <ul className="xp-list">
          {plan.markers.map((m) => {
            const on = !off.has(m.marker_id);
            return (
              <li key={m.marker_id}>
                <button
                  aria-pressed={on}
                  onClick={() => {
                    touch();
                    setOff((s) => flip(s, m.marker_id));
                  }}
                  data-testid="export-marker"
                >
                  <i aria-hidden>
                    <Check size={13} />
                  </i>
                  <span className="xp-meta">
                    <b>Sơ đồ {m.marker_id}</b>
                    <span>
                      {sizes
                        .filter((s) => m.counts[s])
                        .map((s) => setsTight(s, m.counts[s]))
                        .join(" + ")}
                    </span>
                    <span className="num">
                      {fmt(m.length_mm / 1000)} m · {fmtInt(sum(m.spreads))} lớp · {fmt(m.efficiency)}%
                    </span>
                  </span>
                  <Thumb m={m} W={input.W} longest={longest} />
                </button>
              </li>
            );
          })}
        </ul>
      </div>
    </Dialog>
  );
}
