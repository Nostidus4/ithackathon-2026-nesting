# 02 — Phân tích dataset (train, 1000 sets)

Mọi số liệu dưới đây lấy từ lần chạy thật của `experiments/dataset_analysis/analyze_dataset.py` (xem `results/dataset_analysis/summary.json`, `pieces.csv`, `sets.csv`).

## 1. Method / Reproduction

```
cd /Users/mac/Documents/ITHackathon
python3 -m venv .venv && .venv/bin/pip install numpy "shapely>=2" matplotlib pandas scipy
.venv/bin/python experiments/dataset_analysis/analyze_dataset.py     # ~65 s, seed 42
```
Phiên bản: Python 3.15.2, numpy 2.5.5, shapely 2.2.0, matplotlib 3.11.2, pandas 3.1.2, scipy 1.18.1 (scipy cài nhưng không dùng).

Phương pháp chính:
- Hình học: shapely `is_valid`, signed area (orientation), convex hull, `minimum_rotated_rectangle`; min-width = min caliper width của hull (rotating calipers trên các cạnh hull); diameter = khoảng cách lớn nhất giữa 2 đỉnh hull.
- Reflex vertex: góc rẽ < -0.5 độ (polygon đã CCW). Collinear: |góc rẽ| < 0.5 độ. Spike: |góc rẽ| > 175 độ.
- Symmetry/congruence (heuristic, không phải chứng minh): resample biên 256 điểm, so khớp signature khoảng cách-tới-centroid bằng FFT cyclic correlation, lấy top-k shift, fit rotation bằng Kabsch, rồi **xác nhận bằng IoU polygon > 0.98**. Mirror = so khớp với bản phản chiếu qua trục x. Rotation symmetry: xoay 360/k quanh centroid (k = 6,4,3,2), IoU > 0.98.
- Bound lý thuyết: `floor(6000*1500 / set_area)`; bản buffer: mỗi piece `buffer(0.5)` (Minkowski, round join); bản hull: tổng hull area.
- Split: stratified theo (quartile set_area x tercile n_pieces), seed 42.

## 2. Summary table

| Chỉ số | Giá trị |
|---|---|
| Files / piece types / tổng pieces | 1000 / 11593 / 24974 |
| Fabric | L=6000, W=1500 ở cả 1000 file |
| Types per set | 6–16 (mỗi giá trị 51–120 file) |
| Pieces per set | min 9, median 25, max 40 |
| quantity | {1: 3267, 2: 4963, 3: 1671, 4: 1692} types (mean 2.15) |
| Vertices / piece | min 4, median 36, max 96 |
| Polygon invalid / có hole | 0 / 0 |
| Area piece (mm²) | min 96, median 7925, mean 18417, max 95041 |
| Set area (mm²) | min 201,518; median 420,050; max 1,350,210 |
| UB #sets (area) | min 6 / median 21 / max 44 (mean 22.5) |
| UB #sets (buffer 0.5) | min 6 / median 21 / max 43 (mean 22.1) |
| UB #sets (hull-sum) | min 5 / median 18 / max 41 (mean 19.8) |
| Max diameter của piece | 576.5 mm |

## 3. Findings theo từng mục

**(1) Counts.** Xem bảng trên. `id` luôn là `pieceN` với N = 0..15; piece0–piece5 có mặt ở cả 1000 file, piece15 chỉ ở 112 file (id suy ra từ số types). Set càng nhiều types càng nhiều pieces và diện tích lớn hơn: median n_pieces/ set_area/ UB cho 6 types = 13 / 0.295 m² / 30; cho 16 types = 35 / 0.611 m² / 14. Corr(n_pieces, set_area) = 0.50 (chỉ vừa phải: set_area biến thiên mạnh theo kích thước piece).

**(2) Validity.** 11593/11593 polygon hợp lệ (shapely), 100% CCW, không có closed-ring lặp đỉnh đầu/cuối, không có consecutive duplicate vertex, không spike (góc < 5 độ). Tọa độ: min x = min y = 0.0 cho **mọi** piece (đã dịch về gốc). Precision: tối đa 3 chữ số thập phân (11580 piece dùng 3, 13 piece chỉ 2). Có **collinear vertex** (góc rẽ < 0.5 độ): 9297/11593 types, tổng 119,510 đỉnh — do đường cong được xấp xỉ bằng polyline dày. Min edge: median 1.60 mm, nhỏ nhất 0.056 mm; 4762 types có cạnh < 1 mm, 649 types có cạnh < 0.1 mm.

