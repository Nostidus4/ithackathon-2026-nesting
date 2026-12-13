# 08 — Phương pháp đề xuất: KAS (Kit-Aware Sparrow) & thiết kế solver Rust (bản nháp để PO duyệt, 2026-12-14 06:30)

Cơ sở lập luận: `research/07_why_coverage_and_final_method.md`. Mọi lựa chọn dưới đây gắn với bằng chứng [E] hoặc suy diễn [D]; điểm chưa kiểm là [H].

## 1. Ý tưởng cốt lõi (một câu)
Layout tối ưu của *n bộ giống hệt nhau* ≈ **chuỗi các khối nhỏ (1–4 bộ) được nén cực chặt rồi ghép lại**; vì vậy dồn sức tính vào **chất lượng của vài khối lặp lại** và **ghép tối ưu theo chiều dài (DP)** — thay vì tối ưu trực tiếp ~480 mảnh.

| Thành phần | Kế thừa | Đóng góp của nhóm | Bằng chứng |
|---|---|---|---|
| Nén khối bằng overlap-minimisation (GLS, poles, CDE) | sparrow / jagua-rs (Gardeyn et al.) | — | sparrow 0.803 (thuần) |
| **Phân rã theo bộ + DP ghép khối** | — | ✔ (khai thác cấu trúc kit, điểm yếu tác giả sparrow tự nêu) | H3a 0.838 (+18/=12/−0 vs sparrow) |
| **Dồn compute vào khối lặp** (seed song song, ưu tiên nén) | — | ✔ | H3e 0.847 (+9/−1 vs H3a) |
| Tấn công phần dư cuối tấm (H4 trên khối, thư viện khối giàu) | — | ✔ | H3f đang chạy |
| Hậu xử lý an toàn checker (xoay vi mô phá song song, kẹp biên) | — | ✔ (phát hiện lỗi checker demo) | 100% qua cả 2 checker |

## 2. Kiến trúc binary `kas` (Rust, một tiến trình)

```
kas --input set.json --output out.json [--time 110] [--threads 8] [--seed 0]

main
 ├─ io::parse            (JSON → Instance; circles → circumscribed m-gon, r/cos(π/m))
 ├─ budget::Clock        (deadline cứng; luôn giữ best-valid)
 ├─ stage0::fallback     (shelf/BL nhanh < 1 s → nghiệm hợp lệ tối thiểu)
 ├─ stage1::blocks       (thread pool: K×S jobs = khối k∈{1,2,3,4} × seed; sparrow lib in-process,
 │                         compress-heavy; mỗi job trả về chuỗi (width, layout) theo thời gian)
 ├─ stage2::compose      (DP 1-D knapsack trên chiều dài: max kits, ≤ 6000; thư viện = mọi khối/seed;
 │                         ghép = trượt cứng tới khe 1 mm + margin)
 ├─ stage3::tail (H4)    (nếu excess(n+1) nhỏ ⇒ dồn thời gian còn lại tối ưu khối trội về w*;
 │                         cập nhật DP mỗi khi có khối tốt hơn)
 ├─ post::safety         (kẹp biên, xoay vi mô Δ∈[1e-8,5e-8] rad phá song song — port oracle_repair)
 ├─ post::validate       (validator chính xác f64: rigid-fit, bounds ±ε, gap ≥ 1−ε, kits — port validate.py)
 └─ io::write            (10 chữ số thập phân; piece_id = id input; set_id từ 1)
```

Nguyên tắc an toàn: (1) luôn có nghiệm hợp lệ từ stage0 trước khi tối ưu; (2) chỉ thay best khi nghiệm mới qua validator f64 nội bộ; (3) dừng ở `time` (mặc định 110 s trên M1 Pro ⇒ biên 10 s cho máy chấm chậm; [H] cần biết cấu hình máy chấm); (4) margin hình học: khe 1.003 mm, co container 2×0.003 mm (jagua-rs dùng f32 [E: exp_H3]).

## 3. Vì sao Rust in-process (không phải Python gọi binary)
[E] H3a/H3e hiện khởi động sparrow ~4–12 lần/instance, ghi/đọc JSON, mất trạng thái tìm kiếm; seed song song chỉ mô phỏng offline.
[D] In-process: (i) chạy K×S job song song thật trên 8 lõi; (ii) tiếp tục nén khối tốt nhất thay vì chạy lại từ đầu; (iii) DP/H4 phản ứng ngay khi có khối tốt hơn; (iv) một binary tự chứa, không phụ thuộc Python/node khi chấm.
Phụ thuộc: sparrow (MIT) dùng như library crate (fork, thêm API khối + pinned từ `external/sparrow_lns`), jagua-rs (MPL-2.0, giữ nguyên). Khai báo trong `logs/third_party.md`.

## 4. Kế hoạch chứng minh (ablation chính thức, sau khi có binary)
Dữ liệu: dev = mini_30 (tinh chỉnh), **eval = 200 set ngẫu nhiên từ tập eval 800 (seed cố định, không dùng để chỉnh tham số)**. 3 seed/cấu hình. Mọi nghiệm qua validator f64 + oracle demo.

| Ablation | So sánh | Câu hỏi |
|---|---|---|
| A0 | sparrow thuần (cùng binary, cùng thời gian, 8 lõi) | KAS có hơn SOTA trong cùng điều kiện? |
| A1 | − DP (chỉ khối k=1 lặp) | DP/thư viện khối đóng góp bao nhiêu? |
| A2 | − seed song song (S=1) | đa dạng seed có giá trị? |
| A3 | − compress-heavy | tỉ lệ explore/compress |
| A4 | − stage3 (H4) | tấn công phần dư có giá trị? |
| A5 | − post::safety | tỉ lệ nghiệm bị oracle loại (phải = 0 khi bật) |
| T | time = 30/60/90/110 s | độ nhạy thời gian (cho máy chấm chậm) |

Tiêu chí chọn cấu hình cuối: n/UB trung bình cao nhất trên eval, 0 invalid (cả 2 checker), phương sai seed thấp, chạy ≤ 110 s.

## 5. Phạm vi và tiến độ đề xuất
| Ngày | Việc | Người |
|---|---|---|
| 14/12 | PO duyệt thiết kế; Sonnet dựng crate `kas` (io, fallback, validator f64 + test đối chiếu Python/oracle) | Sonnet |
| 15/12 | stage1 (thread pool khối, API sparrow lib) + stage2 (DP) — tái hiện H3e trong Rust | Sonnet |
| 16/12 | stage3 (H4), post::safety; benchmark mini_30 + eval 200; ablation A0–A5 | Sonnet + Opus review |
| 17/12 | Chốt số liệu B3; ảnh dashboard | Opus |
| 18–20/12 | Thuyết minh B1–B6 | Opus + PO |

## 6. Rủi ro
- Checker chấm thật chưa biết (đã có post::safety cho checker demo).
- Cấu hình máy chấm chưa biết ⇒ tham số `--time`, `--threads` tự thích ứng (đo số lõi lúc chạy).
- Mảnh tròn: xấp xỉ đa giác ngoại tiếp (an toàn, tốn diện tích ~(1/cos(π/m)² − 1); m=32 ⇒ ~1%).
- Overfit dữ liệu train (rập quần): test ẩn "khác đường viền/khoảng giá trị" ⇒ eval tách riêng + không hardcode theo đặc trưng set.
- Hiệu quả kỳ vọng của Rust (3–8× tìm kiếm hữu ích) là [H] — đo ở A0/T.
