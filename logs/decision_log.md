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
| 2026-12-13 | Tạo repo GitHub PRIVATE Nostidus4/ithackathon-2026-nesting, đẩy toàn bộ source + bảng kết quả; loại trừ .venv, external/ (sparrow), dataset BTC, bundle checker BTC, lời giải JSON từng set | Yêu cầu PO, lưu bảng đối chứng cho report | PO | Đã đẩy (commit 2cbecec) |
| 2026-12-13 | Thử S1 (compute: build native/simd, 6 workers, máy sạch) + S3 (1 lần chạy n_target rồi peel bộ) + S4 (tỉ lệ explore/compress) + Bước 1 trần (1200 s × ~8 set) | Bằng chứng sparrow chưa hội tụ | PO | Đang chạy |
| 2026-12-13 | Mọi nghiệm phải qua CẢ validator chính xác và checker demo (oracle); xây oracle_repair (xoay Δ~1e-8 rad phá song song) | Checker demo có false positive; checker chấm thật chưa rõ | Opus | Đang làm |
| 2026-12-13 | oracle_repair hoàn tất: 6 run tốt nhất sau sửa qua cả 2 checker (Opus kiểm độc lập); áp dụng bắt buộc cho mọi solver trước khi xuất | Phá false positive checker demo | Opus | Đã chốt |
| 2026-12-13 | Thử nghiệm gap-targeted LNS (ruin & recreate theo vùng mật độ thấp + ép trái + thử n+1) trên layout H3a; ngân sách 35 s (thực tế) và 300 s (tiềm năng) | Ý tưởng PO: tối ưu lại chỗ trống lộ diện; mảnh hiện bị "đóng băng" sau khi đặt | PO | Đang chạy |
| 2026-12-14 | Chuyển hướng LNS: ưu tiên GHFI (kiểm kê lỗ toàn cục; mảnh nhỏ bộ n+1 vào lỗ, mảnh lớn ở đuôi; dời mảnh nhỏ gần đuôi vào lỗ) | Bằng chứng dung lượng lỗ 0.08–0.72 bộ; ý tưởng PO | PO + Opus | Đang chạy |
| 2026-12-14 | Chạy H3d: xếp khối tuần tự với mảnh đuôi khối trước pinned để lấy lại ăn khớp ở ranh giới | Đo: H3a có 0 ăn khớp ở ~7.7 ranh giới/set | Opus (theo lộ trình PO đã duyệt) | Đang chạy |
| 2026-12-14 | Chạy H3e: dồn compute (thời gian + seed song song) vào khối lặp k=1/k=2 | H3d âm tính; width/kit phẳng theo k | Opus (lộ trình PO) | Đang chạy |
| 2026-12-14 | H3e là cấu hình tốt nhất hiện tại (0.847, 0 invalid cả 2 checker) | Bằng chứng 30 set | Opus | Ứng viên |
| 2026-12-14 | Bản nháp thiết kế solver Rust KAS (research/08_proposed_method.md) chờ PO duyệt | Lộ trình bước 3 | Opus | Chờ duyệt |
| 2026-12-14 | Kế hoạch tổng 09 (hợp nhất 09a+09b): D1 mục tiêu 0.86, D2 Rust + kill criterion 15/12, D3 E1 trước, D4 chốt số 17/12 | Chờ PO duyệt | Opus | Chờ duyệt |
| 2026-12-14 | PO duyệt D1–D4 (mục tiêu 0.86; Rust + kill criterion 15/12; E1 trước; chốt số 17/12). Khởi động: T1 (E1→Q4→Q0), T2a (M0–M4 kas-core), T2b (M5–M6 fork sparrow); đồng bộ CPU bằng sentinel results/bench/e1/E1_DONE | Kế hoạch 09 | PO | Đang chạy |
| 2026-12-14 | Giữ song song J=4×w=2 cho kas (theo E1, bác bỏ giả thuyết F5) | E1 | Opus | Đã chốt |
