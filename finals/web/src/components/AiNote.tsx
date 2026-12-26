import { Info } from "lucide-react";
import { Modal } from "./ui";

export const AI_NOTE = "Phần mềm dùng thuật toán tối ưu hóa kết hợp một mô hình thống kê học trực tuyến để quyết định nên thử những tỷ lệ phối cỡ nào. Mọi kết quả đều được tính lại và kiểm tra độc lập (vị trí, hình dạng, chiều hướng, đủ bộ, đúng đơn hàng) trước khi hiển thị. Dữ liệu đơn hàng chỉ được xử lý trên máy chủ để phục vụ phép tính.";

export function AiNoteButton({ open, setOpen }: { open: boolean; setOpen: (b: boolean) => void }) {
  return (
    <>
      <button title="Minh bạch AI" aria-label="Minh bạch AI" className="btn btn-sm" onClick={() => setOpen(true)} data-testid="ai-note"><Info size={18} /></button>
      {open && (
        <Modal title="Minh bạch AI" onClose={() => setOpen(false)} footer={<button className="btn btn-primary" onClick={() => setOpen(false)}>Đã hiểu</button>}>
          <div className="space-y-3 text-[13.5px] leading-relaxed">
            <p>{AI_NOTE}</p>
            <ul className="list-disc space-y-1 pl-5 text-muted">
              <li>Thuật toán tối ưu xếp chi tiết lên khổ vải; mô hình thống kê chỉ gợi ý thứ tự thử các tỷ lệ cỡ.</li>
              <li>Bảng chỉ tiêu và hình vẽ được tính từ tọa độ đỉnh của từng chi tiết, không dùng số cài sẵn.</li>
              <li>Khi chỉnh tay, phần mềm tính lại chiều dài và chỉ tiêu ngay tại máy, rồi nhờ máy chủ kiểm tra lại toàn bộ phương án.</li>
            </ul>
          </div>
        </Modal>)}
    </>
  );
}
