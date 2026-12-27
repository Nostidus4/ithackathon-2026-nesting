import { useEffect, useState } from "react";
import { Lock, AlertTriangle } from "lucide-react";
import { dbApi, fmtDate, MODE_VN, type Shared } from "../dbApi";
import { Badge, Skeleton, fmt, plainName } from "./ui";
import { MarkerViewer } from "./MarkerViewer";
import { sizesText } from "./HistoryParts";
import { setSizeOrder } from "../colors";

/** Read-only page for a shared plan (#/xem/<token>). No cookie needed, no editing. */
export default function SharedView({ token }: { token: string }) {
  const [d, setD] = useState<Shared | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [idx, setIdx] = useState(0);
  useEffect(() => {
    dbApi
      .shared(token)
      .then(setD)
      .catch((e) => setErr((e as Error).message));
  }, [token]);
  useEffect(() => {
    document.title = "Phương án được chia sẻ (chỉ xem)";
  }, []);
  const m = d?.plan.markers[idx];
  if (d) setSizeOrder(Object.keys(d.order.order)); // this page has its own order: its sizes get their colours
  return (
    <main className="mx-auto max-w-[1100px] space-y-4 p-4" data-testid="shared-view">
      <header className="flex flex-wrap items-center gap-3 border-b border-line pb-3">
        <img src="/images/nep.svg?v=2" width="72" alt="Nếp" />
        <h1 className="text-[17px] font-semibold">Phương án được chia sẻ</h1>
        <Badge kind="neutral">
          <Lock size={11} />
          Chỉ xem
        </Badge>
        <a className="btn btn-sm ml-auto" href="/">
          Mở ứng dụng
        </a>
      </header>
      {err ? (
        <div className="rounded border border-bad/50 bg-bad-soft p-4 text-[14px] text-bad" role="alert">
          <div className="mb-1 flex items-center gap-1.5 font-semibold">
            <AlertTriangle size={15} />
            Không mở được
          </div>
          Đường dẫn này không còn hiệu lực hoặc đã bị thu hồi.
        </div>
      ) : !d ? (
        <div className="space-y-2" aria-busy="true">
          <Skeleton style={{ height: 28, width: "40%" }} />
          <Skeleton style={{ height: 260 }} />
        </div>
      ) : (
        <>
          <section className="card space-y-1 p-4">
            <h2 className="text-[16px] font-semibold">{plainName(d.plan.name)}</h2>
            <p className="text-[13px] text-muted">
              Đơn «{d.order.name}», khổ {d.order.W} mm · {sizesText(d.order.order).split(" · ").join(", ")} · tính lúc{" "}
              {fmtDate(d.job.created_at)} · {MODE_VN[d.job.mode] ?? d.job.mode}
            </p>
            <dl className="num mt-1 grid grid-cols-2 gap-3 text-[13px] sm:grid-cols-4">
              <div>
                <dt className="text-muted">Tổng vải</dt>
                <dd className="text-[18px] font-semibold">{fmt(d.plan.metrics.total_fabric_m)} m</dd>
              </div>
              <div>
                <dt className="text-muted">Hiệu suất</dt>
                <dd className="text-[18px] font-semibold">{fmt(d.plan.metrics.efficiency)}%</dd>
              </div>
              <div>
                <dt className="text-muted">Sơ đồ / bàn trải</dt>
                <dd className="text-[18px] font-semibold">
                  {d.plan.metrics.n_markers} / {d.plan.metrics.n_spreads}
                </dd>
              </div>
              <div>
                <dt className="text-muted">Kiểm tra độc lập</dt>
                <dd>
                  {d.plan.validation.ok ? (
                    <Badge kind="good">Hợp lệ</Badge>
                  ) : (
                    <Badge kind="bad">{d.plan.validation.errors.length} lỗi</Badge>
                  )}
                </dd>
              </div>
            </dl>
            {d.plan.note && <p className="pt-1 text-[13px]">{d.plan.note}</p>}
          </section>
          <div className="flex flex-wrap gap-1.5" role="group" aria-label="Chọn sơ đồ">
            {d.plan.markers.map((x, i) => (
              <button
                key={x.marker_id}
                className={"btn btn-sm" + (i === idx ? " btn-on" : "")}
                aria-pressed={i === idx}
                onClick={() => setIdx(i)}
              >
                Sơ đồ {x.marker_id} · {fmt(x.length_mm / 1000)} m
              </button>
            ))}
          </div>
          {m && (
            <div className="card overflow-hidden">
              <MarkerViewer
                key={idx}
                className="h-[clamp(300px,calc(100vh-360px),620px)] border-0"
                placements={m.placements}
                W={d.order.W}
                length={m.length_mm}
                colorBy="size"
                labels={false}
                compact
                presentation
                fitKey={"sh" + idx}
              />
            </div>
          )}
        </>
      )}
    </main>
  );
}
