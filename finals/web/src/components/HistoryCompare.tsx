import { useCallback, useEffect, useState } from "react";
import { Check, X, Share2 } from "lucide-react";
import clsx from "clsx";
import { dbApi, fmtDate, MODE_VN, type CompareRow, type OrderRow } from "../dbApi";
import { Badge, Button, EmptyState, fmt } from "./ui";
import ShareControl from "./ShareControl";
import { maxOf } from "../safe";
import { BackBtn, Failed, Loading } from "./HistoryParts";

export function Compare({ id, back }: { id: number; back: () => void }) {
  const [d, setD] = useState<{ order: OrderRow; plans: CompareRow[] } | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [sh, setSh] = useState<string | null>(null);
  const load = useCallback(() => {
    setErr(null);
    dbApi
      .compare(id)
      .then(setD)
      .catch((e) => setErr((e as Error).message));
  }, [id]);
  useEffect(load, [load]);
  if (err)
    return (
      <>
        <BackBtn back={back} />
        <Failed msg={err} retry={load} />
      </>
    );
  if (!d)
    return (
      <>
        <BackBtn back={back} />
        <Loading />
      </>
    );
  const skipped = d.plans.filter((p) => p.job_kind !== "plan" && p.source !== "edited").length; // a single-marker ratio run covers a few sets, not the order: not comparable
  const plans = d.plans.filter((p) => p.job_kind === "plan" || p.source === "edited");
  const best = plans.find((p) => p.valid);
  const maxF = Math.max(maxOf(plans.map((p) => p.total_fabric_m)), 1);
  const key = (p: CompareRow) => p.job_id + p.code;
  return (
    <>
      <BackBtn back={back} />
      <h3 className="text-[15px] font-semibold">{d.order.name}</h3>
      <p className="text-[12.5px] text-muted">
        Mỗi lượt tính lấy phương án tốt nhất của nó, cộng các bản chỉnh tay đã lưu. Hợp lệ xếp trước, ít vải nhất lên
        đầu. Mỗi dòng ghi ngày tính.
      </p>
      {skipped > 0 && (
        <p className="text-[12px] text-muted" data-testid="compare-skipped">
          {skipped} lần giác theo cỡ không đưa vào bảng vì chỉ phủ một sơ đồ, không phủ cả đơn.
        </p>
      )}
      {plans.length === 0 ? (
        <EmptyState title="Chưa có phương án để so sánh">Hãy tính kế hoạch cho đơn này.</EmptyState>
      ) : (
        <ul className="space-y-2" data-testid="compare-list">
          {plans.map((p) => {
            const isBest = best && key(p) === key(best);
            const dF = best ? p.total_fabric_m - best.total_fabric_m : 0;
            return (
              <li
                key={key(p)}
                className={clsx(
                  "rounded border p-3 text-[13px]",
                  isBest ? "border-good/60 bg-good-soft" : "border-line",
                )}
                data-testid="compare-row"
                data-best={isBest ? "1" : undefined}
              >
                <div className="flex flex-wrap items-center gap-2">
                  {isBest && (
                    <Badge kind="good">
                      <Check size={11} />
                      Tốt nhất
                    </Badge>
                  )}
                  <b>{p.source === "edited" ? `Bản chỉnh tay ${p.code}` : p.name}</b>
                  {!p.valid && (
                    <Badge kind="bad">
                      <X size={11} />
                      Chưa hợp lệ
                    </Badge>
                  )}
                  <span className="text-muted">
                    {p.job_name} · {fmtDate(p.job_created_at)}
                  </span>
                </div>
                <div className="my-1.5 h-1.5 overflow-hidden rounded bg-line" aria-hidden>
                  <div
                    className={clsx("h-full origin-left", isBest ? "bg-good" : "bg-accent")}
                    style={{ width: `${(p.total_fabric_m / maxF) * 100}%` }}
                  />
                </div>
                <dl className="num grid grid-cols-2 gap-x-3 gap-y-0.5 text-muted sm:grid-cols-3">
                  <div>
                    <dt className="inline">Vải: </dt>
                    <dd className="inline font-semibold text-fg">{fmt(p.total_fabric_m)} m</dd>
                    {best && !isBest && p.valid && dF >= 0.005 && <span className="ml-1 text-bad">(+{fmt(dF)})</span>}
                  </div>
                  <div>
                    <dt className="inline">Hiệu suất: </dt>
                    <dd className="inline font-semibold text-fg">{fmt(p.efficiency)}%</dd>
                  </div>
                  <div>
                    <dt className="inline">Sơ đồ: </dt>
                    <dd className="inline text-fg">{p.n_markers}</dd>
                  </div>
                  <div>
                    <dt className="inline">Bàn trải: </dt>
                    <dd className="inline text-fg">{p.n_spreads}</dd>
                  </div>
                  <div>
                    <dt className="inline">Định mức: </dt>
                    <dd className="inline text-fg">{fmt(p.consumption_avg_m, 4)} m/sp</dd>
                  </div>
                  <div>
                    <dt className="inline">Chế độ: </dt>
                    <dd className="inline text-fg">{MODE_VN[p.settings.mode] ?? p.settings.mode}</dd>
                  </div>
                </dl>
                {p.note && <p className="mt-1">{p.note}</p>}
                <div className="mt-1.5 flex flex-wrap gap-1.5">
                  <a className="btn btn-sm" href={`/api/jobs/${p.job_id}/export?plan=${p.code}`} download>
                    File kết quả
                  </a>
                  <Button
                    size="sm"
                    variant="ghost"
                    icon={<Share2 size={13} />}
                    onClick={() => setSh(sh === key(p) ? null : key(p))}
                    aria-expanded={sh === key(p)}
                  >
                    Chia sẻ
                  </Button>
                </div>
                {sh === key(p) && (
                  <div className="mt-2 border-t border-line pt-2">
                    <ShareControl jobId={p.job_id} code={p.code} shared={p.shared} onChange={load} />
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </>
  );
}
