# 23 — Kế hoạch triển khai: ghép cụm phân tầng (cặp cứng → cụm → khối) trên nền KAS

Ngày viết: 22/12/2026. Tài liệu NỘI BỘ. Nhãn: **[M]** số đã đo · **[H]** giả thuyết/ước lượng chưa đo.
Mục tiêu của PO: util ≥ 0.90 trên 1000 file dev của BTC (đội dẫn đầu được báo 0.89 trên cùng tập); thời gian chạy tới 300 s, không phải ràng buộc.
Tập đo nhanh: dev-50 (`results/dataset_analysis/dev50.json`), baseline util **0.8207**, n/UB 0.8437, Σn 947 [M].

## 1. Vì sao chọn phương án này (tóm tắt bằng chứng ngày 22/12)

| Thí nghiệm | Kết quả [M] | Rút ra |
|---|---|---|
| D0 WP1 | 100 → 300 s: +0.46 điểm n/UB; 600 s: +0.64 | Thêm thời gian không đủ |
| D5 PackingSolver | tỉ lệ bề rộng 0.993–1.009 so với kas, trong nhiễu | Khâu nén cục bộ đã ngang mức tốt nhất mã nguồn mở |
| D1 sparrow xếp cùng loại | 0.796 so với khối trộn 0.836 | Sparrow không tự tìm ra mẫu lặp |
| D6 lưới kép (cặp đảo 180°) | 0.924 trên mặt phẳng vô hạn; 109/110 loại > 0.836 | Cấu trúc cặp là thật |
| D7, D7c gom theo loại | cả tấm một loại 0.845; vùng 1500–3000 mm: 0.73–0.80 | Mép 1500 ăn hết lợi thế của vùng thuần một loại |
| D8 gieo cặp làm điểm xuất phát | tỉ lệ ≈ 1.00; sau nén chỉ 3 % mảnh còn ở vị trí cặp | Sparrow phá cấu trúc ⇒ phải khóa cứng |
| D2, D2b mảnh nhỏ | bỏ mảnh < 3 % (10.5 % diện tích) chỉ hẹp 6.9 %; chèn lại không hơn | Mảnh nhỏ đang đi nhờ lỗ trống; không tách riêng |
| D3, D3b tường, khối lớn | chu kỳ/bề rộng ≈ 1.00; k = 8, 12 không hơn k = 4 | Giữ khối ≤ 4 bộ |
| D9 (tạm) | k = 4 @ 240 s hẹp hơn k = 2 @ 120 s khoảng 1.0 % (4/4) | Ứng viên cấu hình 300 s |
| Thử nhanh cặp cứng (Opus) | 2 set × 2 seed: −1.3 %, −0.7 % bề rộng khối; độ lấp chữ nhật bao 0.72 → 0.86 | Hướng duy nhất không thua baseline; còn trong nhiễu |

Kết luận dùng làm tiền đề: cấu trúc cặp có lợi thế hình học, nhưng (a) không được để sparrow phá, (b) không được tách thành vùng thuần một loại. Vậy đưa cặp/cụm **cứng** vào **bên trong khối trộn**, để sparrow lo phần mép và mảnh nhỏ.

## 2. Kiến trúc đề xuất

```
instance ─► [C1] sinh cụm cứng theo loại ─► [C2] chọn tập cụm cho khối k bộ ─► [C3] nén khối (sparrow, cụm = 1 item)
         ─► [C4] bung cụm về mảnh gốc + kiểm chính xác ─► thư viện khối ─► DP ghép (giữ nguyên) ─► safety + validator (giữ nguyên)
```

* **C1 – sinh cụm**: với mỗi loại mảnh có phần diện tích ≥ ngưỡng (8 %, thử thêm 3 %), tạo các ứng viên:
  * cặp đảo 180° chọn theo độ lấp chữ nhật bao (đã có bản thô: `scratchpad/pairmeta.py`; NFP chính xác: `experiments/v3_d6/lattice.py`);
  * bộ bốn (2 cặp) và cột m mảnh có chiều cao sát 1500 (từ D10 `phase1_1500.jsonl`);
  * mỗi ứng viên ghi: độ lấp chữ nhật bao, độ lấp bao lồi, kích thước, số mảnh.
* **C2 – chọn cụm**: trong khối k bộ, số mảnh mỗi loại là k·q_t; chọn tổ hợp cụm phủ đúng số lượng (lẻ thì để rời). Luật ban đầu: dùng cụm khi độ lấp chữ nhật bao của cụm > của mảnh đơn + 0.05 [H].
* **C3 – nén**: cụm là một item cho sparrow. Cụm kích thước lớn (cột) khóa góc {0°, 180°}; cặp cho xoay tự do. Cần sửa `to_sparrow_instance_rot` (`kas/crates/kas-blocks/src/run.rs`) để tập góc theo từng item, sau cờ, mặc định không đổi.
* **C4 – bung và kiểm**: đường bao cụm chứa trọn các mảnh; khe trong cụm ≥ 1.003 mm do C1 bảo đảm, khe giữa các cụm do sparrow bảo đảm. Mọi khối vẫn phải qua validator f64; khối không qua thì bỏ.
* **Danh mục (portfolio) trong một lần chạy**: các job chạy song song gồm khối mặc định và khối có cụm; DP chọn khối hẹp nhất. Nhờ vậy phương án mới **không bao giờ làm tệ hơn** baseline ở cùng số job (chỉ tốn chỗ của một job).