**(3) Circles/arcs/field khác.** Keys cấp cao nhất chỉ có `L, W, pieces` (1000/1000); keys piece chỉ có `id, quantity, vertices` (11593/11593). Không có arc/circle/hole; đường cong chỉ tồn tại dưới dạng polyline nhiều đỉnh (xem ví dụ plots).

**(4) Hình học.**
- Vertices: phân bố hai mốt. Bin (0,4]: 1690; (4,5]: 707; (5,8]: 742; (8,24]: 1471; (24,48]: 2320; (48,72]: 1086; (72,96]: 3577.
- Convex: 35.3% types (4091) là convex, mean 8.5 đỉnh (4 đỉnh: 1690 types). Non-convex: mean 57.7 đỉnh (min 10).
- Convexity (area/hull): median 0.935, p25 0.897, min 0.417; 381 types có convexity < 0.5 và **không** có type nào trong [0.5, 0.7) (hai cụm tách bạch).
- Reflex vertices: median 10, max 46 (đếm cả các đỉnh trên đoạn cong lõm).
- bbox/MRR: MRR cạnh dài median 169 mm (max 561), cạnh ngắn median 67 mm (max 249). Aspect ratio (MRR) median 2.4, p75 3.4, max 28.1; 1113 types (9.6%) có aspect > 10 và 591 types (5.1%) > 20 (các thanh dài hẹp).
- Perimeter median 516 mm, max 1463 mm.

**(5) Kích thước so với fabric.** Piece lớn nhất có diameter 576.5 mm và min-width tối đa 248.6 mm: không piece nào có min-width > 1500, diameter > 1500, hay chiều dài tại hướng min-width > 6000. Vậy **mọi piece đều đặt được ở nhiều góc quay** (0 types vi phạm). Min-width lớn nhất 248.6 mm (~17% của 1500).

**(6) Set-level upper bound.** Xem bảng summary. Bound theo buffer thấp hơn bound area ở 383/1000 files (thường 1 set). Bound hull-sum thấp hơn trung bình 2.7 sets (median chênh 2, max chênh 9). Lưu ý bound chỉ là cận trên theo diện tích, không tính packing efficiency; packing efficiency thực tế chưa đo (giả thuyết: sẽ làm đáp án thực thấp hơn bound đáng kể). Set nhỏ nhất UB: set_000563 (set area 1.350 m², UB=6); set lớn nhất UB: 44.

**(7) Symmetry.**
- Mirror-symmetric (IoU > 0.98 với bản phản chiếu theo trục tối ưu): 3647/11593 types (31.5%); trong số đó 372 là non-convex (còn lại 89.8% là convex — hầu hết hình chữ nhật/hình thang).
- Rotational symmetry: order 2 (180°): 2764 types; order 4: 118 (toàn bộ là 4-đỉnh, tức hình vuông); còn lại 8711 không có.
- Congruent trong cùng set (cùng area/perimeter ±1%, IoU > 0.98): 25 cặp **rotation-congruent** (ở 25 set), 14 cặp **mirror-only** (ở 14 set). Tức hầu như mọi type trong set là một hình dạng riêng; left/right trong dữ liệu được biểu diễn chủ yếu bằng `quantity` ≥ 2 của cùng một type (không flip) chứ hiếm khi là hai type phản chiếu nhau. Với 14 set có mirror-only pair, solver không được flip nên 2 type này phải xử lý như 2 hình khác nhau.
- Hạn chế: bộ lọc congruence dùng ngưỡng area/perimeter 1% và IoU 0.98 trên heuristic signature nên có thể bỏ sót cặp gần-congruent với nhiễu vertex; số trên là cận dưới.

**(8) Shape families.** Các piece trông giống panel quần áo (thân trước/sau, tay áo, cổ, thanh dài) với đường cong mượt rendered dạng polyline (xem `example_*.png`). Bằng chứng về generator: id cố định pieceN, piece đầu mọi set có phân bố diện tích giống nhau (median ~8.4k mm² cho piece0–3), 4-đỉnh (hình chữ nhật/hình thang) chiếm ~15% types. Về trùng lặp giữa các file: dùng fingerprint (nverts, area làm tròn 1 mm²) có 10717 fingerprint khác nhau trên 11593 types; 1508 types (13%) có fingerprint lặp (632 fingerprint xuất hiện ở > 1 set, tối đa 7 set); các mẫu lặp tôi xem thử (6 dòng đầu) đều là hình 4 đỉnh nhỏ ~111–116 mm²; chưa kiểm toàn bộ 1508 types. Kết luận: **không có template cố định bị tái sử dụng**, các hình curved là duy nhất mỗi file; chỉ các hình đơn giản (chữ nhật nhỏ) lặp lại. Tôi **chưa** chạy clustering sâu hơn ngoài thống kê trên (xem Open questions).

