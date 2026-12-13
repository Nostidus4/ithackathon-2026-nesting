# Exp B — Hierarchical "cluster-then-pack" / module tiling

Code: `baselines/module_tiling/{engine.py,solver.py,exp_density.py}`. Kết quả: `results/bench/module_tiling_*.csv`, `results/bench/module_tiling_summary.csv`, thông tin per-instance `results/bench/module_tiling_info/*.json`, ảnh `results/bench/module_tiling_best120_*.png`.

> **CAVEAT QUAN TRỌNG (contention).** Toàn bộ số liệu đo khi máy bị oversubscribe nặng (load average 100–140 trên 8 core, mỗi worker Python chỉ được ~30% CPU, thêm 1–2 bench/ablation chạy cùng lúc). Solver là time-budgeted (random-restart search) nên mọi kết quả **đánh giá thấp** chất lượng thật; chênh lệch giữa các config < ~0.01 n/UB nằm trong nhiễu (seed 0, 1 lần chạy mỗi config). Opus sẽ chạy lại best config tuần tự.

## 1. Method

### 1.1 Engine hình học (tự viết, không import từ nfp_blf)
- Mỗi piece type: `Q = outer_offset(P - G, r=0.5+0.004, quad_segs=2)` rồi simplify "outer" (DP tol 0.2 mm + mitre buffer, kiểm tra `contains` Q, fallback Q). Over-estimate ≈ 0.1–0.3% diện tích kit. Đổi sang số nguyên µm (SC=1000). Slack 4 µm/piece >> sai số làm tròn 0.7 µm => hai packing-polygon không chồng nhau ⇒ 2 piece gốc cách ≥ ~1.008 mm.
- NFP(A,B) = {a−b}: **không dùng `pyclipper.MinkowskiDiff` trực tiếp** (xem failure analysis, mục 5). Cách dùng: phân rã B thành các phần lồi (constrained Delaunay triangulation của shapely + gộp kiểu Hertel–Mehlhorn), với mỗi phần lồi `MinkowskiSum(-B_k, A, closed)` + 2 polygon "fill" (A+p0 và B_k+a0) rồi `Union NONZERO`; chuẩn hoá hướng (outer CCW), bỏ hole < 1 mm² (sliver làm tròn). Cache theo (shapeA, shapeB), NFP(B,A) = −NFP(A,B).
- Vị trí khả thi cho 1 shape: `IFP rectangle − ∪ NFP(obstacle)` bằng Clipper `CT_DIFFERENCE`; ứng viên = mọi đỉnh của vùng kết quả (điểm tiếp xúc). Chọn theo score BL `x + wr·bbox_right + wy·y` (wy ∈ {±0.1…3}, random theo attempt), thử mọi góc xoay trong {0,90,180,270}.
- Biên: bbox của piece GỐC (xoay) nằm trong vùng; offset-polygon được phép chạm/đè biên (khoảng cách tới biên 0).
- Verify cuối (shapely, polygon gốc, `dwithin 1.0` + distance ≥ 0.9999995, bounds): kit nào vi phạm bị bỏ (kit-level), rồi `complete_sets`.

### 1.2 Module = m kit đóng gói trên **hình trụ chu kỳ** (periodic strip)
Thay vì pack module thành hình chữ nhật rồi tính pitch sau, pack trực tiếp trong strip cao H=1500 với chu kỳ P theo x: các obstacle được nhân bản ở `x + s·P`, s=−K..K; vùng ref-point x ∈ [0,P); mỗi shape phải không tự chồng với bản sao `k·P` của nó (`self_ok`). Khi đó P chính là **pitch tối thiểu có tính interlock** giữa các module liên tiếp, không cần module "tight-rectangle".

