# 06 — So sánh thuật toán & chẩn đoán hạn chế (bản giữa kỳ, 2026-12-13)

Tất cả số liệu: mini_30, 120 s/instance, seed 0, **đo dưới tải CPU ~3x** (sẽ chạy lại có kiểm soát). Sparrow mới có 13–15/30 set.
Script phân rã: inline trong phiên Opus, kết quả lưu `results/bench/waste_decomposition.csv`.

## 1. Kết quả

| Họ | Cấu hình tốt nhất | n/UB (30 set) | Invalid | Ghi chú |
|---|---|---|---|---|
| Mốc sàn shelf | bbox, không xoay | 0.351 | 0 | |
| A · NFP-BLF | 4 góc, area-desc + local search thứ tự | 0.779 | 0 | 11/30 set +1 bộ nhờ local search |
| B · Module tiling | portfolio m=1..3, periodic pitch | **0.794** | 0 | ablation: **greedy không module 0.791 ≈ module** |
| C · Overlap-min (C ext) | 4 góc | 0.755 | 0 | xoay liên tục kém hơn 4 góc (0.719) |
| D · sparrow (SOTA, Rust) | 2 threads, 120 s | 0.810 *(13 set)* | 0 | B trên cùng 13 set: 0.800 |
| Portfolio oracle max(A,B,C) | — | 0.795 | — | **+0.0008 so với B ⇒ A/B/C gần như không bổ sung cho nhau** |

## 2. Phân rã vải thừa (vì sao chưa thêm được 1 bộ)

| | A | B | C | sparrow |
|---|---|---|---|---|
| Mật độ trong phần chiều dài đã dùng | 0.766 | 0.780 | 0.731 | 0.810 |
| Đuôi vải bỏ trống (6000 − x_max)/6000 | 1.6% | 1.4% | 0% | 3.5% |
| Chi phí khe 1 mm (chu vi × 0.5 / A_bộ) | 1.6% | 1.6% | 1.6% | 1.6% |
| **Mật độ cần tăng thêm để có n+1** (trung vị) | 3.5 đ | 3.4 đ | 4.6 đ | 1.9 đ |

**Kết luận phân rã [EVIDENCE]:**
- Khe 1 mm chỉ tốn ~1.6% ⇒ không phải nguyên nhân chính.
- Đuôi vải dư chỉ 1–3% ⇒ không phải nguyên nhân chính.
- **Nguyên nhân chính là mật độ nội tại ~0.77–0.81**: khoảng trống *giữa* các mảnh. Cần +2 đến +4 điểm mật độ để thêm 1 bộ.

## 3. Chẩn đoán từng họ (quan sát layout set_000249: B=13, sparrow=14; set_000048 của A)

| Họ | Làm tốt | Hạn chế cốt lõi (bằng chứng) |
|---|---|---|
| **A · NFP-BLF** | Hợp lệ tuyệt đối; khai thác được "hốc" NFP; nhanh (5 s dựng) | Tham lam theo từng mảnh, **không chủ động lồng ghép** mảnh lớn ⇒ mảnh thân quần đứng thành cột rời rạc (set_000048). Local search chỉ được vài chục lần đánh giá / 120 s (GEOS union chiếm 65% thời gian) |
| **B · Module tiling** | Cấu trúc đều, **khóa liên hoàn giữa các module** (mật độ 1 bộ: 0.545 đứng riêng → 0.771 khi tuần hoàn) | **Lặp lại nguyên vẹn sự kém hiệu quả bên trong module × n lần** (cùng các lỗ trống lặp 13 lần ở set_000249). Mảnh nhỏ (đai, nẹp) được xếp thành cột riêng thay vì lấp lỗ. Search bão hòa sớm (30 s ≈ 120 s) |
| **C · Overlap-min (của nhóm)** | Mô hình tốt cho bài toán quyết định "n bộ có vừa không"; xoay liên tục về lý thuyết | Chỉ ~1000 moves/s (đo proxy vòng tròn + kiểm tra cạnh chiếm 94%), khởi tạo yếu (n = 0.5·UB rồi tăng dần). Xoay liên tục làm không gian tìm kiếm quá rộng so với ngân sách |
| **D · sparrow** | Mật độ cao nhất; **mảnh nhỏ lấp vào hốc giữa mảnh lớn**; xoay tự do | Bố cục hỗn loạn: mảnh lớn xoay góc lẻ tạo khe tam giác; phần cuối dải lộn xộn. Không khai thác tính lặp của bộ (tác giả cũng nêu hạn chế này). Nhiều lần trượt n+1 rất sát (6038, 6150 mm) |

