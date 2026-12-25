# 31 — Nhật ký đêm 23→24/12: đo, lý do, cập nhật thuật toán

Mỗi mục: giả thuyết → số đo → vì sao đúng/sai → quyết định. Số liệu chi tiết ở file `exp_V4_*.md` tương ứng.

## 1. Ghép hai khối khác nhau xen kẽ — KHÔNG CHẠY (`exp_V4_hetero_blocks_feasibility.md`)
- Giả thuyết: khe hở lặp theo khối, nên xen kẽ hai khối khác nhau sẽ lấp được.
- Số đo: khoảng trống vừa+rộng 11.5 điểm = 7.9 trong khối + 2.1 chỗ nối + 0.2 đầu tấm; 95 % khoảng trống trong khối là cùng một lỗ lặp lại; 1725 cặp khối: lợi tối đa 0.96 mm/kit.
- Vì sao sai: đổi cách ghép chỉ tác động chỗ nối (19 % khoảng trống), và solver đã ghép khối khác loại ở chỗ có lợi. Lỗ nằm bên trong khối không bị ảnh hưởng bởi khối bên cạnh.
- Quyết định: bỏ. Đòn bẩy là cách xây khối.

## 2. KAS v4 (preset gộp + ép cuối mạnh hơn + cắt pha tìm kiếm) — CHƯA CÓ LỢI (`exp_V4_combined.md`)
- Số đo: 227 và 621, seed 0 và 1, 300 s: không thêm kit; plan n+1 thừa 71–120 mm, sau ép còn thiếu 19–66 mm.
- Vì sao: bước ép cuối chỉ đóng được plan thừa ≤ ~70 mm; các phần mới (vòng ép hai khi thiếu < 15 mm, lọc plan > 80 mm) không được kích hoạt vì đầu vào đã quá dài. Cắt pha tìm kiếm "3 thất bại liên tiếp cùng bề rộng" hầu như không xảy ra ở 60 s (tiết kiệm 0.1–0.8 s / 21 s): 56–58 % thời gian thất bại trong log va chạm là các thất bại KHÔNG liên tiếp ở cùng bề rộng.
- Quyết định: giữ nhánh `algo/v4-combined`, không gộp vào main. Nút thắt là bề rộng khối, không phải bước ép cuối.

## 3. Tổng quan tài liệu về khoảng trống trong khối — ÂM (`exp_V4_literature_interior_void.md`)
- Không có phương pháp đã công bố, có số liệu, vượt solver loại GLS trên dữ liệu may mặc. Học tăng cường: +0.11 điểm (4 mảnh), −3.4 điểm (8 mảnh). Ghép cụm trước: −2.7 điểm.

## 4. Ba phép kiểm không tốn máy (`exp_V4_three_checks.md`)
- A. Kết quả công bố (solver gốc, 1200 s, 16 nhân, xoay rời rạc, không khe hở, tốt nhất của 50 lần): quần 92.3, áo 90.9, albano 89.7, dagli 89.8, mao 86.8, swim 79.8. Không có kết quả xoay tự do nào được lưu.
- B. Hai đầu khối so với giữa khối: mật độ khoảng trống 0.169 so với 0.112, tỉ số 1.50 (CI 1.31–1.73) < ngưỡng 2×. Trần hàm ý 1.12 điểm (CI 0.74–1.52), là cận trên vì dải đầu khối gồm cả khoảng trống chỗ nối dùng chung. → Khối tuần hoàn: trần ≤ ~1 điểm, không ưu tiên.
- C. Định nghĩa util (dev-50): của mình 0.8385; theo chiều dài đã dùng 0.8420; tính cả dải khe 0.5 mm 0.8522; cả hai 0.8557. Không cách tính nào tới 0.89 (còn thiếu 3.4 điểm). README chính thức không có công thức chấm.
- Vì sao quan trọng: khoảng cách với 0.89 KHÔNG giải thích được chỉ bằng định nghĩa. Bỏ khe hở giải thích nhiều nhất ~1.4 điểm.

## Đang chờ
- Ghép cặp lịch việc (k3 → seed thứ hai của k2), 12 set.
- Khe hở 1.0 / 0.5 / 0.01 mm.
- Khả thi của việc lấp khoảng trống trong khối.
