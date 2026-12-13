# Decision Log
| Ngày | Quyết định | Lý do | Người chốt | Trạng thái |
|---|---|---|---|---|
| 2026-12-13 | Bắt đầu Phase 1 + 2, chưa code thuật toán chính | Yêu cầu của PO | PO | Đã chốt |
| 2026-12-13 | Python + shapely/numpy cho phân tích dữ liệu | Prototype research-first | Opus | Tạm thời |
| 2026-12-13 | Quy bài toán về chuỗi irregular strip packing: n* = max{n : ℓ*(n) ≤ 6000} (ℓ* đơn điệu theo n) | Kế thừa trực tiếp literature/benchmark strip packing | PO đề xuất, Opus xác nhận kèm lưu ý | Đã chốt (làm việc) |
| 2026-12-13 | PO: tạm bỏ qua các lo ngại thể lệ (Điều 9.1, hỏi BTC), ưu tiên tìm thuật toán tốt nhất | Quyết định của PO | PO | Đã chốt |
| 2026-12-13 | Dựng harness chung (validator khớp checker + node oracle + bench runner) trước khi thử thuật toán | So sánh công bằng, tránh nghiệm invalid | Opus | Đã chốt |
| 2026-12-13 | Cài Rust + build sparrow (MIT) làm mốc tham chiếu SOTA (không phải lời giải) | Hiệu chuẩn mức n đạt được | PO đồng ý | Đang chạy |
| 2026-12-13 | Lớp 1: web dashboard 2D tĩnh (viewer + animation thứ tự đặt + so sánh thuật toán + upload JSON), dữ liệu thật từ results/bench | Chứng minh năng lực cho vòng loại (ảnh B3/B6) | PO | Đang làm |
| 2026-12-13 | 3D (three.js) và render Blender hoãn đến giai đoạn chung kết (demo + video 3 phút) | Ưu tiên thuật toán + hồ sơ trước 20/12 | PO | Đã chốt |
| 2026-12-13 | Ưu tiên tối đa n (coverage) trước, tốc độ xét sau (trong giới hạn cứng 120 s) | Yêu cầu PO | PO | Đã chốt |
| 2026-12-13 | Sau khi có kết quả: phân tích bổ sung theo từng instance (họ nào thắng ở đâu, đặc trưng instance) → kế hoạch cải tiến | Yêu cầu PO | PO | Kế hoạch |
| 2026-12-13 | Lộ trình chất lượng: (1) tìm trần n/UB không giới hạn thời gian (10–20 phút/set, sparrow + best của nhóm) → (2) ghép điểm mạnh các họ → (3) port lõi sang Rust, nén về 120 s có biên an toàn | Mục tiêu PO n/UB > 0.90; 120 s phụ thuộc CPU máy chấm chưa biết | PO | Đã chốt |
| 2026-12-13 | Chạy H1 (warm-start compaction: layout B + chèn bộ n+1 + overlap-min GLS) + H4 (phân bổ thời gian theo khoảng cách mật độ tới n+1) | Phân rã waste: mất mát chính là mật độ nội tại; portfolio A/B/C vô ích (+0.0008) | PO | Đang chạy |
| 2026-12-13 | Chạy song song H2 (mảnh lớn có cấu trúc + lấp hốc mảnh nhỏ bằng NFP) và H3 (kit-aware sparrow: H3a sub-strip replication, H3b warm start, H3c periodic) | Yêu cầu PO; kiểm chứng các cơ chế bổ sung | PO | Đang chạy |
| 2026-12-13 | Quy trình lặp: mỗi vòng kết quả → phân tích bổ sung (complementarity.py) → chọn cơ chế kết hợp → cải tiến; mục tiêu cuối n/UB ≥ 0.90 | Yêu cầu PO | PO | Đã chốt |
| 2026-12-13 | Dừng đầu tư H1 với engine C, ưu tiên H3 (sparrow kit-aware) | Bằng chứng H1 | PO | Đã chốt |
