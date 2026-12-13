# Exp A — NFP-based constructive placement (Bottom-Left trên No-Fit Polygon), góc quay rời rạc

Code: `baselines/nfp_blf/` (`solver.py`, `msum.c` + `libmsum.dylib`, `run_ablation.sh`, `summarize.py`).
Bench: `results/bench/nfp_blf_<cfg>.csv`, tổng hợp `results/bench/nfp_blf_summary.csv`.
PNG: `results/bench/nfp_blf_best_set_000400.png`, `results/bench/nfp_blf_worst_set_000048.png`.

> **CAVEAT quan trọng:** toàn bộ số liệu đo khi máy bị oversubscribe (load average 25–175 trên 8 core, mỗi worker chỉ được ~30% CPU).
> Các config constructive (không time-budget) không bị ảnh hưởng về n, chỉ runtime bị thổi phồng. Config `c_R4_area_ls`
> (dùng hết 120 s) **bị ảnh hưởng trực tiếp**: số lần đánh giá local search ít hơn nhiều so với khi máy rảnh => n/UB thực tế có thể cao hơn.
> Seed = 0, một lần chạy mỗi config (chưa có phương sai giữa các seed).

## 1. Kết quả chính (mini_30, `--time 120`, `--workers 2`, seed 0)

Config tốt nhất: **`c_R4_area_ls`** = 4 góc {0,90,180,270}, thứ tự area-desc, + local search thứ tự/góc quay dùng hết ngân sách.

| config | mean n/UB | mean util | #invalid | mean runtime (s) | mean n |
|---|---|---|---|---|---|
| c_R2_kit (0,180; kit-by-kit) | 0.7172 | 0.6942 | 0 | 2.6 | 17.07 |
| c_R4_kit | 0.7450 | 0.7213 | 0 | 3.6 | 17.67 |
| c_R8_kit | 0.7450 | 0.7213 | 0 | 8.0 | 17.67 |
| c_R16_kit | 0.7458 | 0.7220 | 0 | 16.1 | – |
| c_R2_area | 0.7448 | 0.7210 | 0 | 4.7 | – |
| c_R4_area | 0.7626 | 0.7384 | 0 | 5.3 | – |
| c_R8_area | 0.7643 | 0.7400 | 0 | 12.6 | – |
| c_R16_area | 0.7636 | 0.7394 | 0 | 44.7 | – |
| c_R4_inter (xen kẽ kiểu) | 0.7467 | 0.7229 | 0 | 8.2 | – |
| c_R2A_area (0,180 + góc căn theo min-area-rect) | 0.7602 | 0.7360 | 0 | 12.6 | – |
| c_R4A_area | 0.7654 | 0.7411 | 0 | 18.2 | – |
| c_R4_area_left (tiêu chí min x trái thay vì phải) | 0.7583 | 0.7343 | 0 | 13.6 | – |
| **c_R4_area_ls** (best) | **0.7789** | **0.7541** | **0** | 117.0 | 18.50 |

(Số n từng instance: xem `per_instance_n` trong `nfp_blf_summary.csv`.) 0 invalid / 0 timeout / 0 crash ở tất cả 13 config (validator bench).

**Local search so với constructive (`c_R4_area` → `c_R4_area_ls`):** +1 kit ở **11/30** instance, 0 instance kém đi; mean n/UB +0.0163.

n từng instance (UB = floor(L·W/A_set)):

