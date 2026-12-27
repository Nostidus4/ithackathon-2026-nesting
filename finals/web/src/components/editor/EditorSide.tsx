import clsx from "clsx";
import { Check, History, Plus, X } from "lucide-react";
import type { Item } from "./types";
import type { SetInfo } from "../../metrics";
import { AnimatedNumber, Badge, fmt } from "../ui";

export interface SideProps {
  open: boolean;
  onClose: () => void;
  selItems: Item[];
  one: Item | null;
  len: number;
  eff: number;
  itemCount: number;
  overlapCount: number;
  outsideCount: number;
  lockedCount: number;
  valid: boolean;
  problems: string[];
  algoLen: number;
  dLen: number;
  dEff: number;
  dFab: number;
  layers: number;
  vanishedCount: number;
  missing: SetInfo[];
  removed: Item[];
  removedGroups: [number, Item[]][];
  restore: (uids: number[]) => void;
  vName: string;
  setVName: (v: string) => void;
  vNote: string;
  setVNote: (v: string) => void;
  history: { label: string }[];
  hi: number;
  goto: (i: number) => void;
}
const sgn = (v: number, d: number) => (v > 0 ? "+" : "") + fmt(v, d);

/** Right column of the editor: selection, live numbers, comparison with the algorithm, completeness, deleted pieces, save notes, history. A bottom sheet on a phone. */
export function EditorSide(p: SideProps) {
  const { dLen, dEff, dFab } = p;
  return (
    <aside
      className={clsx(
        "scroll-thin z-40 space-y-4 overflow-auto bg-white p-3 text-[13px] lg:static lg:block lg:max-h-none lg:w-[320px] lg:shrink-0 lg:border-l lg:shadow-none",
        p.open
          ? "fixed inset-x-0 bottom-0 max-h-[62vh] border-t border-line-strong shadow-[0_-8px_24px_rgba(15,26,34,.18)]"
          : "hidden",
      )}
      data-testid="editor-strip"
      aria-label="Thông tin sơ đồ"
    >
      <button className="btn btn-sm w-full lg:hidden" onClick={p.onClose}>
        <X size={14} />
        Đóng thông tin
      </button>
      <div>
        <div className="h-sec mb-1">Đang chọn</div>
        {p.selItems.length === 0 ? (
          <div className="text-muted">Bấm vào chi tiết để chọn. Shift + bấm để chọn thêm. Kéo để di chuyển.</div>
        ) : p.one ? (
          <div>
            {p.one.p.piece_id}{" "}
            <span className="text-muted">
              cỡ {p.one.p.size}, bộ {p.one.p.set_id}, góc {p.one.p.rotation ?? 0}°
            </span>{" "}
            {p.one.locked && <Badge kind="neutral">đã khóa</Badge>}
          </div>
        ) : (
          <div>{p.selItems.length} chi tiết</div>
        )}
      </div>
      <div>
        <div className="h-sec mb-1">Trạng thái sơ đồ (tính tại máy)</div>
        <dl className="num grid grid-cols-2 gap-x-3 gap-y-0.5">
          <dt className="text-muted">Chiều dài</dt>
          <dd className="text-right font-semibold">
            <AnimatedNumber value={p.len / 1000} decimals={2} duration={450} /> m
          </dd>
          <dt className="text-muted">Hiệu suất</dt>
          <dd className="text-right font-semibold">
            <AnimatedNumber value={p.eff} decimals={2} duration={450} />%
          </dd>
          <dt className="text-muted">Chi tiết</dt>
          <dd className="text-right">{p.itemCount}</dd>
          <dt className="text-muted">Chồng lấn</dt>
          <dd className={clsx("text-right font-semibold", p.overlapCount ? "text-bad" : "text-good")}>
            {p.overlapCount ? `${p.overlapCount} chi tiết` : "Không"}
          </dd>
          <dt className="text-muted">Ngoài vải</dt>
          <dd className={clsx("text-right font-semibold", p.outsideCount ? "text-bad" : "text-good")}>
            {p.outsideCount ? `${p.outsideCount} chi tiết` : "Không"}
          </dd>
          <dt className="text-muted">Đã khóa</dt>
          <dd className="text-right">{p.lockedCount}</dd>
        </dl>
      </div>
      <div data-testid="delta">
        <div className="h-sec mb-1">So với kết quả thuật toán</div>
        {!p.valid ? (
          <div className="text-[12.5px] text-muted" data-testid="delta-na">
            Chưa so sánh được vì {p.problems.join(", ")}. Sơ đồ chỉ được tính là tiết kiệm khi hợp lệ và đủ bộ.
          </div>
        ) : (
          <>
            <dl className="num grid grid-cols-2 gap-x-3 gap-y-0.5">
              <dt className="text-muted">Dài thuật toán</dt>
              <dd className="text-right">{fmt(p.algoLen / 1000, 3)} m</dd>
              <dt className="text-muted">Chênh chiều dài</dt>
              <dd
                className={clsx("text-right font-semibold", dLen > 0.5 ? "text-bad" : dLen < -0.5 ? "text-good" : "")}
              >
                {sgn(dLen, 1)} mm
              </dd>
              <dt className="text-muted">Chênh hiệu suất</dt>
              <dd
                className={clsx(
                  "text-right font-semibold",
                  dEff < -0.005 ? "text-bad" : dEff > 0.005 ? "text-good" : "",
                )}
              >
                {sgn(dEff, 2)} điểm %
              </dd>
              <dt className="text-muted">Vải toàn đơn ({p.layers} lớp)</dt>
              <dd
                className={clsx(
                  "text-right font-semibold",
                  dFab > 0.0005 ? "text-bad" : dFab < -0.0005 ? "text-good" : "",
                )}
                data-testid="delta-fabric"
              >
                {dFab > 0.0005 ? "+" : ""}
                <AnimatedNumber value={dFab} decimals={3} duration={500} /> m
              </dd>
            </dl>
            <div className="mt-0.5 text-[11.5px] text-muted">
              {dFab > 0.0005
                ? "Chỉnh tay đang tốn thêm vải."
                : dFab < -0.0005
                  ? "Chỉnh tay đang tiết kiệm vải."
                  : "Bằng kết quả thuật toán."}
            </div>
          </>
        )}
      </div>
      <div data-testid="missing-list">
        <div className="h-sec mb-1">Kiểm tra đủ bộ</div>
        {p.missing.length === 0 && p.vanishedCount === 0 && p.itemCount > 0 ? (
          <div className="flex items-center gap-1 text-good">
            <Check size={14} />
            Mọi bộ đều đủ chi tiết.
          </div>
        ) : p.missing.length === 0 ? (
          <div className="text-bad">
            {p.itemCount === 0 ? "Đã xóa hết chi tiết." : "Có bộ đã bị xóa hết chi tiết, xem phần cảnh báo phía trên."}
          </div>
        ) : (
          <ul className="space-y-1.5">
            {p.missing.map((s) => (
              <li key={s.set_id} className="rounded border border-bad/40 bg-bad-soft p-1.5 text-bad">
                <b>
                  Bộ {s.set_id} (cỡ {s.size})
                </b>{" "}
                còn thiếu: {s.missing.map((m) => `${m.piece_id} (${m.need - m.have})`).join(", ")}
                {s.extra.length > 0 && <div>Thừa: {s.extra.map((m) => m.piece_id).join(", ")}</div>}
                <div className="mt-1 flex flex-wrap gap-1">
                  {p.removed
                    .filter((r) => r.p.set_id === s.set_id)
                    .map((r) => (
                      <button
                        key={r.uid}
                        className="btn btn-sm !border-bad/50 !text-bad"
                        onClick={() => p.restore([r.uid])}
                      >
                        <Plus size={12} />
                        {r.p.piece_id}
                      </button>
                    ))}
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>
      {p.removedGroups.length > 0 && (
        <div>
          <div className="h-sec mb-1">Chi tiết đã xóa</div>
          <ul className="space-y-1">
            {p.removedGroups.map(([sid, g]) => (
              <li key={sid} className="flex items-center justify-between gap-2 rounded border border-line p-1.5">
                <span>
                  Bộ {sid}: {g.map((x) => x.p.piece_id).join(", ")}
                </span>
                <button
                  className="btn btn-sm shrink-0"
                  onClick={() => p.restore(g.map((x) => x.uid))}
                  data-testid="restore"
                >
                  <Plus size={12} />
                  Thêm lại
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
      <div>
        <div className="h-sec mb-1">Lưu thành bản riêng</div>
        <input
          className="field mb-1"
          value={p.vName}
          onChange={(e) => p.setVName(e.target.value)}
          maxLength={60}
          placeholder="Tên bản lưu (không bắt buộc)"
          aria-label="Tên bản lưu"
          data-testid="version-name"
        />
        <input
          className="field"
          value={p.vNote}
          onChange={(e) => p.setVNote(e.target.value)}
          maxLength={200}
          placeholder="Ghi chú, ví dụ: dời tay 3 chi tiết"
          aria-label="Ghi chú bản lưu"
          data-testid="version-note"
        />
        <div className="mt-0.5 text-[11.5px] text-muted">
          Khi bấm Lưu, bản này cũng được lưu lên máy chủ và kiểm tra độc lập.
        </div>
      </div>
      <div data-testid="history">
        <div className="h-sec mb-1 flex items-center gap-1">
          <History size={13} />
          Lịch sử chỉnh sửa
        </div>
        <ol className="max-h-48 space-y-0.5 overflow-auto">
          {p.history.map((h, i) => (
            <li key={i}>
              <button
                className={clsx(
                  "flex w-full items-center gap-2 rounded px-1.5 py-0.5 text-left text-[12.5px] hover:bg-surface2 focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent",
                  i === p.hi
                    ? "bg-accent-soft font-semibold text-accent"
                    : i > p.hi
                      ? "text-muted line-through decoration-line-strong"
                      : "",
                )}
                onClick={() => p.goto(i)}
                aria-current={i === p.hi}
              >
                <span className="num w-5 text-right text-muted">{i}</span>
                {h.label}
              </button>
            </li>
          ))}
        </ol>
      </div>
      <div className="text-[12px] text-muted">
        Bấm <kbd className="rounded border border-line-strong bg-white px-1">?</kbd> để xem phím tắt. Phần chồng lấn
        được tô đỏ ngay khi kéo.
      </div>
    </aside>
  );
}