```
search_module(kit_items, m, H):
  P0 = greedy BL (không chu kỳ) -> chiều dài extent               # "one-shot block"
  best = (P0, layout)
  while time:
     P_t = best.P * (1 - delta*U(0.3,1.5))
     seq = random-perturbed area-desc order (noise) over m kits    # hoặc re-sort theo vị trí layout tốt nhất (40%)
     layout = pack_cyl(seq, P_t, H)   # BL-NFP tuần tự; None nếu 1 item không đặt được
     if layout: best=(P_t,layout); delta*=1.2 else delta*=0.85
tile: shift module để minx=0; c = floor((L - extent)/P)+1 ; copy ci -> x += ci*P ; (rows k: y += r*(H+1.01))
fill: với cc ∈ {c, c-1}: greedy thêm kit nguyên (BL-NFP, cửa sổ 700 mm sau front) vào phần đuôi, obstacle = tile
chọn config (m,k) có n = cc*m*k + #fill lớn nhất; verify; trả kết quả
```
Best config (`solve`): m ∈ {1,2,3}, 1 hàng, không cluster; ~55% thời gian cho search (chia theo trọng số 1, 1.5, 2), phần còn lại cho tile+fill+fill bổ sung. Deadline nội bộ = 0.86·T − 1 s (T=120 → 102 s thực đo).

### 1.3 Pairwise clustering (Elkeran-style, 1 kit)
Với các cặp type (6 type có hull-waste lớn nhất × tất cả), 12 góc tương đối của B (30°), vị trí tiếp xúc = ≤40 đỉnh của NFP; metric = diện tích convex hull của union offset-polygon. Cluster nhận khi `waste_cluster/(waste_i+waste_j) ≤ ngưỡng` (mild: 0.7 và gain ≥ 500 mm²; forced: ≤ 1.5, tối đa 3 cặp). Cluster = super-piece (polygon union, fill hole, 4 góc xoay), tháo ra thành piece gốc khi ghi output.

## 2. Kết quả (mini_30, seed 0, 2 workers, validate chính xác bởi bench)

### 2.1 Best config
| config | time | mean n/UB | mean util | #invalid | runtime TB |
|---|---|---|---|---|---|
| `solve` (m=1,2,3) | **120 s** | **0.7944** | 0.7689 | **0** | 102.3 s (max 102.4) |
| `solve` | 30 s (dev) | 0.7901 | 0.7647 | 0 | 24.8 s |
| trivial_shelf (tham chiếu harness) | — | 0.351 | 0.340 | 0 | 0 s |

Tổng n trên 30 instance: 563 (best120). Peak RSS ≈ 55 MB. Per-instance n (best120), UB trong ngoặc: 033:7(9) 037:26(34) 041:26(32) 048:8(10) 070:34(41) 096:6(7) 101:28(35) 136:28(35) 249:13(17) 264:9(11) 270:10(13) 278:17(21) 293:12(15) 400:30(36) 412:19(25) 459:12(16) 486:18(23) 537:7(9) 572:24(30) 590:13(17) 688:27(33) 693:31(38) 787:16(20) 824:33(42) 837:17(21) 853:31(41) 863:15(19) 903:11(14) 925:17(20) 979:18(24). Config được chọn bởi portfolio: m=1: 15 instance, m=2: 9, m=3: 6.

### 2.2 Ablation (tất cả @ **40 s**, mini_30, seed 0, 2 workers; 0 invalid ở mọi config)
| config | mean n/UB | mean util | tổng n | W/L/T vs best@40 |
|---|---|---|---|---|
| best (m=1,2,3 portfolio) | 0.7881 | 0.7627 | 559 | — |
| (a) m=1 tiling đơn kit | 0.7759 | 0.7508 | 547 | 2/9/19 |
| (b) m=2 | 0.7851 | 0.7597 | 556 | 0/2/28 |
| (b) m=3 | 0.7879 | 0.7625 | 559 | 2/2/26 |
| (b) m=4 | **0.7973** | 0.7714 | 563 | 5/1/24 |
| (c) m=1 + clustering mild (ngưỡng 0.7) | 0.7674 | 0.7426 | 541 | 0/12/18 |
| (c) m=1 + clustering forced (≤3 cặp) | 0.7499 | 0.7255 | 527 | 0/17/13 |
| rows=2 (2 hàng, H≈750, m=1,2) | 0.7839 | 0.7586 | 556 | 2/5/23 |
| không module: greedy kit-by-kit BL-NFP, restart | 0.7910 | 0.7656 | 559 | 4/4/22 |

