# Exp H3 — kit-aware sparrow (sub-strip replication / warm start)

## Method (H3a, config "p3" = kết quả chính)
- Binary: bản copy `external/sparrow_h3/sparrow` (không build lại; **không có cargo trong máy**, và sparrow v0.3 đã hỗ trợ warm start sẵn: `-i` nhận file output đầy đủ instance+solution). Không sửa Rust.
- Stage A: chạy sparrow (2 workers) trên block k = 1,2,3,4 kit, 20 s mỗi block (80 s). Block k kit -> độ dài ℓ_k, ghép với sliding compaction.
- Stage A2 (compose): với mọi cặp block (a,b) tính offset nhỏ nhất của b so với a sau khi trượt b sang trái đến khi chạm gap >= 1.003 mm (shapely distance + bisection; interlock ở biên block). DP chọn chuỗi block (từ thư viện {b1..b4}) cực đại số kit với độ dài <= 6000. Đuôi (phần dư) được lấp bằng block nhỏ khác -> không cần chạy sparrow thêm cho phần dư.
- Assemble lại bằng trượt thật so với union các block đã đặt; `fix_y` (dịch rigid <= 1e-3 mm); container height của sparrow co 2·0.003 mm vì f32 round-off làm piece lệch biên ~7e-4 mm (đã gặp OUT_OF_SHEET trước khi sửa).
- Tổng wall p3: max 85.5 s (< 120 s). p4 (k=1,2,3,4,6; 18 s mỗi block) max 97.8 s.
- Code: `experiments/h3/{h3lib.py,h3.py,runall.sh,summ.py,final_table.py,post_oracle.py,survey_k.py}`; kết quả `results/bench/h3/{p1_partial_old,p2,p3,p4}.jsonl`, `p3_oracle.jsonl`, layout `results/bench/h3/p3/<set>/solution_ours.json` (+ `solution_repaired.json` cho 2 set).

## H3b (warm start) — đã làm, KHÔNG hiệu quả
- Khởi tạo n+1 kit = layout H3a n kit + 1 block b1 đặt bên phải, x-squeeze về width 6000, rồi sparrow separate/explore trong thời gian còn lại (~65 s). Đã kiểm tra warm-start import đúng (warm start từ layout hợp lệ 31 kit set_000400: feasible ngay, density 85.0 % giữ nguyên, valid, xmin >= 0; "xmin -8.9" từng thấy là do bước squeeze, không phải lỗi import).
- Kết quả: p2 (H3a 35 s + warm 65 s) 0/23 set tăng n; p1 (bản cũ, 9 set) 1/9 (set_000070 34->35, nhưng p3 đạt 35 trực tiếp bằng H3a). Lý do: n+1 kit cần mật độ cao hơn ~2–3 % mà sparrow trong 65 s với tải máy cao không đạt được; layout nén bị overlap không tách được -> sparrow trả lại start (invalid), ta fallback về H3a.
- Có thêm wall tới 134 s ở 2 set của p2 (warm run + validation dưới tải) -> không dùng cấu hình này.
- H3c (periodic boundary) chưa làm (điều kiện: H3b có hiệu quả). Cần: sửa Rust (CDE/collision với wrap-around theo x, container chu kỳ) — cargo không có sẵn.

## Kết quả (30 set mini_30, so cặp với plain sparrow a120 và B module tiling best120)
| | mean n/UB | wins/ties/losses vs plain | max wall |
|---|---|---|---|
| plain sparrow (a120; mỗi n một lần 120 s, tới 3 lần thử n) | 0.8032 | – | – |
| B module tiling | 0.7944 | – | – |
| **H3a p3** (k=1..4, 20 s) | **0.8380** | 18 / 12 / 0 | 85.5 s |
| H3a p4 (k=1,2,3,4,6; 18 s) | 0.8364 | 17 / 13 / 0 | 97.8 s |
| p2 (k=1,2,3 11 s + H3b), 23 set | H3a 0.8321 vs plain 0.8095, H3b +0 | | 134 s (vượt) |

Chi tiết từng set: `python experiments/h3/final_table.py p3 p4` (ví dụ set_000688 24 -> 28, set_000070 33 -> 35, set_000824 32 -> 35, set_000400 29 -> 31).
Lưu ý công bằng: plain sparrow được chạy 120 s **cho mỗi n thử** (2–3 lần/set) còn H3a dùng 85 s tổng -> so sánh nghiêng về plain; tải máy 10–30 trong lúc chạy (cả hai bên).

## Validity
- p3: 30/30 pass exact validator, min gap 1.0030–1.0032 mm, x_max <= 6000 (tất cả fits). `#invalid` = 0.
- Demo oracle (`oracle_check_many`): 28/30 pass trước repair; 2 fail (set_000270, set_000824: false-positive song song). Sau `oracle_repair.repair` (rotate ~1e-8 rad, ~1 s/set, max displacement 1.1e-5 mm): 30/30 pass cả oracle và exact.

## Phát hiện / giới hạn
- Nhận xét chính: sparrow trên block nhỏ (1–4 kit, 20 s) cho độ dài/kit bằng hoặc tốt hơn sparrow trên n kit trong 120 s (search space nhỏ hơn -> hội tụ tốt hơn); thêm sliding-interlock ở biên block gần như miễn phí. Gain +1..+4 kit trên 18/30 set; không set nào giảm.
- Gain lớn nhất ở set nhiều kit nhỏ (n ≈ 24–42); set ít kit lớn (UB ≤ 11) gần như không đổi (hạn chế do làm tròn xuống số nguyên).
- Block lớn hơn (k=6) hay thêm thời gian không giúp (p4 ≤ p3): nút thắt không còn là thời gian search.
- Giới hạn: không có interlock ngoài biên tuyến tính (chỉ trượt rigid theo x), block 1 kit có mật độ thấp ở set kit lớn.

## Bước tiếp theo
1. Chạy nhiều seed/ nhiều block khác nhau cho cùng k (thư viện lớn hơn cho DP) trong 35 s còn dư của p3; thêm trượt theo y/xoay nhỏ ở biên.
2. Polish cuối: warm start sparrow trên layout H3a với n kit nhưng width giảm (compress) để lấy thêm slack -> sau đó mới thử n+1 (H3b không đạt khi squeeze thẳng).
3. Tích hợp `oracle_repair` vào pipeline cuối (1 s).
4. H3c: cần toolchain Rust (rustup chưa cài) và sửa CDE cho container chu kỳ.