| set | UB | R2_kit | R4_kit | R4_area | R16_area | R4_area_ls |
|---|---|---|---|---|---|---|
| 000033 | 9 | 6 | 7 | 7 | 7 | 7 |
| 000037 | 34 | 24 | 24 | 25 | 25 | 25 |
| 000041 | 32 | 22 | 24 | 24 | 24 | 24 |
| 000048 | 10 | 6 | 7 | 7 | 7 | 7 |
| 000070 | 41 | 32 | 33 | 33 | 34 | 34 |
| 000096 | 7 | 5 | 5 | 5 | 5 | 5 |
| 000101 | 35 | 24 | 25 | 27 | 27 | 28 |
| 000136 | 35 | 25 | 27 | 27 | 27 | 28 |
| 000249 | 17 | 11 | 12 | 13 | 13 | 13 |
| 000264 | 11 | 8 | 8 | 8 | 8 | 9 |
| 000270 | 13 | 9 | 9 | 10 | 10 | 10 |
| 000278 | 21 | 16 | 16 | 17 | 17 | 17 |
| 000293 | 15 | 11 | 11 | 11 | 11 | 12 |
| 000400 | 36 | 28 | 29 | 29 | 29 | 30 |
| 000412 | 25 | 18 | 19 | 19 | 19 | 19 |
| 000459 | 16 | 11 | 12 | 12 | 12 | 12 |
| 000486 | 23 | 17 | 17 | 18 | 18 | 18 |
| 000537 | 9 | 7 | 7 | 7 | 7 | 7 |
| 000572 | 30 | 20 | 21 | 22 | 23 | 23 |
| 000590 | 17 | 12 | 13 | 13 | 13 | 13 |
| 000688 | 33 | 25 | 26 | 27 | 27 | 27 |
| 000693 | 38 | 30 | 31 | 31 | 31 | 31 |
| 000787 | 20 | 15 | 15 | 15 | 15 | 16 |
| 000824 | 42 | 32 | 32 | 34 | 34 | 34 |
| 000837 | 21 | 15 | 16 | 16 | 16 | 16 |
| 000853 | 41 | 28 | 29 | 29 | 30 | 30 |
| 000863 | 19 | 14 | 14 | 15 | 14 | 15 |
| 000903 | 14 | 10 | 10 | 10 | 10 | 11 |
| 000925 | 20 | 15 | 15 | 16 | 16 | 16 |
| 000979 | 24 | 16 | 17 | 17 | 17 | 18 |

Đọc bảng:
* Góc quay: 2 -> 4 góc cho +0.028 (kit) / +0.018 (area); 4 -> 8 -> 16 góc gần như không thêm gì (R8_kit trùng R4_kit trên mọi instance; R16_area thậm chí thấp hơn R8_area 0.0007). Với tiêu chí BL "min cạnh phải", góc nghiêng 45° hiếm khi thắng.
* Thứ tự: area-desc (n = n_kit+1, +2…) hơn kit-by-kit ~ +0.018; "inter" gần bằng kit.
* Căn góc theo min-area-rectangle (R4A) +0.003 so với R4 nhưng tốn gấp 3 thời gian.
* Local search cho tăng lớn nhất (+0.016) với chi phí chỉ là thời gian đã có sẵn.

## 2. Thuật toán

### 2.1 Chuẩn bị hình học (một lần / instance)
1. Mỗi piece type: đa giác gốc P−G (G = area centroid).
2. **Phân rã lồi xấp xỉ ngoài** (`convex_decompose`): constrained Delaunay triangulation (shapely) + gộp tham lam các mảnh kề nhau; mảnh gộp = **convex hull** của đỉnh các thành viên, được chấp nhận nếu mọi đỉnh thành viên cách biên hull ≤ `TAU = 0.3 mm` (túi lõm sâu ≤ 0.3 mm bị lấp). Hợp các mảnh ⊇ đa giác (bảo toàn tính bảo thủ), diện tích tăng trung bình 0.08% (kiểm tra trên 16 type của set_000033; tau=0 cho 285 mảnh, tau=0.3 còn 135, tau=0.6 còn 90). Nếu không dùng tau, mẫu thực có đường cong số hoá với các khúc lõm nhỏ ⇒ 20-40 mảnh / piece, NFP quá chậm.
3. Mỗi mảnh lồi được offset ra ngoài bởi `outer_offset(part, r = 0.5 + 0.003, quad_segs = 2)` (bảo toàn: offset của hợp = hợp offset). `DELTA = 0.003` (không phải 1e-4) vì NFP tính trên lưới nguyên 1e-3 mm: sai số làm tròn đỉnh ≤ 0.0007 mm mỗi bên, trừ vào khe 2·DELTA = 0.006.
4. Với mỗi góc θ: xoay mảnh, làm tròn về int (scale 1000), lấy hull để đảm bảo lồi => đối tượng `Shape(type, θ)`. IFP tính từ bbox đa giác **gốc** đã xoay (không phải bản offset), biên trong 1e-4 mm.