**Phát hiện then chốt [EVIDENCE + suy luận]:** A, B, C đều là *cùng một kiểu sai lầm* (đặt mảnh tham lam, không sửa lại vị trí sau khi đặt) nên portfolio không giúp gì. Hai cơ chế thực sự **bổ sung** cho nhau là:
1. **Cấu trúc toàn cục / tính lặp** (thế mạnh B): xếp mảnh lớn có trật tự, khóa liên hoàn.
2. **Nén cục bộ liên tục + lấp hốc bằng mảnh nhỏ** (thế mạnh sparrow/overlap-min): loại bỏ khe nhỏ, nhét mảnh nhỏ vào hốc.

## 4. Đề xuất kết hợp (giả thuyết, chưa kiểm chứng)

| # | Hybrid | Cơ chế bù đắp | Giả thuyết kiểm chứng | Chi phí |
|---|---|---|---|---|
| **H1** | **Warm-start compaction**: layout B cho n bộ → chèn thêm bộ thứ n+1 → overlap-minimization (sparrow/jagua-rs hoặc engine C) gỡ chồng lấn trong 6000×1500 | B cho khung tốt; overlap-min nén và lấp hốc | Nhiều set chỉ cần +2–4 điểm mật độ ⇒ ≥ 30% set được +1 bộ | Trung bình (đã có cả hai thành phần) |
| **H2** | **Lớn trước có cấu trúc, nhỏ sau lấp hốc**: mảnh lớn (~80% diện tích) xếp bằng module/tuần hoàn với góc chọn để tổng chiều cao các hàng khít 1500; mảnh nhỏ đặt bằng NFP-BLF vào hốc (ưu tiên "hole filling") | Sửa lỗi "mảnh nhỏ thành cột riêng" của B và "lồng ghép kém" của A | Mật độ tăng 2–3 điểm so với B | Trung bình |
| **H3** | **Kit-aware sparrow**: dùng sparrow/jagua-rs nhưng khởi tạo theo cấu trúc tuần hoàn của B và chỉ tối ưu phần chênh | Thêm tính lặp vào SOTA — đúng điểm yếu tác giả nêu | Vượt sparrow thuần ở cùng thời gian | Cao (sửa Rust) |
| **H4** | **Ép ngưỡng n+1**: chiến lược thời gian tập trung vào n+1 ngay khi n đã đạt (sparrow trượt ở 6038/6150 mm) | Khai thác các ca "suýt được" | ~20–30% set nằm trong khoảng ±2% | Thấp |
| H5 | Chọn góc theo "chiều rộng 1500": với mỗi loại mảnh lớn, góc sao cho k·chiều cao ≈ 1500 (bài toán 1D knapsack theo y) | Giảm dải dư ngang | Ít khi đủ một mình; dùng làm khởi tạo cho H1/H2 | Thấp |

**Đã loại (có bằng chứng):** portfolio đơn giản (+0.0008); ghép cặp theo convex hull (−0.009 → −0.026); tăng số góc rời rạc > 4 trong BLF (≈ 0); xoay liên tục thuần trong overlap-min Python/C hiện tại (−0.036 so với 4 góc).

## 5. Câu hỏi mở cần Bước 1 trả lời
- Trần thực tế với thời gian dài (sparrow 20 phút): nếu ≥ 0.88 thì đi theo H1/H3 (nén mạnh); nếu ~0.83 thì UB_area quá lỏng và mục tiêu 0.90 không khả thi với dữ liệu này.