**(9) Edge cases.**
- Cạnh < 1 mm: 4762 types; < 0.1 mm: 649 types (min 0.056 mm). Đáng kể với bất kỳ thuật toán nào dùng offset/NFP: cần simplify hoặc snap.
- Thin: min-width < 5 mm: 85 types; < 10 mm: 278 types; nhỏ nhất 3.888 mm. Ví dụ strip 44 x 4.5 mm (set_000013 piece9).
- Rất lõm: 381 types có convexity < 0.5 (min 0.417).
- Collinear/near-collinear: 119,510 đỉnh với |góc rẽ| < 0.5°.
- Piece "khổng lồ": không có (max diameter 576.5 mm, tức ~10% chiều dài vải, ~38% bề rộng).
- Piece nhỏ: area min 96 mm²; mrr_long min 9.9 mm.
- Precision 3 chữ số thập phân: gap 1 mm cần tolerance an toàn (vd. dư 1e-3 mm).

## 4. Implications cho thiết kế thuật toán

**Facts** (đã đo):
- Mỗi piece nhỏ so với fabric (diameter ≤ 577 mm) và 24974 piece/1000 set = 25 piece/set. Fabric chứa khoảng 6–44 set theo bound diện tích.
- Hình dạng có nhiều đỉnh (median 36, tới 96) với phần lớn là các điểm collinear/near-collinear dày đặc; 35% convex.
- Chỉ 25 + 14 cặp congruent / mirror-only trong cả dataset; hầu hết quantity > 1 là cùng một type.
- Kích thước bound: median 21 set, nhưng hull-bound median 18.

**Hypotheses** (cần kiểm chứng bằng solver, chưa có bằng chứng):
- Simplify polygon (Douglas–Peucker tolerance nhỏ ~0.1–0.5 mm, giữ conservative: dùng outward offset) có thể giảm số đỉnh >2x mà không đổi packing; cần kiểm tra không vi phạm gap 1 mm.
- Vì kích thước piece nhỏ so với bề rộng, strip packing / row-based heuristics có thể đạt hiệu suất tốt; kết hợp rotation rời rạc (vd. bội số của 5–15°, cộng các góc căn theo cạnh dài) có thể đủ.
- Set nhiều types, quantity 1–4: dạng cấu trúc "complete set" cần cân bằng; chiến lược là pack theo thứ tự lặp qua toàn set thay vì tối ưu từng loại.
- Piece 4 đỉnh convex (~15%) có thể xử lý nhanh bằng bounding-box/MRR.
- Chia dev/eval (xem `results/dataset_analysis/split.json`) để tránh overfit: `mini_30` (tập con của dev) cho vòng lặp nhanh, `dev` 200, `eval` 800.

## 5. Open questions

- Điểm số chính thức: số set hoàn chỉnh, hay có tie-break theo utilization/thời gian? (cần xem README đề / thể lệ; README repo chỉ mô tả input.)
- Gap ≥ 1 mm đo theo khoảng cách Euclid giữa polygon (giả định của tôi khi buffer 0.5) hay theo cách khác? Tolerance số học của checker?
- Có cho phép đặt piece xoay tự do tuyệt đối (số thực) và checker dùng polygon chính xác hay đã simplify?
- Test ẩn có cùng phân bố với train không (ví dụ cùng 6–16 types, cùng khoảng piece size)?
- Dò sâu hơn: clustering shape families (descriptor như Fourier/turning function) và kiểm tra xem các piece curved có cùng "họ" (cùng nguồn gốc) giữa các set hay không — chưa làm.

## Files
- `results/dataset_analysis/{pieces.csv, sets.csv, summary.json, split.json}`
- `results/dataset_analysis/{histograms.png, histograms2.png, example_0..5_*.png}` (6 ví dụ: set_000376 (nhỏ nhất theo area), set_000563 (lớn nhất theo area), set_000107 (ít pieces nhất), set_000015 (nhiều pieces nhất), set_000410 và set_000332 (random, seed 42))
