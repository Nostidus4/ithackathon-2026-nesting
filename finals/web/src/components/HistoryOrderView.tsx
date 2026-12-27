import { useCallback, useEffect, useState } from "react";
import { FolderOpen, GitCompare, Trash2, Upload } from "lucide-react";
import { useApp } from "../store";
import { api } from "../api";
import { dbApi, fmtDate, KIND_VN, MODE_VN, type JobRow, type OrderDetail } from "../dbApi";
import { Settings } from "../types";
import { Badge, Button, EmptyState, fmt, useToast } from "./ui";
import { BackBtn, Failed, Loading, Rename, UndoRow, delMsg, sizesText, useUndoDelete } from "./HistoryParts";

export function OrderView({
  id,
  back,
  compare,
  onClose,
}: {
  id: number;
  back: () => void;
  compare: () => void;
  onClose: () => void;
}) {
  const { loadInput, patchSettings, planJob, ratioJob } = useApp();
  const toast = useToast();
  const [o, setO] = useState<OrderDetail | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [opening, setOpening] = useState<string | null>(null);
  const [showScratch, setShowScratch] = useState(false);
  const load = useCallback(() => {
    setErr(null);
    dbApi
      .order(id)
      .then(setO)
      .catch((e) => setErr((e as Error).message));
  }, [id]);
  useEffect(load, [load]);
  const del = useUndoDelete(async (k) => {
    try {
      await dbApi.deleteJob(k);
    } catch (e) {
      toast(delMsg(e), "bad");
    }
  }, load);
  const reopen = async (j: JobRow) => {
    if (!o) return;
    setOpening(j.job_id);
    try {
      const [inp, st] = await Promise.all([dbApi.orderInput(o.order_id), api.job(j.job_id)]);
      loadInput(inp, o.name);
      const L = j.settings.limits;
      const lim = (v: number | null) => (v == null ? { auto: true, value: "" } : { auto: false, value: String(v) });
      patchSettings({
        mode: j.settings.mode as Settings["mode"],
        timeBudget: Math.round(j.settings.time_budget_s / 60),
        limits: { max_layers: lim(L.max_layers), max_sets: lim(L.max_sets), max_length: lim(L.max_length) },
      } as Partial<Settings>);
      window.setTimeout(() => {
        if (j.kind === "plan") planJob.load(st);
        else {
          ratioJob.load(st);
          window.dispatchEvent(new CustomEvent("app:tab", { detail: "ratio" }));
        }
        toast(
          `Đang xem kết quả đã lưu lúc ${fmtDate(j.created_at)}. Bấm ${j.kind === "plan" ? "Tính kế hoạch" : "Giác sơ đồ"} để tính lại từ đầu.`,
          "info",
        );
      }, 60);
      onClose();
    } catch (e) {
      toast((e as Error).message, "bad");
    } finally {
      setOpening(null);
    }
  };
  if (err)
    return (
      <>
        <BackBtn back={back} />
        <Failed msg={err} retry={load} />
      </>
    );
  if (!o)
    return (
      <>
        <BackBtn back={back} />
        <Loading />
      </>
    );
  const scratch = o.jobs.filter((j) => j.kind === "renest");
  const jobs = showScratch ? o.jobs : o.jobs.filter((j) => j.kind !== "renest"); // "Giác lại" from the editor is scratch work: quiet by default
  return (
    <>
      <BackBtn back={back} />
      <div className="flex items-center gap-2">
        <Rename
          value={o.name}
          label="đơn hàng"
          onSave={async (n) => {
            try {
              await dbApi.renameOrder(o.order_id, n);
              load();
            } catch (e) {
              toast((e as Error).message, "bad");
            }
          }}
        />
      </div>
      <div className="num text-[13px] text-muted">
        {sizesText(o.order)} · khổ {o.W} mm
      </div>
      <div className="flex flex-wrap gap-1.5">
        <Button
          size="sm"
          icon={<Upload size={13} />}
          onClick={async () => {
            try {
              loadInput(await dbApi.orderInput(o.order_id), o.name);
              toast(`Đã nạp đơn «${o.name}».`, "good");
              onClose();
            } catch (e) {
              toast((e as Error).message, "bad");
            }
          }}
        >
          Nạp đơn này
        </Button>
        <Button
          size="sm"
          variant="primary"
          icon={<GitCompare size={13} />}
          onClick={compare}
          disabled={jobs.length === 0}
          data-testid="to-compare"
        >
          So sánh các lần chạy
        </Button>
      </div>
      {jobs.length === 0 && Object.keys(del.pending).length === 0 ? (
        <EmptyState title="Đơn này chưa có lượt tính">Bấm Tính kế hoạch để tạo kết quả đầu tiên.</EmptyState>
      ) : (
        <ul className="space-y-2" data-testid="job-list">
          {jobs.map((j) =>
            del.pending[j.job_id] ? (
              <UndoRow key={j.job_id} label={j.name} onUndo={() => del.undo(j.job_id)} />
            ) : (
              <li key={j.job_id} className="rounded border border-line p-3 text-[13px]" data-testid="job-row">
                <div className="flex flex-wrap items-center gap-2">
                  <Rename
                    value={j.name}
                    label="lượt tính"
                    onSave={async (n) => {
                      try {
                        await dbApi.renameJob(j.job_id, n);
                        load();
                      } catch (e) {
                        toast((e as Error).message, "bad");
                      }
                    }}
                  />
                  <Badge
                    kind={
                      j.outcome === "ok" || j.status === "done"
                        ? "good"
                        : j.status === "running" || j.status === "queued"
                          ? "info"
                          : "warn"
                    }
                  >
                    {j.status === "done"
                      ? "Xong"
                      : j.status === "running"
                        ? "Đang chạy"
                        : j.status === "queued"
                          ? "Đang chờ"
                          : j.status === "error"
                            ? "Lỗi"
                            : j.status}
                  </Badge>
                </div>
                <div className="mt-0.5 text-muted">
                  Tính lúc <b className="text-fg">{fmtDate(j.created_at)}</b> · {KIND_VN[j.kind] ?? j.kind} ·{" "}
                  {MODE_VN[j.settings.mode] ?? j.settings.mode}
                </div>
                <div className="num mt-0.5 text-muted">
                  {j.efficiency != null ? (
                    <>
                      Hiệu suất {fmt(j.efficiency)}%{j.total_fabric_m != null && <> · {fmt(j.total_fabric_m)} m vải</>}
                      {j.n_markers != null && <> · {j.n_markers} sơ đồ</>}
                    </>
                  ) : (
                    "Chưa có kết quả"
                  )}{" "}
                  · {Math.round(j.elapsed_s)} giây
                </div>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {(j.kind === "plan" || j.kind === "marker") && j.status === "done" && (
                    <Button
                      size="sm"
                      variant="primary"
                      icon={<FolderOpen size={13} />}
                      loading={opening === j.job_id}
                      onClick={() => void reopen(j)}
                      data-testid="reopen-job"
                    >
                      Mở kết quả này
                    </Button>
                  )}
                  {j.status !== "running" && j.status !== "queued" && (
                    <Button
                      size="sm"
                      variant="ghost"
                      className="!text-bad"
                      icon={<Trash2 size={13} />}
                      onClick={() => del.schedule(j.job_id, j.name)}
                      aria-label={"Xóa lượt " + j.name}
                    >
                      Xóa
                    </Button>
                  )}
                </div>
              </li>
            ),
          )}
        </ul>
      )}
      {scratch.length > 0 && (
        <button
          className="text-[12.5px] text-muted underline"
          onClick={() => setShowScratch((v) => !v)}
          data-testid="toggle-scratch"
        >
          {showScratch ? "Ẩn" : "Hiện"} {scratch.length} lần giác lại trong trình chỉnh tay (chưa lưu thành phiên bản)
        </button>
      )}
    </>
  );
}
