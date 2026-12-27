import { Landing } from "./Landing";
import { useEffect, useMemo, useRef, useState } from "react";
import { AlertTriangle, ClipboardPaste, FileUp } from "lucide-react";
import clsx from "clsx";
import { useApp } from "../store";
import { api } from "../api";
import { checkInput, checkSets, parseInput } from "../inputCheck";
import { bbox, sizesOf } from "../geometry";
import { TINT, sizeInk } from "../colors";
import type { InPiece, Input, SampleInfo } from "../types";
import { Button, Disclosure, Field, Modal, Section, Seg, SizeSwatch, fmtInt } from "./ui";
import { navigate } from "../nav";

export function PieceThumb({ p, size = 54 }: { p: InPiece; size?: number }) {
  const b = bbox(p.vertices);
  const w = b.x1 - b.x0 || 1,
    h = b.y1 - b.y0 || 1;
  const k = (size - 8) / Math.max(w, h);
  const pts = p.vertices
    .map(
      ([x, y]) =>
        `${(4 + (x - b.x0) * k + (size - 8 - w * k) / 2).toFixed(1)},${(4 + (b.y1 - y) * k + (size - 8 - h * k) / 2).toFixed(1)}`,
    )
    .join(" ");
  return (
    <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`}>
      <polygon
        points={pts}
        fill={sizeInk(p.size)}
        fillOpacity={TINT}
        stroke={sizeInk(p.size)}
        strokeWidth={1.3}
        strokeLinejoin="round"
      />
    </svg>
  );
}

// the list is kept between visits, so going back to the landing shows it at once
let samplesCache: SampleInfo[] = [];

export function InputSection({ landing = false, compact = false }: { landing?: boolean; compact?: boolean }) {
  const { input, inputName, inputNotes, loadInput, clearInput } = useApp();
  const [samples, setSamples] = useState<SampleInfo[]>(samplesCache);
  const [sErr, setSErr] = useState<string | null>(null);
  const [errors, setErrors] = useState<string[]>([]);
  const [paste, setPaste] = useState(false);
  const [text, setText] = useState("");
  const [over, setOver] = useState(false);
  const [loading, setLoading] = useState(false);
  const [gSize, setGSize] = useState<string | null>(null);
  const file = useRef<HTMLInputElement>(null);
  useEffect(() => {
    if (samplesCache.length) return;
    api
      .samples()
      .then((l) => {
        samplesCache = l;
        setSamples(l);
      })
      .catch((e) => setSErr(e.message));
  }, []);

  const accept = (res: { input?: Input; errors: string[]; notes?: string[] }, name: string) => {
    setErrors(res.errors);
    if (res.input) {
      const inp = res.input;
      if (landing) navigate(() => loadInput(inp, name, res.notes), "forward", "thumb");
      else loadInput(inp, name, res.notes);
      setGSize(null);
      if (!res.errors.length) {
        setPaste(false);
        setText("");
      }
    }
  };
  const readFile = async (f: File) => {
    if (f.size > 40e6) {
      setErrors(["File quá lớn (hơn 40 MB)."]);
      return;
    }
    accept(parseInput(await f.text()), f.name.replace(/\.json$/i, ""));
  };
  const pickSample = async (name: string) => {
    if (!name) return;
    setLoading(true);
    setErrors([]);
    try {
      accept(checkInput(await api.sample(name)), name);
    } catch (e) {
      setErrors([(e as Error).message]);
    } finally {
      setLoading(false);
    }
  };
  const sizes = useMemo(() => (input ? sizesOf(input) : []), [input]);
  const warn = useMemo(() => (input ? checkSets(input) : []), [input]);
  const sz = gSize && sizes.includes(gSize) ? gSize : sizes[0];
  const pieces = useMemo(() => (input && sz ? input.pieces.filter((p) => p.size === sz) : []), [input, sz]);

  if (landing)
    return (
      <>
        <input
          ref={file}
          type="file"
          accept=".json,application/json"
          hidden
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) readFile(f);
            e.target.value = "";
          }}
        />
        <Landing
          compact={compact}
          samples={samples}
          loading={loading}
          over={over}
          setOver={setOver}
          error={errors.join(" ") || sErr || ""}
          onPick={pickSample}
          onDrop={readFile}
          onFile={() => file.current?.click()}
          onPaste={() => {
            setErrors([]);
            setPaste(true);
          }}
        />
        {paste && (
          <Modal
            title="Dán JSON"
            onClose={() => setPaste(false)}
            footer={
              <button
                className="btn btn-primary"
                disabled={!text.trim()}
                onClick={() => accept(parseInput(text), "Đơn hàng")}
              >
                Mở đơn hàng
              </button>
            }
          >
            <textarea
              autoFocus
              className="field h-52 font-mono"
              aria-label="Dán JSON"
              value={text}
              onChange={(e) => setText(e.target.value)}
            />
            {errors.length > 0 && (
              <p role="alert" className="text-bad">
                {errors.join(" ")}
              </p>
            )}
          </Modal>
        )}
      </>
    );
  const totalQty = input ? sizes.reduce((a, s) => a + (input.order[s] || 0), 0) : 0;
  return (
    <Section title="Đơn hàng" attrs={{ "data-setting": "order sets_per_size" }}>
      {!input && (
        <div className="space-y-2 pt-1">
          <div className="space-y-2 pb-1 pt-2">
            <select
              className="field"
              value={samples.some((s) => s.name === inputName) ? inputName : ""}
              disabled={loading}
              onChange={(e) => pickSample(e.target.value)}
              aria-label="Chọn bộ dữ liệu mẫu"
            >
              <option value="">{sErr ? "Không tải được danh sách mẫu" : "Chọn bộ dữ liệu mẫu..."}</option>
              {samples.map((s) => (
                <option key={s.name} value={s.name}>
                  {s.name} (khổ {s.W} mm, {Object.values(s.order).reduce((a, b) => a + b, 0)} sp)
                </option>
              ))}
            </select>
            {sErr && <div className="text-[12px] text-bad">{sErr}</div>}
            <div
              onDragOver={(e) => {
                e.preventDefault();
                setOver(true);
              }}
              onDragLeave={() => setOver(false)}
              onDrop={(e) => {
                e.preventDefault();
                setOver(false);
                const f = e.dataTransfer.files?.[0];
                if (f) readFile(f);
              }}
              onClick={() => file.current?.click()}
              role="button"
              tabIndex={0}
              onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), file.current?.click())}
              className={clsx(
                "flex cursor-pointer items-center gap-2 rounded-md border border-dashed px-3 py-2.5 text-[13px] transition-colors",
                over
                  ? "border-accent bg-accent-soft text-accent"
                  : "border-line-strong bg-surface2 hover:border-accent hover:bg-white",
              )}
            >
              <FileUp size={16} className="shrink-0 text-muted" />
              <span>Kéo thả file JSON vào đây hoặc bấm để chọn</span>
              <input
                ref={file}
                type="file"
                accept=".json,application/json"
                hidden
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) readFile(f);
                  e.target.value = "";
                }}
              />
            </div>
            <Button
              size="sm"
              className="w-full"
              icon={<ClipboardPaste size={14} />}
              onClick={() => setPaste((v) => !v)}
            >
              {paste ? "Ẩn ô dán" : "Dán nội dung JSON"}
            </Button>
            {paste && (
              <div className="nep-rise space-y-1.5">
                <textarea
                  className="field h-28 font-mono text-[11.5px]"
                  placeholder='{"W": 1500, "order": {"S": 60}, "pieces": [...]}'
                  value={text}
                  onChange={(e) => setText(e.target.value)}
                  aria-label="Dán JSON"
                />
                <Button
                  variant="primary"
                  size="sm"
                  className="w-full"
                  disabled={!text.trim()}
                  onClick={() => accept(parseInput(text), "dán-từ-bộ-nhớ-tạm")}
                >
                  Đọc dữ liệu
                </Button>
              </div>
            )}
            {errors.length > 0 && (
              <div
                className="nep-rise rounded-md border border-bad/50 bg-bad-soft p-2 text-[12.5px] text-bad"
                role="alert"
              >
                <div className="mb-1 flex items-center gap-1 font-semibold">
                  <AlertTriangle size={14} /> {input ? "Cảnh báo dữ liệu" : "Dữ liệu không hợp lệ"}
                </div>
                <ul className="list-disc space-y-0.5 pl-4">
                  {errors.map((e, i) => (
                    <li key={i}>{e}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        </div>
      )}
      {input && (
        <div className="space-y-2">
          <div className="flex items-center justify-between gap-2">
            <span className="order-name min-w-0 truncate" title={inputName}>
              {inputName}
            </span>
            <Button
              variant="ghost"
              size="sm"
              className="shrink-0 text-accent"
              onClick={() => {
                navigate(clearInput, "back");
                setErrors([]);
              }}
              title="Quay về danh sách đơn hàng để chọn hoặc mở đơn khác"
            >
              Đổi đơn
            </Button>
          </div>
          {inputNotes.length > 0 && (
            <ul className="space-y-0.5 text-[12px] text-muted" data-testid="size-notes">
              {inputNotes.slice(0, 4).map((n, i) => (
                <li key={i}>{n}</li>
              ))}
              {inputNotes.length > 4 && <li>... và {inputNotes.length - 4} cách ghi khác.</li>}
            </ul>
          )}
          <button
            type="button"
            className="thumb-row"
            onClick={() => window.dispatchEvent(new Event("view:desk"))}
            title="Xem từng chi tiết"
            aria-label="Xem từng chi tiết của bộ rập"
          >
            {pieces.slice(0, 5).map((p, i) => (
              <PieceThumb key={p.id + i} p={p} size={46} />
            ))}
            {pieces.length > 5 && <span>+{pieces.length - 5}</span>}
          </button>
          <Disclosure
            title="Số lượng và bộ rập"
            summary={`${sizes.filter((s) => (input.order[s] || 0) > 0).length} cỡ · ${fmtInt(totalQty)} sp`}
          >
            <div className="space-y-3 pb-1 pt-2">
              <Field
                label="Khổ vải W, cố định theo dữ liệu"
                unit="mm"
                id="w-ro"
                readOnly
                value={input.W}
                className="w-36"
              />
              <table className="tbl">
                <thead>
                  <tr>
                    <th>Cỡ</th>
                    <th className="text-right">Số lượng đặt</th>
                    <th className="text-right">Chi tiết/bộ</th>
                  </tr>
                </thead>
                <tbody>
                  {sizes.map((s) => {
                    const q = input.pieces.filter((p) => p.size === s).reduce((a, p) => a + p.quantity, 0);
                    return (
                      <tr key={s}>
                        <td>
                          <SizeSwatch size={s} />
                          {s}
                        </td>
                        <td className="num text-right">{fmtInt(input.order[s] || 0)}</td>
                        <td className="num text-right">{q}</td>
                      </tr>
                    );
                  })}
                  <tr className="font-semibold">
                    <td>Tổng</td>
                    <td className="num text-right">{fmtInt(totalQty)}</td>
                    <td />
                  </tr>
                </tbody>
              </table>
              <div>
                <div
                  className={clsx(
                    "mb-1.5 flex gap-x-2 gap-y-1.5",
                    sizes.length > 5 ? "flex-col" : "items-center justify-between",
                  )}
                >
                  <span className="text-[12.5px] text-muted">Bộ rập của cỡ</span>
                  {sizes.length > 5 ? (
                    <div className="flex flex-wrap gap-1" role="group" aria-label="Chọn cỡ">
                      {sizes.map((s) => (
                        <button
                          key={s}
                          className={clsx("btn btn-sm", s === sz && "btn-on")}
                          aria-pressed={s === sz}
                          onClick={() => setGSize(s)}
                        >
                          {s}
                        </button>
                      ))}
                    </div>
                  ) : (
                    <Seg size="sm" value={sz} options={sizes.map((s) => ({ v: s, label: s }))} onChange={setGSize} />
                  )}
                </div>
                <div className="grid grid-cols-4 gap-1.5">
                  {pieces.map((p, i) => (
                    <div
                      key={p.id + i}
                      className="rounded-md border border-line bg-white p-0.5 text-center transition-shadow hover:shadow-[var(--shadow-2)]"
                      title={`${p.id}: ${p.vertices.length} đỉnh`}
                    >
                      <div className="flex justify-center">
                        <PieceThumb p={p} size={58} />
                      </div>
                      <div className="truncate text-[11px] font-medium leading-tight">{p.id}</div>
                      <div className="text-[11px] leading-tight text-muted">x{p.quantity}</div>
                    </div>
                  ))}
                  {pieces.length === 0 && (
                    <div className="col-span-4 text-[12px] text-bad">Cỡ này không có chi tiết.</div>
                  )}
                </div>
              </div>
            </div>
          </Disclosure>
          {warn.length > 0 && (
            <div
              className="nep-rise rounded-md border border-warn/50 bg-warn-soft p-2 text-[12.5px] text-warn"
              role="alert"
              data-testid="set-warning"
            >
              <div className="mb-1 flex items-center gap-1 font-semibold">
                <AlertTriangle size={14} /> Chưa đủ bộ rập
              </div>
              <ul className="space-y-0.5">
                {warn.map((w) => (
                  <li key={w.size}>
                    {w.none ? (
                      <>
                        Cỡ <b>{w.size}</b> không có chi tiết nào.
                      </>
                    ) : (
                      <>
                        Cỡ <b>{w.size}</b>
                        {w.missing.length > 0 && (
                          <>
                            {" "}
                            thiếu chi tiết:{" "}
                            <b>
                              {w.missing.map((m) => `${m.id}${m.quantity > 1 ? ` (x${m.quantity})` : ""}`).join(", ")}
                            </b>{" "}
                            mà các cỡ khác có.
                          </>
                        )}
                        {w.qtyDiff.length > 0 && (
                          <>
                            {" "}
                            {w.missing.length ? "Ngoài ra " : ""}khác số lượng:{" "}
                            {w.qtyDiff.map((d) => `${d.id} có ${d.have}, cỡ khác ${d.ref}`).join("; ")}.
                          </>
                        )}
                      </>
                    )}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </Section>
  );
}