Cluster mild có mặt ở 17/30 instance (TB 1.6 cặp/kit); forced ở 30/30 (TB 4.4).

### 2.3 Mật độ module (kit area · m / (P · 1500)), mỗi (instance, m) search 15 s, 30 instance
| m | one-shot block (không chu kỳ, `dens0`) | periodic pitch (`dens`) TB | median | min–max |
|---|---|---|---|---|
| 1 | 0.545 | **0.771** | 0.776 | 0.616–0.845 |
| 2 | 0.679 | 0.792 | 0.791 | 0.738–0.853 |
| 3 | 0.716 | 0.796 | 0.796 | 0.749–0.848 |
| 4 | 0.752 | 0.798 | 0.796 | 0.765–0.852 |

Đọc: module 1 kit đóng như block chữ nhật chỉ đạt 0.545 (đầu/đuôi răng cưa), nhưng khi interlock theo chu kỳ lên 0.771; tăng m từ 1→4 chỉ thêm +2.7 điểm % mật độ (bão hoà nhanh sau m=2). Mất mát do tiling (một lần/hàng): extent − P (≈ 0.3–1 pitch) và phần dư cuối vải — bù lại bằng fill kit nguyên; ở m lớn thì tổn thất lượng tử hoá lớn hơn nhưng fill bù được (xem `evals` trong info json: ví dụ set_000048 m=3: 2 copy×3 + fill 5 kit = 8 > 7 của m=1).

Lưu ý: util cuối (0.769) < mật độ periodic (0.77–0.80) ~ vài % do đầu/đuôi vải và làm tròn xuống số kit.

## 3. Điểm mạnh
- Valid 100% (0 invalid / 150+ lần chạy bench), runtime ổn định, RSS nhỏ; util ≈ 0.77 vs shelf 0.34.
- Search được khấu hao: module nhỏ → thử hàng nghìn (m=1: ~2200 attempt/15 s) và pitch có interlock tự động.
- Kết quả gần như độc lập với seed/thời gian (best@30 s ≈ best@120 s: 0.790 vs 0.794) → an toàn khi bị contention.
- Mọi instance ra kết quả ≥ 0.71 n/UB; không có thất bại cứng.

## 4. Điểm yếu và phân tích
1. **Tiling không thắng greedy kit-by-kit**: greedy BL-NFP (restart đến hết giờ) 0.7910 ≈ best 0.7881 @40 s (W/L/T 4/4/22), m=4 0.7973. Trong cùng engine, lợi thế "cùng một kit lặp n lần" chưa tạo khác biệt vì BL greedy trên cả strip đã tự tìm được mật độ ~0.77–0.80; lợi ích lý thuyết của tiling (search sâu 1 module) bị chặn bởi chất lượng search (xem 4.3), không phải bởi cấu trúc.
2. **Clustering không giúp, còn hại**: mild −0.009, forced −0.026 n/UB (0/12/18 và 0/17/13 vs best). Lý do: (i) metric convex-hull bỏ qua việc packer NFP đã tự lấp các "túi" lõm; (ii) cluster là polygon đã fill hole và đã simplify → mất khe hở có thể dùng; (iii) cluster to hơn → ít vị trí/rotation (chỉ 4 góc) → pitch xấu hơn; (iv) cluster cố định cấu trúc cặp trước khi biết hình dạng phần còn lại. Với trouser panels convexity median 0.935 thì cặp hiếm khi tốt hơn đáng kể (chỉ ~57% instance có ≥1 cặp thoả ngưỡng mild).
3. **Search bão hoà sớm**: P của m=1 hầu như không giảm sau ~12 s (set_000070: 183.66 mm ở cả 12 s và 60 s; 4 vs 8 góc xoay không cải thiện, 8 góc còn chậm hơn vì NFP cache lớn gấp ~4). Thành công của greedy chỉ xảy ra sớm (~30–80 lần thành công trong hàng chục nghìn attempt); thêm re-sort theo vị trí cho +0.1–1% mật độ. Cần thuật toán mạnh hơn (local search/overlap-minimisation) chứ không phải random restart.
4. **Lượng tử hoá**: n nhỏ (UB 7–14 ở ~40% instance, ví dụ set_000096: 6/7 = 0.857, set_000903: 11/14) → mỗi kit ±7–14% n/UB; sai khác 1 kit làm n/UB đổi nhiều hơn mọi khác biệt giữa config.
5. **Instance yếu nhất (best120)**: set_000459 (12/16 = 0.75) và set_000979 (18/24 = 0.75), cũng set_000037 26/34 (0.765); ảnh `module_tiling_best120_set_000459.png` — còn nhiều khoảng trống giữa các cột (piece dài thẳng đứng + mảnh cong xanh lá không lấp được), đầu trái ~100 mm và phần đuôi trống. Instance tốt nhất: set_000096 (6/7 = 0.857), 000925 (0.85).
6. rows=2 (xếp 2 hàng không interlock theo y) kém hơn một chút (0.784 vs 0.788) → H=750 làm mất tự do.
7. Mật độ chu kỳ chỉ ~0.77–0.80, trong khi diện tích convex-hull của piece đã giới hạn ≈ 0.93 → còn dư địa ~10 điểm % mà BL greedy không khai thác.