### 2.2 NFP
`NFP(A,B) = ⊕_{a∈parts(A), b∈parts(−B)} (a ⊕ b)` ; mỗi cặp mảnh lồi cộng Minkowski bằng merge cạnh theo góc trong **C (`msum.c`, ctypes, int128 cho tích chéo)**, sau đó gộp hợp bằng `shapely.union_all` (GEOS). Giữ lỗ (pocket khả thi) trong NFP — nghĩa là **có khai thác pocket**: sau đó `box − union(NFP)` giữ nguyên các vùng khả thi nằm trong lỗ.
Cache theo `(shapeA, shapeB)` (góc tuyệt đối, vì xoay cả cặp không phải là tịnh tiến), và `NFP(B,A) = −NFP(A,B)` dùng lại qua đối xứng. Tính lazy; ~600–800 NFP/instance (≈1 s).

Thử nghiệm bỏ: `pyclipper.MinkowskiSum` thẳng trên đa giác lõm 149×119 đỉnh mất 0.54 s/NFP; phân rã lồi + pyclipper union 0.5 s; C + shapely union 0.057 s (trước khi dùng tau); sau khi dùng tau=0.3 trung bình ≈ 1.5 ms/NFP (1.0 s / 605 NFP, đo ở set_000041).

### 2.3 Đặt một piece (BL trên NFP, theo cửa sổ x)
```
place(type t):
  for each angle θ (shape s) of t, thử shape đã thắng lần trước trước:
      limit = best_score - right_extent(s)           # cắt tỉa theo điểm tốt nhất hiện có
      x0 = max(IFP.xmin, lb[s])                       # lb[s]: cận dưới đơn điệu (vùng khả thi chỉ co lại)
      repeat: cửa sổ [x0, x1]  (x1 = x0 + max(60, width))
          N = {các piece đã đặt có bbox NFP giao cửa sổ}  (numpy, không cần dựng NFP)
          region = box(x0..x1, IFP.y) − union_all(translate(NFP(j,s), pos_j) for j in N)
          candidates = đỉnh của region với x < x1 (trừ cửa sổ cuối)
          nếu có: trả về (min x, rồi min y); ngược lại lb[s] = x1; x0 = x1; cửa sổ ×1.5
  score(s) = x + rightmost_extent(s) + 1e-4·y ;  chọn score nhỏ nhất qua các góc
```
Vì vùng khả thi của một shape chỉ co lại khi đặt thêm piece, `lb[s]` làm việc quét từ trái chỉ phải làm gia tăng ⇒ chi phí/piece gần hằng (≈ 8 ms/piece cho 4 góc ở ~500 piece, đo 4.2 s/504 piece dưới tải).
Điểm ứng viên là đỉnh của `box − union` (gồm giao điểm các cạnh NFP và đỉnh lỗ); vùng suy biến (điểm/đoạn, zero-area) bị bỏ qua — khả thi chặt mất một ít cơ hội.

