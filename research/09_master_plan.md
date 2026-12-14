# 09 — Kế hoạch tổng (Opus hợp nhất 09a + 09b), 2026-12-14 07:30 — CHỜ PO DUYỆT

Nguồn: `09a_plan_quality.md` (Track 1 – chất lượng), `09b_plan_speed.md` (Track 2 – tốc độ/Rust), lập luận `07`, thiết kế `08`.

## 0. Quyết định cần PO duyệt
| # | Quyết định | Đề xuất của Opus | Bằng chứng |
|---|---|---|---|
| D1 | Mục tiêu điểm | **n/UB ≈ 0.86 trên eval** (thay cho 0.90); 0.90 ghi là "tiệm cận kỷ lục thế giới", không cam kết | Trần sparrow 20 phút ≈ mật độ 0.85; +2–3 điểm/10× thời gian; 0.90 cần mật độ 0.89–0.91 |
| D2 | Làm solver Rust | **Có**, kèm **kill criterion cuối 15/12**: chưa tái hiện H3e (≥ 600 bộ / mini_30, 0 invalid) ⇒ dùng Python orchestrator + binary sparrow làm đường chính thức, chỉ giữ module Rust đã qua cổng | 09b §0 |
| D3 | Thí nghiệm E1 làm **trước tiên** (cả hai track cần) | Song song mức **job** (8 seed × 1 luồng) vs mức worker (4×2, 2×4) | Code sparrow `move_items_multi` vứt công của worker thua (09b F5) — giải thích vì sao 2→6 luồng chỉ +0.5 điểm |
| D4 | Số liệu cho hồ sơ (B3) | Chốt **17/12** từ cấu hình tốt nhất đã qua cổng (Rust nếu qua, không thì Python H3e+rot180) | — |

## 1. Hai track và điểm nối
```
Track 1 (Chất lượng, Python thử nghiệm)        Track 2 (Tốc độ, Rust `kas`)
 E1 job-vs-worker ───────────────┬──────────────► M8 scheduler (chọn J×w)
 Q1 rot180 (đã có trong H3f)      │                M6/M7 compose có hướng khối
 Q4 khối k=3/4 @T80               │
 Q2/Q3 lịch + target-width ───────┴──────────────► M9 tail (H4/target/warm)
 Q0 bộ test robustness (18 set synthetic) ──────► M1 io (circle→đa giác ngoại tiếp), M8 (ít lõi)
 Q7b bảng n/UB theo compute ────────────────────► chọn --time/--threads mặc định
                                                   M3 validator + M4 safety (cổng đúng đắn)
```
Nguyên tắc: Track 1 **tìm và chứng minh** cải tiến bằng Python (rẻ, linh hoạt); Track 2 **đưa vào Rust** những gì đã được chứng minh. Không port ý tưởng chưa có bằng chứng.

## 2. Lịch theo ngày (máy dev chỉ có **1 khe benchmark sạch**: mini_30 ≈ 55 phút/lượt, eval-200 ≈ 6 giờ ⇒ chạy đêm)
| Ngày | Track 1 (Sonnet T1) | Track 2 (Sonnet T2a: M1–M4; Sonnet T2b: M5–M7) | Khe benchmark | Cổng / Opus review |
|---|---|---|---|---|
| **14/12** | E1 (2 h) → Q4 khối k=3/4 @T80 → dựng bộ Q0 18 set synthetic | M0 scaffold; M1 io; M2 geom; M3 validator; song song M5 fork sparrow `run_block` | Ngày: E1, Q4. **Đêm: dev-200 baseline H3e+rot180** | **Cổng 1**: parity validator Rust↔Python↔oracle ≥ 250 layout |
| **15/12** | Q2/Q3 (lịch + target-width) trên mini_30 bằng Python `-i` | M4 safety; M6 convert+rot180; M7 compose; M8 scheduler | Ngày: Q2/Q3. Đêm: Rust mini_30 | **Cổng 2**: replay H3e từ khối đã lưu ra đúng 600 bộ. **Kill criterion** cuối ngày |
| **16/12** | Q7b bảng compute; ablation thiết kế cho A0–A5 | M9 tail (target/warm/rot180); M10 đóng gói, flags ablation | Ngày: ablation A0–A5 mini_30. **Đêm: eval-200 cấu hình cuối (seed 0) + 60 set × seed 1,2** | Opus review toàn bộ diff Rust |
| **17/12** | Chốt số liệu, bootstrap CI, bảng B3 | Sửa lỗi phát sinh | — | Dashboard + ảnh cho hồ sơ; commit/push |
| 18–20/12 | Viết thuyết minh B1–B6 (Opus + PO) | — | — | Nộp trước 23:59 20/12 |

## 3. Giao thức đánh giá (thống nhất cho cả hai track)
- **mini_30**: chỉ để loại nhanh (mỗi +1 bộ ở 1 set ≈ +0.001 n/UB, nhỏ hơn nhiễu seed ±1 bộ/set).
- **dev-200**: tinh chỉnh ngưỡng (H4/target-width).
- **eval-200** (seed chọn 20261214, khoá trước khi xem): chỉ dùng xác nhận cuối; so sánh cặp theo set + bootstrap CI.
- Mọi nghiệm: validator chính xác **và** checker demo (sau `oracle_repair`); thời gian thực ≤ 110 s.

## 4. Tiêu chí hoàn thành
- n/UB eval-200 ≥ 0.850 (cam kết), mục tiêu 0.86; 0 invalid (cả 2 checker); ≤ 110 s; chạy đúng khi `--threads` 2/4/8.
- Báo cáo ablation chứng minh từng thành phần (khối+DP, dồn compute, rot180, target-width, safety).

## 5. Rủi ro lớn nhất & cách giảm
| Rủi ro | Giảm thiểu |
|---|---|
| Fork sparrow (M5) khó hơn dự kiến | Làm sớm, song song; kill criterion 15/12; đường lui Python |
| Cách đo thời gian/số lõi máy chấm chưa biết | Bảng Q7b; mặc định thích ứng số lõi; hỏi BTC |
| Overfit rập quần | eval tách riêng; bộ Q0 synthetic (tròn, 30 loại, 256 đỉnh) |
| Tranh CPU khi benchmark | 1 khe benchmark; agent code không chạy benchmark lớn ngoài khe |
| Checker chấm thật khác demo | post::safety + hỏi BTC |
