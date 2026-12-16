# 22 — Kế hoạch cập nhật thuật toán: dùng bộ benchmark của sparrow (ESICUP + Gardeyn) làm "phòng thí nghiệm" cho bộ nén khối

Opus, 16/12/2026. Tài liệu nội bộ (không đưa vào thuyết minh). Nền: research/20 (phân rã thành phần), research/21 (pipeline v2, trần thực tế 0.86–0.88).

## 1. Vì sao dùng dữ liệu sparrow
* **[M] Dư địa trên dữ liệu BTC nhỏ và khó đo**: mini_30 chỉ phát hiện được Δ ≳ 0.008 n/UB mỗi lượt; n là số nguyên nên phần lớn cải tiến nhỏ (khối hẹp 0.3–0.5 %) không hiện ra thành +1 bộ; mảnh quần rất lõm (piece/hull 0.885) nên mọi thuật toán đều chạm trần sớm.
* **[M] Nút thắt là bộ nén khối** (12/17.6 điểm mật độ mất nằm trong khối, research/20 §0). Nén một khối k bộ = **bài toán strip packing** (cố định chiều cao 1500, tối thiểu chiều dài) — đúng bài toán mà benchmark của sparrow đo.
* **Lợi ích**: (i) chỉ số **liên tục** (mật độ ρ hay chiều dài dải), không bị lượng tử hóa như n ⇒ phát hiện cải tiến 0.2–0.5 % với ít lượt chạy; (ii) có **mốc SOTA công bố** (sparrow, arXiv 2509.13329 Table 2: TROUSERS 91.73, SHIRTS 89.66, SWIM 78.26 ở 20 phút) và file kỷ lục trong `external/sparrow/data/records`; (iii) đa dạng hình dạng (ít lõm, rất lõm, nhiều bản sao) ⇒ thuật toán **tổng quát hơn**, đúng với cảnh báo của đề: test chung kết "khác đường viền hoặc khác khoảng giá trị".
* **Rủi ro**: tối ưu cho ESICUP mà không lợi cho BTC (khác khe 1 mm, khác độ lõm, khác số mảnh). ⇒ **cổng kép** ở §3.

## 2. Dữ liệu (34 file trong external/sparrow/data/input)
| Vai trò | Instance | Ghi chú |
|---|---|---|
| **DEV-E** (tinh chỉnh) | trousers, shirts, swim, albano, dagli, fu, jakobs1, jakobs2, mao, marques, shapes0, shapes1, blaz1 | ESICUP cổ điển, có số SOTA để hiệu chuẩn |
| **TEST-E** (giữ lại, chỉ chạy 1 lần/ứng viên cuối) | gardeyn0–9 (và *_c nếu phù hợp), swim_c | Bộ mới của tác giả sparrow; kiểm tra tổng quát |
| **DEV-B** | mini_30 (BTC) | Cổng quyết định thật |
| **TEST-B** | dev-200 con 60 set UB ≥ 25, sau đó eval-200 / fresh150 | Xác nhận cuối |
Việc đầu tiên của gói E0 là đọc định dạng (xoay cho phép, có khe không, chiều cao dải, ý nghĩa hậu tố `_c`) và ghi vào §6.

## 3. Giao thức đánh giá — "cổng kép"
1. **Chỉ số chính**: mật độ ρ (diện tích mảnh / diện tích dải dùng) của bộ nén khối ở **ngân sách cố định nhỏ** (80 s, 2 luồng — đúng điều kiện một job pha A) và ở 300 s; so sánh **cặp** cùng instance × seed (≥ 4 seed), báo Δρ trung bình + CI bootstrap, W/T/L.
2. Chạy thêm điều kiện **khe 1 mm** (inflate 0.5 mm mỗi mảnh như kas) trên DEV-E để gần với BTC.
3. **Cổng 1 (ESICUP)**: Δρ > 0 có CI không chứa 0 trên DEV-E, không instance nào tệ hơn > 0.5 %.
4. **Cổng 2 (BTC)**: trên mini_30 ở 100 s (2 seed): không giảm Σn, và chiều rộng khối/bộ (đo bằng `blk`) hẹp hơn; sau đó dev-200 con.
5. Chỉ ứng viên qua **cả hai cổng** mới vào `kas` (sau flag) và chạy TEST-E + TEST-B **một lần**.
6. Mọi kết quả giữ 0 nghiệm lỗi (validator chính xác; với BTC thêm node oracle).

## 4. Các gói việc
| Gói | Nội dung | Phụ thuộc | Ước CPU |
|---|---|---|---|
| **E0. Harness** | Script chạy bộ nén khối của kas (`blk`/sparrow fork) trên instance ESICUP: ngân sách, seed, có/không khe; ghi ρ, chiều dài, evals/s; kiểm tra hợp lệ; so với file records | — | nhẹ |
| **K0. Hiệu chuẩn** (research/21) | kas-block vs sparrow gốc trên DEV-E ở 80 s/300 s, 2 luồng, 4 seed ⇒ ta cách SOTA bao xa ở ngân sách ngắn; ρ(t) | E0 | ~2–3 h wall |
| **V2-1. Throughput** | SIMD (đã build được, WP3), profiling hot loop (collision detection, overlap proxy), tham số pole/simplification; đo evals/s và ρ ở cùng thời gian | E0, WP3 | ~3 h |
| **V2-2. Khởi tạo ấm/phân cấp** | Instance nhiều bản sao (gardeyn, BTC k bộ): dựng nghiệm từ khối nhỏ + bản xoay 180° rồi nén tiếp; so với nén từ đầu | E0 | ~4 h |
| **V2-3. Lấy mẫu biết chỗ lõm** | Ưu tiên vị trí trong hõm (concavity) của mảnh lớn khi đặt mảnh nhỏ; thử trước trên SWIM (rất lõm) rồi BTC | E0 | ~4 h |
| **WP3 bước 1** | explore:compress 0.3/0.5/0.7 — chạy luôn trên DEV-E (rẻ hơn, chỉ số liên tục) rồi mới mini_30 | E0, WP3 | ~1 h |
Không làm lại các hướng đã loại (research/20 §3, research/21 bảng rejected): periodic, H3d, LNS re-solve khối, meta-piece dạng rẻ, lattice, racing, LP compaction, xoay rời rạc.

## 5. Lịch (khớp với hàng đợi máy Mac; WP1 chiếm máy tới ~9:30 17/12)
| Thời điểm | Việc |
|---|---|
| Đêm 16/12 | WP1 (đang chạy). Viết E0 (chỉ code, không chạy nặng) |
| 17/12 sáng | Phân tích WP1; review/gộp WP3+WP4; smoke-test E0 |
| 17/12 trưa–chiều | **K0** trên DEV-E (~2–3 h) → quyết định ưu tiên V2-1/V2-2/V2-3; WP3 bước 1 trên DEV-E |
| 17/12 đêm | WP4 trên mini_30 300 s (đã có script) |
| 18/12 | V2 ứng viên tốt nhất: cổng 1 (DEV-E) → cổng 2 (mini_30) |
| 19/12 | (ưu tiên nộp report) — thuật toán chỉ chạy nền; tổng kết trong research/exp_V2.md |
| Sau 19/12 | Ứng viên qua cổng kép → TEST-E + TEST-B một lần → đưa vào kas mặc định nếu thắng |
Report vẫn là ưu tiên số 1 tới khi nộp; thuật toán chỉ dùng khe máy khi không có việc report nặng.

## 6. Ghi chú định dạng ESICUP (điền khi làm E0)
* (chưa điền)
