import { useState } from "react";
import { Drawer } from "./ui";
import { OrderList } from "./HistoryOrders";
import { OrderView } from "./HistoryOrderView";
import { Compare } from "./HistoryCompare";

type View = { v: "list" } | { v: "order"; id: number } | { v: "compare"; id: number };
export default function HistoryDrawer({ onClose }: { onClose: () => void }) {
  const [view, setView] = useState<View>({ v: "list" });
  const title =
    view.v === "list" ? "Lịch sử đã lưu" : view.v === "order" ? "Các lượt tính của đơn" : "So sánh các lần chạy";
  return (
    <Drawer title={title} onClose={onClose}>
      <div
        key={view.v + ("id" in view ? view.id : "")}
        className="nep-rise space-y-3"
        data-testid={"history-" + view.v}
      >
        {view.v === "list" && <OrderList open={(id) => setView({ v: "order", id })} onClose={onClose} />}
        {view.v === "order" && (
          <OrderView
            id={view.id}
            back={() => setView({ v: "list" })}
            compare={() => setView({ v: "compare", id: view.id })}
            onClose={onClose}
          />
        )}
        {view.v === "compare" && <Compare id={view.id} back={() => setView({ v: "order", id: view.id })} />}
      </div>
    </Drawer>
  );
}