### Bug đáng ghi nhận (cho các nhóm khác dùng Clipper)
`pyclipper.MinkowskiDiff/MinkowskiSum` với polygon đóng cho kết quả **chỉ là phần quét biên**: (a) trả `B−A` thay vì `A−B` (đối số đảo), (b) khi pattern lồi nằm trọn trong path hoặc ngược lại, phần trong là "hole" giả ⇒ packer đặt đè nhau (đã gặp: 26/26 kit bị loại ở bước verify). Cách sửa ở trên (phân rã lồi + 2 polygon fill + bỏ hole sliver) cho 0 invalid sau đó. Cũng cần chuẩn hoá hướng outer của từng NFP trước khi union NONZERO (hướng lẫn lộn → xoá nhau).

## 5. Ý tưởng cải tiến
1. Thay random-restart bằng local search trên module chu kỳ: overlap-minimisation / separation (như Sparrow, jostle) với P giảm dần; dùng NFP cache đã có làm kiểm tra khả thi. Module nhỏ (m=1) rất phù hợp để chạy hàng triệu bước.
2. Góc xoay liên tục / theo cạnh dài của từng type (edge-aligned) thay vì lưới 4–8 góc cố định; tính NFP trực tiếp cho các góc ưa thích.
3. Chọn m·rows·(pitch xiên): cho phép lattice 2D (shift x giữa các hàng + pitch y có interlock) thay vì chỉ 1D theo x.
4. Fill tốt hơn ở hai đầu vải (kể cả đầu trái x<~100 mm), và quyết định số copy bằng DP/ước lượng diện tích dư thay vì thử c, c−1.
5. Hybrid: module chu kỳ cho phần thân + solver chung (NFP-BLF/Sparrow) cho phần đuôi và "re-optimise" toàn bộ vài kit cuối.
6. Clustering chỉ nên dùng cho piece rất lõm (convexity < 0.5; 381/11593 type) và đánh giá bằng pitch thật của module thay vì metric hull.

## 6. Reproduce
```
PYTHONPATH=src .venv/bin/python experiments/harness/bench.py --solver module_tiling.solver:solve \
   --split mini_30 --time 120 --seed 0 --workers 2 --out results/bench/module_tiling_best120.csv
# ablation: solver:solve_m1 / solve_m2 / solve_m3 / solve_m4 / solve_m1_clu / solve_m1_cluf / solve_rows2 / solve_greedy
PYTHONPATH=src:baselines .venv/bin/python -m module_tiling.exp_density results/bench/module_tiling_density.csv 15
```
Biến môi trường `MT_INFO_DIR` ghi diagnostics (m chọn, P, mật độ, #fill, #cluster) per instance.
