import { useEffect, useMemo, useState } from "react";
import { useApp } from "../store";
import type { Plan } from "../types";
import { area } from "../geometry";
import { planLabel } from "../planLabel";
import { Disclosure, Field, fmt } from "./ui";
import { dong, dongShort, loadCost, parseEff, parsePrice, planMoney, saveCost, savingAt, signedDong } from "../cost";

/** An amount of money with its exact value in the title when it is shown in short form. */
const Money = ({ v }: { v: number }) => (
  <span className="whitespace-nowrap" title={dongShort(v) !== dong(v) ? dong(v) : undefined}>
    {dongShort(v)}
  </span>
);

/** "Quy ra tiền": the plan's own metres times a fabric price the person typed. Nothing is assumed; an empty price shows no money. */
export function CostCard({ plan }: { plan: Plan }) {
  const { input, plans } = useApp();
  const [txt, setTxt] = useState(loadCost);
  const price = parsePrice(txt.price),
    eff = parseEff(txt.eff);
  const p = "value" in price ? price.value : null,
    e = "value" in eff ? eff.value : null;
  useEffect(() => {
    saveCost({ price: "error" in price ? "" : txt.price, eff: "error" in eff ? "" : txt.eff });
  }, [txt, price, eff]);
  const products = useMemo(() => (input ? Object.values(input.order).reduce((a, n) => a + (n || 0), 0) : 0), [input]);
  const pieceArea = useMemo(
    () =>
      input ? input.pieces.reduce((a, q) => a + area(q.vertices) * q.quantity * (input.order[q.size] ?? 0), 0) : 0,
    [input],
  );
  const money = useMemo(
    () =>
      p != null
        ? planMoney(
            plans.map((x) => x.metrics),
            p,
            products,
          )
        : null,
    [plans, p, products],
  );
  if (!input || !plans.length) return null;
  const idx = plans.findIndex((x) => x.id === plan.id),
    me = money && idx >= 0 ? money[idx] : null;
  const save = p != null && e != null ? savingAt(pieceArea, input.W, e, plan.metrics.total_fabric_m, p) : null;
  const summary = me
    ? `Vải cả đơn ${dongShort(me.fabric)}${me.vsCheapest > 0.5 ? `, hơn phương án rẻ nhất ${dongShort(me.vsCheapest)}` : ", rẻ nhất trong các phương án"}`
    : "Nhập giá vải để quy ra tiền";
  return (
    <section className="card px-4 py-2" aria-label="Quy ra tiền" data-testid="cost-card">
      <Disclosure
        testid="cost-disc"
        title={
          <span className="flex flex-col whitespace-normal sm:flex-row sm:items-baseline sm:gap-3">
            <span>Quy ra tiền</span>
            <span className="text-[12.5px] font-normal text-muted" data-testid="cost-summary">
              {summary}
            </span>
          </span>
        }
      >
        <div className="space-y-4 pb-3 pt-3 text-[13.5px] leading-relaxed">
          <p className="text-muted">
            Nhập giá vải của bạn, phần mềm nhân với số mét vải của phương án đang chọn. Giá không được lưu lên máy chủ,
            chỉ nhớ trên trình duyệt này.
          </p>
          <div className="grid gap-x-4 gap-y-2 sm:grid-cols-2">
            <Field
              label="Giá vải (đồng mỗi mét)"
              unit="đ/m"
              inputMode="decimal"
              placeholder="Ví dụ 60.000"
              autoComplete="off"
              value={txt.price}
              reserve
              data-testid="cost-price"
              error={"error" in price ? price.error : null}
              hint="Gõ 60000, 60.000 hoặc 60k đều được."
              onChange={(ev) => setTxt({ ...txt, price: ev.target.value })}
            />
            <Field
              label="Hiệu suất xưởng đang đạt (không bắt buộc)"
              unit="%"
              inputMode="decimal"
              placeholder="Ví dụ 78"
              autoComplete="off"
              value={txt.eff}
              reserve
              data-testid="cost-eff"
              error={"error" in eff ? eff.error : null}
              hint="Từ 40 đến 99,9. Để so với cách xưởng giác hiện nay."
              onChange={(ev) => setTxt({ ...txt, eff: ev.target.value })}
            />
          </div>
          {me && (
            <>
              <dl className="grid gap-x-6 gap-y-3 sm:grid-cols-3" data-testid="cost-figures">
                <div>
                  <dt className="h-sec">Tiền vải cả đơn</dt>
                  <dd className="num text-[18px] font-semibold" data-testid="cost-total">
                    <Money v={me.fabric} />
                  </dd>
                  <dd className="num text-[12.5px] text-muted">{fmt(plan.metrics.total_fabric_m)} m</dd>
                </div>
                <div>
                  <dt className="h-sec">Tiền vải mỗi sản phẩm</dt>
                  <dd className="num text-[18px] font-semibold" data-testid="cost-each">
                    {me.perProduct == null ? "–" : <Money v={me.perProduct} />}
                  </dd>
                  <dd className="num text-[12.5px] text-muted">{fmt(products, 0)} sản phẩm</dd>
                </div>
                <div>
                  <dt className="h-sec">Tiền phần vải thừa</dt>
                  <dd className="num text-[18px] font-semibold" data-testid="cost-waste">
                    <Money v={me.waste} />
                  </dd>
                  <dd className="num text-[12.5px] text-muted">{fmt(plan.metrics.waste_m)} m vải thừa</dd>
                </div>
              </dl>
              <div>
                <div className="h-sec mb-1">Các phương án, theo số mét vải của từng phương án</div>
                <div className="overflow-x-auto">
                  <table className="tbl" data-testid="cost-table">
                    <thead>
                      <tr>
                        <th>Phương án</th>
                        <th className="text-right">Tiền vải cả đơn</th>
                        <th className="text-right">Hơn phương án rẻ nhất</th>
                      </tr>
                    </thead>
                    <tbody>
                      {plans.map((x, i) => (
                        <tr
                          key={x.id}
                          className={x.id === plan.id ? "bg-accent-soft" : undefined}
                          aria-current={x.id === plan.id ? "true" : undefined}
                        >
                          <td className="font-semibold">
                            {planLabel(x, plans)}
                            {x.id === plan.id && <span className="ml-1.5 font-normal text-muted">đang chọn</span>}
                          </td>
                          <td className="num text-right">
                            <Money v={money![i].fabric} />
                          </td>
                          <td className="num text-right">
                            {money![i].vsCheapest < 0.5 ? (
                              <span className="text-good">rẻ nhất</span>
                            ) : (
                              <>{signedDong(money![i].vsCheapest)}</>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </>
          )}
          {save && p != null && e != null && (
            <p
              className={
                "rounded border p-2.5 text-[13.5px] " +
                (save.worse ? "border-warn/50 bg-warn-soft" : "border-line bg-surface2")
              }
              data-testid="cost-saving"
              role="status"
            >
              {save.worse ? (
                <>
                  Phương án này <b>dùng nhiều hơn</b> mức xưởng đang đạt: cần {fmt(plan.metrics.total_fabric_m)} m,
                  trong khi hiệu suất {fmt(e, 1)}% chỉ tốn {fmt(plan.metrics.total_fabric_m + save.metres)} m. Hơn{" "}
                  {fmt(-save.metres)} m, tương đương{" "}
                  <b>
                    <Money v={-save.money} />
                  </b>
                  .
                </>
              ) : (
                <>
                  Với hiệu suất xưởng {fmt(e, 1)}%, đơn này cần {fmt(plan.metrics.total_fabric_m + save.metres)} m vải.
                  Phương án này cần {fmt(plan.metrics.total_fabric_m)} m, <b>bớt {fmt(save.metres)} m</b>, tương đương{" "}
                  <b>
                    <Money v={save.money} />
                  </b>
                  .
                </>
              )}
              <span className="mt-1 block text-[12.5px] text-muted">
                Tính từ tổng diện tích chi tiết của đơn này chia cho khổ vải và hiệu suất bạn nhập.
              </span>
            </p>
          )}
        </div>
      </Disclosure>
    </section>
  );
}