Mảnh nhỏ: **không** gom thành cụm trong bản đầu (bằng chứng D2 ngược chiều); chỉ thử như một biến thể kiểm chứng (D8-E5).

## 3. Các bước và cổng quyết định

Mọi phép đo: ghép cặp theo (set, seed) với khối mặc định cùng thời gian; nhiễu seed ≈ 1 % bề rộng nên cần ≥ 16 cặp để thấy 0.5 %.

| Bước | Việc | Đo | Cổng |
|---|---|---|---|
| **P0** (đang chạy, D8-E3/E4/E5) | Cặp cứng, cột cứng, gom mảnh nhỏ trên 8 set × 2 seed × T 60/120 s; bung cụm và kiểm chính xác | tỉ lệ bề rộng/bộ | GO nếu trung vị ≤ 0.98; KILL nếu ≥ 0.995; ở giữa thì sang P1 với biến thể tốt nhất |
| **P1** | Sửa đường bao cụm (hiện phí 2–6 % diện tích do cách nối): dùng cầu nối mảnh 0.3 mm thay cho phép đóng hình; thêm ứng viên bộ bốn; chọn cụm theo từng loại bằng đo thay vì ngưỡng | như trên, 16 set | giữ biến thể nào ≤ 0.985 |
| **P2** | Đưa vào `blk`/`kas` sau cờ `--clusters`: C1 viết lại bằng Rust (hoặc gọi bước Python tiền xử lý để đo trước), C3 góc theo item, C4 bung + validator; thêm job khối-có-cụm vào lịch | dev-50 đầy đủ ở 300 s so với baseline 300 s (chạy riêng, máy trống, ≈ 4 giờ mỗi cấu hình) | chấp nhận nếu Δutil ≥ +0.005 và 0 nghiệm lỗi |
| **P3** | Cấu hình 300 s: k = 4 chạy dài (nếu D9 xác nhận), explore-frac, phân bổ job giữa khối mặc định và khối có cụm | dev-50, 2 seed | chốt cấu hình |
| **P4** | Kiểm trên tập giữ lại (eval-200 con hoặc 100 file ngẫu nhiên trong 1000) một lần duy nhất | util, 0 lỗi, wall tối đa | số báo cáo cuối |

Song song và độc lập với các bước trên: D10 (cột ép vừa tường, layout thật) chạy tiếp; nếu nó cho layout hợp lệ hơn baseline ở set nào thì thành một nhánh nữa của danh mục.

## 4. Kỳ vọng (trung thực)

* Có cơ sở [M → H]: cặp cứng −0.7 đến −1.3 % bề rộng ⇒ khoảng +1 điểm util; 300 s ⇒ +0.5; k = 4 dài ⇒ đến +1. Các phần này cùng đánh vào bề rộng khối nên không cộng tuyến tính: **0.83–0.845** là vùng hợp lý sau P3.
* Để tới 0.89 cần cụm đặc ≈ 0.94 và xếp cụm ≈ 0.95; hiện cặp mới lấp chữ nhật bao 0.86 [M]. Chưa có số đo nào cho thấy đạt được; kế hoạch này không cam kết 0.89.
* 0.95: không có cơ sở (trần diện tích dev-50 là 0.973).

## 5. Rủi ro

| Rủi ro | Giảm thiểu |
|---|---|
| Lợi 1 % là nhiễu | Cổng P0/P1 với ≥ 16 cặp; không code P2 trước khi qua cổng |
| Cụm làm hỏng tính hợp lệ (khe trong cụm, làm tròn) | Bung về mảnh gốc rồi mới validate; khối lỗi bị loại; danh mục luôn có khối mặc định |
| Cụm lớn không vừa chiều cao, sparrow kẹt | Giới hạn kích thước cụm ≤ 0.6 × 1500 trừ cột; cột khóa góc |
| Tốn một job cho biến thể mới làm khối mặc định thiếu seed | Đo ở P2 bằng so sánh cùng tổng số job |
| Thể lệ Điều 9.1 | PO đã liên hệ ban tổ chức (22/12) và xác nhận không phải ràng buộc với nhóm; code viết trước chung kết được dùng trực tiếp |
| Máy quá tải làm số đo lệch | Số util cuối chỉ lấy từ lượt chạy riêng, máy trống |

## 6. Lịch (đến thứ Sáu 25/12)

| Khi | Việc |
|---|---|
| Đêm 22/12 | P0 (D8), D9, D10 chạy xong |
| Sáng 23/12 | Đọc cổng P0; chọn biến thể; bắt đầu P1. Nếu P0 KILL toàn bộ: chốt cấu hình 300 s (P3) làm phương án chính |
| Chiều–tối 23/12 | P1 xong; P2 code sau cờ; chạy baseline dev-50 ở 300 s qua đêm |
| 24/12 | P2 đo dev-50; P3 chỉnh cấu hình |
| 25/12 | P4 kiểm tập giữ lại; đóng băng binary dùng cho chung kết |

## 7. Nơi ghi kết quả

Mỗi bước một issue + PR riêng (không merge khi chưa review), ghi `research/exp_V3_*.md` và một dòng trong `logs/experiment_log.md`. Các issue đã có: #6 (D1), #8 (D2), #7 (D3), #16 (D3b), #9 (D5), #11 (D6), #13 (D7), #19 (D7c), cùng các issue của D8, D9, D10.