### 2.4 Vòng ngoài và cải tiến
```
A. kit-by-kit pack (target UB+1) -> n0 kit hoàn chỉnh đầu tiên (một lượt cho mọi prefix)
B. n = n0+1, n0+2...: pack toàn bộ n·|kit| piece theo area-desc; dừng khi một piece không đặt được vào [0,6000]
LS (c_*_ls), dùng hết thời gian còn lại, target = best_n+1:
   pack trên vải ảo dài 1.6·L, mục tiêu liên tục f = xmax (thoả khi f <= L)
   khởi tạo: tốt nhất trong {kit, area, inter} order
   move: swap / insert hai gene khác type (cục bộ ngẫu nhiên w ∈ {6,30,120,N}) hoặc ép góc quay (gene = (type, góc cưỡng bức | -1))
   chấp nhận nếu f' <= f (cho đi ngang), abort sớm khi xmax > f
   resume từ vị trí thay đổi nhỏ nhất k: lưu snapshot (lb, last_best, xmax) sau mỗi piece
   khi f <= L: ghi lời giải n=target, target += 1, nối thêm 1 kit ở cuối order
```
Luôn giữ lời giải hợp lệ tốt nhất; deadline = bắt đầu + T − 3 s (Timeout exception, kiểm tra trong vòng lặp cửa sổ). Cuối cùng chạy kiểm tra nội bộ bằng shapely (`dwithin` 1−1e-6, biên) trước khi trả về; nếu vi phạm ⇒ trả rỗng (đã dùng, bắt được bug `clip_by_rect`, xem 5).

