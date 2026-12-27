import { useCallback, useEffect, useState } from "react";
import { ChevronRight, History, Trash2, Upload } from "lucide-react";
import { useApp } from "../store";
import { dbApi, fmtBytes, fmtDate, type Me, type OrderRow } from "../dbApi";
import { Button, EmptyState, fmt, useToast } from "./ui";
import { Failed, Loading, Rename, UndoRow, delMsg, sizesText, useUndoDelete } from "./HistoryParts";

export function Notice() {
  return (
    <p className="rounded bg-surface2 px-3 py-2 text-[12.5px] leading-snug text-muted">
      Đây là lịch sử đã lưu trên máy chủ này cho riêng trình duyệt của bạn, không cần tài khoản. Mỗi kết quả ghi rõ ngày
      giờ tính. Bấm tính lại một đơn luôn tính mới từ đầu, không dùng lại kết quả cũ.
    </p>
  );
}

export function OrderList({ open, onClose }: { open: (id: number) => void; onClose: () => void }) {
  const { loadInput } = useApp();
  const toast = useToast();
  const [rows, setRows] = useState<OrderRow[] | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [me, setMe] = useState<Me | null>(null);
  const load = useCallback(() => {
    setErr(null);
    dbApi
      .orders()
      .then(setRows)
      .catch((e) => setErr((e as Error).message));
    dbApi
      .me()
      .then(setMe)
      .catch(() => setMe(null));
  }, []);
  useEffect(load, [load]);
  const del = useUndoDelete(async (k) => {
    try {
      await dbApi.deleteOrder(+k);
    } catch (e) {
      toast(delMsg(e), "bad");
    }
  }, load);
  // do not show "Đã xóa ... Hoàn tác" for an order that cannot be deleted: look first (a running job blocks it, or it is already gone)
  const askDelete = async (o: OrderRow) => {
    try {
      const d = await dbApi.order(o.order_id);
      if (d.jobs.some((j) => j.status === "running" || j.status === "queued")) {
        toast("Đơn này đang có lượt tính chạy hoặc đang chờ. Hãy dừng trước khi xóa.", "bad");
        return;
      }
    } catch (e) {
      toast(delMsg(e), "bad");
      load();
      return;
    }
    del.schedule(String(o.order_id), o.name);
  };
  const loadOrder = async (o: OrderRow) => {
    try {
      const inp = await dbApi.orderInput(o.order_id);
      loadInput(inp, o.name);
      toast(`Đã nạp đơn «${o.name}». Bấm Tính kế hoạch để tính lại.`, "good");
      onClose();
    } catch (e) {
      toast((e as Error).message, "bad");
    }
  };
  return (
    <>
      <Notice />
      {err ? (
        <Failed msg={err} retry={load} />
      ) : !rows ? (
        <Loading />
      ) : rows.length === 0 && Object.keys(del.pending).length === 0 ? (
        <EmptyState icon={<History size={28} />} title="Chưa có gì được lưu">
          Sau khi bạn bấm Tính kế hoạch, đơn hàng và kết quả sẽ hiện ở đây để mở lại hoặc so sánh.
        </EmptyState>
      ) : (
        <ul className="space-y-2" data-testid="order-list">
          {rows.map((o) =>
            del.pending[o.order_id] ? (
              <UndoRow key={o.order_id} label={o.name} onUndo={() => del.undo(String(o.order_id))} />
            ) : (
              <li
                key={o.order_id}
                className="rounded border border-line p-3 text-[13px] transition-colors hover:border-line-strong"
                data-testid="order-row"
              >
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
                <div className="num mt-0.5 text-muted">
                  {sizesText(o.order)} · khổ {o.W} mm
                </div>
                <div className="mt-0.5 text-muted">
                  {o.n_jobs} lượt tính
                  {o.best_efficiency != null && (
                    <>
                      {" "}
                      · tốt nhất <b className="num text-fg">{fmt(o.best_efficiency)}%</b>
                    </>
                  )}{" "}
                  · dùng gần nhất {fmtDate(o.last_used)}
                </div>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  <Button
                    size="sm"
                    variant="primary"
                    icon={<ChevronRight size={13} />}
                    onClick={() => open(o.order_id)}
                    data-testid="open-order"
                  >
                    Các lượt tính
                  </Button>
                  <Button
                    size="sm"
                    icon={<Upload size={13} />}
                    onClick={() => void loadOrder(o)}
                    data-testid="load-order"
                  >
                    Nạp đơn này
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    className="!text-bad"
                    icon={<Trash2 size={13} />}
                    onClick={() => void askDelete(o)}
                    aria-label={"Xóa đơn " + o.name}
                  >
                    Xóa
                  </Button>
                </div>
              </li>
            ),
          )}
        </ul>
      )}
      <Storage
        me={me}
        onWiped={() => {
          load();
        }}
      />
    </>
  );
}

function Storage({ me, onWiped }: { me: Me | null; onWiped: () => void }) {
  const toast = useToast();
  const [ask, setAsk] = useState(false);
  const [busy, setBusy] = useState(false);
  const wipe = async () => {
    setBusy(true);
    try {
      await dbApi.deleteMe();
      setAsk(false);
      toast("Đã xóa toàn bộ dữ liệu của bạn trên máy chủ.", "good");
      onWiped();
    } catch (e) {
      toast((e as Error).message, "bad");
    } finally {
      setBusy(false);
    }
  };
  return (
    <section
      className="space-y-2 border-t border-line pt-3 text-[12.5px] text-muted"
      aria-label="Dữ liệu đã lưu"
      data-testid="storage"
    >
      <h3 className="h-sec">Dữ liệu của bạn</h3>
      {me ? (
        <p>
          Đang lưu {me.stored.orders} đơn, {me.stored.jobs} lượt tính, {me.stored.plans} phương án (
          {fmtBytes(me.stored.bytes)}). Giữ tối đa {me.limits.retention_days} ngày và {me.limits.max_jobs} lượt tính gần
          nhất; lượt cũ hơn tự bị xóa.
          {!me.saving && <b className="text-bad"> Máy chủ đang không ghi được đĩa nên kết quả mới chỉ giữ tạm.</b>}
        </p>
      ) : (
        <p>Không đọc được thông tin lưu trữ.</p>
      )}
      {!ask ? (
        <Button size="sm" variant="danger" icon={<Trash2 size={13} />} onClick={() => setAsk(true)} data-testid="wipe">
          Xóa dữ liệu của tôi
        </Button>
      ) : (
        <div
          className="rounded border border-bad/50 bg-bad-soft p-3 text-bad"
          role="alertdialog"
          aria-label="Xác nhận xóa dữ liệu"
          data-testid="wipe-confirm"
        >
          <p className="font-semibold">Xóa hết đơn hàng, kết quả, bản chỉnh tay và link chia sẻ của trình duyệt này?</p>
          <p className="mt-0.5">Việc này không hoàn tác được. Các lượt tính đang chạy sẽ bị dừng.</p>
          <div className="mt-2 flex gap-1.5">
            <Button size="sm" variant="danger" loading={busy} onClick={() => void wipe()} data-testid="wipe-yes">
              Xóa tất cả
            </Button>
            <Button size="sm" onClick={() => setAsk(false)}>
              Giữ lại
            </Button>
          </div>
        </div>
      )}
    </section>
  );
}
