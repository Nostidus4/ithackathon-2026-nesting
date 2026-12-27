import { useMemo, useState } from "react";
import { Settings2, X } from "lucide-react";
import { useApp } from "../store";
import { bbox, sizesOf } from "../geometry";
import type { Angle, Limits, Mode } from "../types";
import { Button, Disclosure, Field, Modal, Section, Seg, fmtN, isWide } from "./ui";
import { parseNum } from "../numParse";
import { maxOf } from "../safe";

export function RotModal({ onClose }: { onClose: () => void }) {
  const { input, settings, patchSettings } = useApp();
  if (!input) return null;
  const sizes = sizesOf(input).filter((s) => (input.order[s] || 0) > 0);
  const ids = [...new Set(input.pieces.filter((p) => sizes.includes(p.size)).map((p) => p.id))];
  const key = (s: string, id: string) => s + "|" + id;
  const get = (s: string, id: string) => settings.pieceRot[key(s, id)] ?? "auto";
  const has = (s: string, id: string) => input.pieces.some((p) => p.size === s && p.id === id);
  const set = (s: string, id: string, v: "auto" | 0 | 180) =>
    patchSettings({ pieceRot: { ...settings.pieceRot, [key(s, id)]: v } });
  const setAll = (id: string, v: "auto" | 0 | 180) => {
    const n = { ...settings.pieceRot };
    for (const s of sizes) if (has(s, id)) n[key(s, id)] = v;
    patchSettings({ pieceRot: n });
  };
  const parse = (v: string): "auto" | 0 | 180 => (v === "auto" ? "auto" : (Number(v) as Angle));
  const fixed = Object.values(settings.pieceRot).filter((v) => v !== "auto").length;
  return (
    <Modal
      wide
      title="Góc xoay từng chi tiết (chế độ Tự do)"
      onClose={onClose}
      footer={
        <>
          <button className="btn" onClick={() => patchSettings({ pieceRot: {} })}>
            Đặt tất cả về Tự động
          </button>
          <button className="btn btn-primary" onClick={onClose}>
            Xong
          </button>
        </>
      }
    >
      <p className="mb-3 text-[13px] text-muted">
        Mỗi chi tiết có thể giữ 0°, xoay 180° hoặc để phần mềm tự quyết định. Cột cuối áp cùng một giá trị cho mọi cỡ.
        Đang cố định {fixed} chi tiết.
      </p>
      <div className="overflow-x-auto">
        <table className="tbl">
          <thead>
            <tr>
              <th>Chi tiết</th>
              {sizes.map((s) => (
                <th key={s}>Cỡ {s}</th>
              ))}
              <th>Áp cho mọi cỡ</th>
            </tr>
          </thead>
          <tbody>
            {ids.map((id) => (
              <tr key={id}>
                <td className="font-semibold">{id}</td>
                {sizes.map((s) => (
                  <td key={s}>
                    {has(s, id) ? (
                      <select
                        className="field py-1"
                        value={String(get(s, id))}
                        onChange={(e) => set(s, id, parse(e.target.value))}
                        aria-label={`${id} cỡ ${s}`}
                      >
                        <option value="auto">Tự động</option>
                        <option value="0">0°</option>
                        <option value="180">180°</option>
                      </select>
                    ) : (
                      <span className="text-muted">không có</span>
                    )}
                  </td>
                ))}
                <td>
                  <select
                    className="field py-1"
                    value=""
                    onChange={(e) => e.target.value && setAll(id, parse(e.target.value))}
                    aria-label={`Áp ${id} cho mọi cỡ`}
                  >
                    <option value="">Chọn...</option>
                    <option value="auto">Tự động</option>
                    <option value="0">0°</option>
                    <option value="180">180°</option>
                  </select>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Modal>
  );
}

/** One set of direction names for the whole app. */
export const MODES: { v: Mode; label: string; desc: string }[] = [
  { v: "one_way", label: "Tất cả 1 chiều", desc: "Giữ nguyên hướng như file rập (0°)." },
  { v: "per_set", label: "Mỗi bộ 1 chiều", desc: "Mỗi bộ giữ hoặc xoay 180° cả bộ." },
  { v: "free", label: "Tự do", desc: "Từng chi tiết 0° hoặc 180°." },
];
const LIMITS: { k: keyof Limits; label: string; short: string; unit: string }[] = [
  { k: "max_sets", label: "Số bộ tối đa / sơ đồ", short: "Bộ", unit: "bộ" },
  { k: "max_length", label: "Chiều dài bàn cắt", short: "Bàn", unit: "mm" },
  { k: "max_layers", label: "Số lớp tối đa / bàn trải", short: "Lớp", unit: "lớp" },
];

export function SettingsSection({ showTime }: { showTime: boolean }) {
  const { settings, patchSettings, limitErrors, input, planJob } = useApp();
  const [rot, setRot] = useState(false);
  const longest = useMemo(
    () =>
      input
        ? maxOf(
            input.pieces.map((p) => {
              const b = bbox(p.vertices);
              return b.x1 - b.x0;
            }),
            0,
          )
        : 0,
    [input],
  );
  const fixed = Object.values(settings.pieceRot).filter((v) => v !== "auto").length;
  const typed = LIMITS.filter((l) => !settings.limits[l.k].auto);
  const mode = MODES.find((m) => m.v === settings.mode);
  // an empty box means "suggested by the software"; typing a value switches that limit to manual
  const setLimit = (k: keyof Limits, value: string) =>
    patchSettings({ limits: { ...settings.limits, [k]: { auto: value.trim() === "", value } } });
  return (
    <>
      <Section title="Chiều hướng giác">
        <div data-setting="mode">
          <Seg
            label="Chiều hướng giác"
            value={settings.mode}
            options={MODES.map((m) => ({ v: m.v, label: m.label }))}
            onChange={(v) => patchSettings({ mode: v })}
            className="w-full"
          />
          <p className="mt-1.5 text-[12.5px] leading-snug text-muted" aria-live="polite">
            {mode?.desc}
          </p>
        </div>
        {settings.mode === "free" && input && (
          <Button className="mt-2 w-full" onClick={() => setRot(true)} icon={<Settings2 size={14} />}>
            Góc xoay từng chi tiết{fixed ? ` (đã đặt ${fixed})` : ""}
          </Button>
        )}
        {rot && <RotModal onClose={() => setRot(false)} />}
      </Section>
      <Section title="Giới hạn" attrs={{ "data-setting": "max_length max_layers max_sets" }}>
        <Disclosure
          title={
            typed.length
              ? typed.map((l) => `${l.short} ${settings.limits[l.k].value.trim() || "…"}`).join(" · ")
              : "Phần mềm tự đề xuất"
          }
          defaultOpen={typed.length > 0 || isWide()}
          testid="limits-disc"
        >
          <div className="space-y-2.5 pb-1 pt-2.5">
            {LIMITS.map((l) => {
              const s = settings.limits[l.k];
              const has = s.value.trim() !== "";
              const num = parseNum(s.value);
              const metres = l.k === "max_length" && "value" in num ? num.value : null;
              const short = metres != null && longest > 0 && metres < longest;
              return (
                <div key={l.k}>
                  <div className="mb-1 flex min-h-[20px] items-center justify-between">
                    <span className="text-[12.5px] font-medium">{l.label}</span>
                    {has && (
                      <button
                        type="button"
                        className="inline-flex items-center gap-0.5 rounded px-1 text-[12px] text-muted hover:text-fg"
                        onClick={() => setLimit(l.k, "")}
                        aria-label={`Bỏ giới hạn: ${l.label}`}
                      >
                        <X size={12} />
                        Tự đề xuất
                      </button>
                    )}
                  </div>
                  <Field
                    inputMode="decimal"
                    placeholder="Tự đề xuất"
                    value={s.value}
                    aria-label={l.label}
                    unit={l.unit}
                    error={has ? limitErrors[l.k] : null}
                    hint={
                      metres != null && !limitErrors[l.k] ? (
                        <span data-testid="len-hint">
                          {`Hiểu là ${fmtN(metres, metres % 1 ? 2 : 0)} mm = ${fmtN(metres / 1000, 3)} m`}
                          {short && (
                            <span
                              className="block text-warn"
                              role="status"
                            >{`Bàn ngắn hơn chi tiết dài nhất (${fmtN(longest, 0)} mm), sẽ không xếp được.`}</span>
                          )}
                        </span>
                      ) : undefined
                    }
                    onChange={(e) => setLimit(l.k, e.target.value)}
                  />
                </div>
              );
            })}
            {showTime && planJob.state?.status === "done" && !planJob.busy && (
              <Button
                variant="ghost"
                size="sm"
                className="!px-0 text-accent"
                onClick={() => window.dispatchEvent(new Event("advisor:start"))}
              >
                Bàn dài hơn có lợi không?
              </Button>
            )}
          </div>
        </Disclosure>
      </Section>
      {showTime && (
        <Section title="Thời gian tối đa" attrs={{ "data-setting": "time_budget" }}>
          <Seg
            label="Thời gian tối đa"
            value={settings.timeBudget}
            options={[1, 3, 5, 10].map((m) => ({ v: m, label: `${m} phút` }))}
            onChange={(v) => patchSettings({ timeBudget: v })}
            className="w-full"
          />
          <p className="mt-1.5 text-[12.5px] text-muted">Bấm Dừng bất kỳ lúc nào để giữ kết quả tốt nhất đã có.</p>
        </Section>
      )}
    </>
  );
}
