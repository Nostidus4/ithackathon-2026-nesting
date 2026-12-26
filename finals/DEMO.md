# Luồng demo 5 phút: "Từ một câu nói đến bàn cắt"
Một đơn hàng, một luồng liền mạch, giám khảo được tự tay thử.

| Lúc | Trên màn hình | Người nói |
|---|---|---|
| 0:00–0:30 | Mở file đơn hàng, thấy số lượng S/M/L/XL và bộ rập | Bài toán: đủ từng cỡ, tốn ít vải nhất, sơ đồ phải nằm gọn trên bàn cắt |
| 0:30–1:00 | Gõ: "Bàn cắt 8 mét, tối đa 80 lớp, cho xoay tự do". Trợ lý điền thông số, người dùng bấm xác nhận | AI hiểu lời nói của xưởng; con số do thuật toán tính |
| 1:00–2:15 | Bấm chạy 60 giây. Sơ đồ được xếp trực tiếp, đường hiệu suất tăng dần | Giải thích: mô hình học ngay khi chạy để chọn tỷ lệ cỡ, ghép sơ đồ tốt, quy hoạch nguyên chốt số lớp |
| 2:15–3:00 | Kết quả: 3 phương án, đủ số lượng, hợp lệ, vạch bàn cắt và phần còn dư | Đọc hiệu suất và tổng mét vải đang hiện trên màn hình |
| 3:00–4:15 | Mời giám khảo xóa hoặc kéo một chi tiết: báo thiếu/chồng ngay. Khóa vài chi tiết, bấm giác lại 15 giây | Con người vẫn làm chủ; phần mềm giữ nguyên chi tiết đã khóa |
| 4:15–4:45 | Hỏi trợ lý "Vì sao chọn phương án này?", xuất báo cáo và JSON, thả JSON vào tab Kiểm tra file | Kết quả được kiểm tra độc lập với thuật toán |
| 4:45–5:00 | Slide hướng phát triển | Chụp ảnh rập thành file, quy ra tiền, dự báo chạy thêm có đáng không, kết nối máy cắt |

**Dự phòng:** mất mạng thì trợ lý tắt, điền tay ba ô, các bước khác không đổi. Chạy sẵn cùng đơn hàng trước giờ demo và giữ trong bảng so sánh để mở lại nếu cần (nói rõ đó là kết quả chạy trước).