## 3. Lựa chọn cài đặt / quyết định hình học
* Khoảng cách 1 mm: mọi piece offset r=0.503 (quad_segs=2 ⇒ thực tế ≤ 0.5·(1/cos(π/8)) ≈ 0.543 mỗi bên, ≈ +0.08 mm tổng khe so với tối thiểu, mất < 0.1% diện tích) và chỉ cho phép chạm giữa các bản offset. Biên vải: dùng bbox đa giác gốc.
* Dung sai: không dùng epsilon trong NFP; vị trí cuối là đỉnh NFP (int/1000) hoặc giao điểm float (sai số 1e-10) ≪ biên an toàn 0.006.
* Không dùng numba; C extension chỉ cho Minkowski cặp lồi (viết nhỏ, 40 dòng, build: `clang -O2 -shared -fPIC -o libmsum.dylib msum.c`). Không cài thêm package nào.
* Mọi piece cùng type hoán đổi được ⇒ set_id gán theo thứ tự (số thứ tự copy // quantity) ở bước xuất.

## 4. Profiling (set_000041, R4, kit+area, ~500 piece, một lần chạy, máy tải)
| thành phần | thời gian | tỷ lệ |
|---|---|---|
| NFP generation (C Minkowski + union + dựng shapely, 605 NFP) | 1.0 s | ~23% |
| `shapely.union_all` (union các NFP trong cửa sổ, 2771 lần, ~1 ms/lần) | 2.9 s (cumtime) | ~65% |
| `affinity.translate` (30k lần) | 0.8 s | ~18% |
| `difference` (box − union) | 0.16 s | ~4% |
Tổng 4.4 s (t_place 4.2 s gồm cả NFP lazily); 2172 cửa sổ, ≈ 11 NFP/cửa sổ. => **nút cổ chai là union hình học trong GEOS trong lúc đặt**, NFP chỉ ~1/4. Tăng/giảm cửa sổ (win 30–200, hệ số 0.15–3×width) không cải thiện (cửa sổ nhỏ chậm hơn 25–40%). Một eval local search (có resume + abort) ~1.7 s dưới tải (đo trên set_000041: 29 eval trong ~50 s, 19 được chấp nhận) ⇒ chỉ vài chục eval / instance; số này phụ thuộc mạnh vào tải máy.

## 5. Quan sát, điểm mạnh/yếu, phân tích gap tới UB
Điểm mạnh: đúng bảo toàn (0 invalid trên 390 lượt chạy bench), nhanh khi một lượt (3–5 s), khai thác pocket (lỗ NFP), deterministic, không cần tham số nặng; util cải thiện đều theo local search.

Điểm yếu / nguyên nhân gap (mean n/UB 0.78 tốt nhất; util 0.75):
1. **Không có interlocking chủ động:** BL từng piece một chọn vị trí min x của piece đó, không xét "khớp" giữa chân quần xoay 180°. Layout (xem PNG worst set_000048 n=7/10: util 0.686) cho thấy các piece dài dựng thẳng thành cột 3 hàng (3×~500mm ≈ 1500 mm) với khoảng trắng lớn giữa các cột; piece nhỏ (xanh dương/cam) chỉ lấp vào lỗ ở đầu trái.
2. **Gap UB:** UB_area giả định util 100%; (giả thuyết chưa kiểm chứng) util đạt được thực tế của mẫu quần có lẽ chỉ ~0.8–0.85. Các instance chỉ 5–10 kit (set_000048, 096, 537) bị lượng tử hoá: thiếu 3/10 kit tương ứng ~ 3 độ dài kit ~ 1000 mm bỏ phí cho cả dải; n/UB thấp một cách cấu trúc.
3. **Tiêu chí tham lam:** thứ tự area-desc đặt hết piece lớn rải suốt 6000 mm rồi mới điền lỗ bằng piece nhỏ; piece nhỏ hết trước khi lấp được hết lỗ ở phần phải (PNG set_000041 phía phải nhiều khoảng trống).
4. **Góc quay rời rạc 4/8/16 không giúp** vì tiêu chí BL; thêm góc không mang lại khớp tốt hơn. Cần tiêu chí đánh giá chất lượng khớp (diện tích lãng phí, độ tiếp xúc), không chỉ x.
5. **Local search chậm** vì mỗi eval phải đặt lại ~100–500 piece, mỗi piece tốn một vài ms do union GEOS => ngân sách 120 s chỉ đủ vài chục eval khi máy tải; mới kéo thêm +1 kit ở 11/30 instance.
6. Rủi ro đã gặp: `shapely.clip_by_rect` cho NFP có lỗ ra kết quả sai (invalid layout, 93 vi phạm khoảng cách) — đã gỡ; kiểm tra nội bộ cuối bắt được. Zero-area feasible region (điểm khớp khít) bị bỏ qua.

## 6. Ý tưởng cải thiện (kỳ vọng định tính, chưa kiểm chứng)
| ý tưởng | kỳ vọng |
|---|---|
| Tăng tốc đặt piece 5–10× (tính union NFP tăng dần/cache theo cặp, thay GEOS bằng C: dựng feasible region bằng quét cạnh trên các NFP lân cận) để LS có hàng nghìn eval | +0.01–0.03 n/UB (LS tăng tuyến tính theo số eval) |
| Tiêu chí chọn vị trí theo diện tích lãng phí / tiếp xúc thay vì min x (và tính cả pocket) | +0.02–0.05, đặc biệt với R8/R16 (khi đó góc nghiêng mới có ích) |
| Cặp piece cố định (ghép 2 chân quần xoay 180° thành "super-piece" rồi NFP) hoặc kit-template | +0.03–0.08 (giải quyết nguyên nhân 1) |
| LS kiểu GA/ALNS trên (order, góc) + chọn n mục tiêu thông minh (ước lượng từ mật độ 1 kit) | +0.01–0.02 |
| Compaction sau khi đặt (trượt từng piece sang trái/xuống dưới bằng NFP) để rút ngắn ℓ | +0.01–0.03 |
| Ngưỡng xấp xỉ lõm tau nhỏ hơn / quad_segs cao hơn | <+0.002 (không đáng kể) |

## 7. Tái hiện
```
PYTHONPATH=src .venv/bin/python experiments/harness/bench.py --solver nfp_blf.solver:c_R4_area_ls \
   --split mini_30 --time 120 --seed 0 --workers 2 --out results/bench/nfp_blf_c_R4_area_ls.csv
# (module `nfp_blf.solver:solve` = cùng config)
```
Môi trường chạy bench gốc: tải CPU rất cao (xem caveat đầu trang); Opus sẽ chạy lại config tốt nhất tuần tự.
Phiên bản code: các config constructive chạy với solver.py trước khi thêm LS-resume (đường code constructive không đổi); `c_R4_area_ls` chạy với bản cuối.
