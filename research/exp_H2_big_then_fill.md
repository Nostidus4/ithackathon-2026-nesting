# Exp H2 — "Large pieces structured first, small pieces fill holes afterwards"

Code: `baselines/hybrid_h2/solver.py` (import `Engine`, `search_module`, `pack_cyl`, `build_tile` từ `baselines/module_tiling`, không sửa bản gốc). Kết quả: `results/bench/hybrid_h2_t80_bl.csv` (best), `hybrid_h2_t80_contact.csv`, per-instance info `results/bench/hybrid_h2_info/*.json`, PNG `results/bench/hybrid_h2_set_000278_{before,after}.png`, `..._000249_{before,after}.png` (before = chỉ piece LARGE, after = layout cuối).

> **CAVEAT contention.** Máy dùng chung với 3 experiment khác: `uptime` lúc chạy là load 9 (dev), 20-63 (đầu run mini_30 bl), 12-22 (run contact). Opus yêu cầu chờ load ≤ 12 nhưng load chưa bao giờ giảm dưới ngưỡng lâu; chỉ chạy 1 bench (workers 2) tại một thời điểm. Solver time-budgeted nên số liệu bị đánh giá thấp một phần; chênh < 1 kit/instance nằm trong nhiễu.

## 1. Phương pháp

1. **Split**: xếp type theo diện tích giảm dần, LARGE = các type đầu cho tới khi tích luỹ ≥ thr (80%) diện tích kit (2–6 type, TB ~4; còn lại là SMALL: waistband, strip, facing...). Không xử lý riêng piece dài (đã nằm trong LARGE vì diện tích lớn).
2. **Large structured = periodic module của B** (cylinder, chu kỳ P theo x, H = 1500, m ∈ {1,2,3} kit/module), 4 góc {0,90,180,270}. Row-based/knapsack-y **không làm** (thiếu thời gian; B đã cho thấy rows=2 kém hơn).
3. **Small fill trong lỗ**: SMALL của m kit được đặt vào CHÍNH strip chu kỳ (obstacle = large nhân bản ±K chu kỳ, + self-overlap `self_ok`), 8 góc (k·45°), vị trí = đỉnh của vùng khả thi (IFP − ∪NFP, kể cả pocket). Criterion: `bl` (min x + 0.1y) hoặc `contact` (max diện tích `piece.buffer(4mm) ∩ obstacles`, ứng viên = 3 vị trí BL tốt nhất + 12 ngẫu nhiên / góc).
4. **Phát hiện quan trọng khi dev**: large-only pitch P_L có mật độ đã 0.73–0.78 *so với diện tích large* ⇒ SMALL (~20% diện tích) không thể vào lỗ của P_L (v1: chỉ 26/28, 49/66 small vào được ⇒ n thấp hơn B; stretch đều P×1.03–1.08 không giúp). Vì vậy bản cuối là **two-phase module search** (`search_h2`): pitch P_t giảm dần kiểu B (random restart + replay), mỗi attempt = pack LARGE tại P_t (BL-NFP) → hole-fill toàn bộ SMALL của m kit; chấp nhận P_t chỉ khi **mọi** SMALL vào được. P khởi đầu = 1.25·P_L (P_L từ `search_module` large-only, 8% thời gian). Thời gian search = 75% còn lại, chia m theo trọng số 1/1.5/2.
5. **Tile + top-up**: tile c hoặc c−1 bản sao module; rồi `topup`: thêm piece cần cho kit N+1, N+2... (BL-NFP, cửa sổ 700 mm sau front, 2 attempt). **Kit identity tuỳ ý**: N = min_t ⌊cnt_t / q_t⌋; set_id gán sau cùng ⇒ không cần "kit-level" hợp lệ.
6. **Verify**: shapely exact trên polygon gốc (bounds, dwithin 1 mm); piece vi phạm bị bỏ từng cái, N tính lại; bench validate lần nữa.

```
split(thr) -> LARGE, SMALL
for m in (1,2,3):
    P_L = search_module(LARGE, m)                        # large only
    best_m = search_h2(m, P0=1.25*P_L):
        loop (random restart / replay order, P_t decreasing):
            L = pack_cyl(LARGE x m, P_t)                 # structured
            S = period_fill(SMALL x m, obstacles = L(+-K shifts), 8 angles, crit)
            accept iff all SMALL placed
for each m: tile c, c-1 copies; topup(whole kits at the tail); N = min_t cnt_t // q_t
return best N; verify per piece; assign sets
```

## 2. Kết quả (mini_30, 120 s, seed 0, workers 2, 0 invalid, 0 timeout)

| variant | mean n/UB | mean util | tổng n | W/L/T vs B | #invalid | runtime TB (max) |
|---|---|---|---|---|---|---|
| B module_tiling best120 | 0.7944 | 0.7689 | 563 | — | 0 | 102.3 s |
| **H2 thr80 + `bl` (best)** | **0.7927** | 0.7673 | 561 | 1 / 3 / 26 | 0 | 92.0 s (96.9) |
| H2 thr80 + `contact` | 0.7838 | 0.7585 | 555 | 1 / 9 / 20 | 0 | 92.9 s (99.3) |

H2-bl vs B: hơn ở set_000412 (+1: 20 vs 19); kém ở 000136 (−1), 000400 (−1), 000572 (−1); 26 instance bằng nhau. Dev-4 (set_000249/041/048/278) cả hai đều 13/26/8/17.
Contact kém hơn B ở 9 instance (037, 048, 101, 136, 400, 572, 824, 837, 853: −1 mỗi cái) và hơn ở 693 (+1).
Mật độ module (whole kit, m chọn, `modules.dens`) TB = 0.792 (0.74–0.86), tương đương periodic-density của B (0.77–0.80); m chọn: m=1: 18, m=2: 8, m=3: 4 instance. `n_tile` ≈ n cuối; top-up thêm 0–3 kit (vd 000412: 18→20, 000824: 30→33).
**Chưa chạy** thr 70/90 và rows-variant trên mini_30 (có sẵn `solve_t70`, `solve_t90` trong solver; mỗi lần chạy ~25–45 phút dưới contention). Vì vậy ảnh hưởng của threshold **chưa đo**.

Ảnh `hybrid_h2_set_000278_after.png`: 17 kit tile đều, SMALL (xanh lá, cam, tím nhỏ) nằm trong khe giữa các panel lớn và cuối cột; còn khoảng trống thấy rõ ở rìa trên/dưới và giữa các cột (piece dài thẳng đứng xanh nhạt).

## 3. Phân tích thất bại
- H2 **không vượt B** (0.7927 vs 0.7944; 1 thắng/3 thua/26 hoà). Lý do chính: B's greedy area-desc BL trên cả kit đã *là* "large first, small later" một cách ngầm (SMALL xếp cuối nên lấp lỗ còn lại); tách thành 2 pha chỉ đổi thứ tự search chứ không tăng chất lượng hole-filling. Pitch hội tụ ≈ P của B (mật độ 0.79 vs 0.77–0.80).
- Cách 2-giai-đoạn **thuần tuý** (large-only P_L rồi nhét small) thất bại: large-only pitch quá chặt (mật độ large 0.73–0.78), SMALL (~20% diện tích) chỉ vào được 55–90%, n_tile = 0–6, n thấp hơn B 1–6 kit. Muốn fill được phải nới pitch ≈ 20% ⇒ quay về mật độ B.
- Criterion `contact` kém `bl` (−0.009): chi phí shapely/attempt làm số attempt giảm (ít restart hơn), và tối đa enclosure cục bộ không tương quan với việc để chỗ cho SMALL sau.
- Lượng tử hoá: n/UB đổi ±0.03–0.14 mỗi kit nên chênh ±1 kit là nhiễu; seed 0 một lần chạy.
- Hạn chế: góc large chỉ 4 góc (như B), small 8 góc; không làm small 16 góc/continuous, không có large rows.

## 4. Ý tưởng tiếp theo
1. Hole-filling phải **joint** với large: đánh giá large layout bằng "dung lượng lỗ" (diện tích pocket usable) trong search, thay vì accept/reject nhị phân; hoặc local search (swap/jostle) trên module.
2. Large ở góc liên tục/edge-aligned (180° pairs head-to-tail) — mật độ large 0.75 là trần chính; mỗi +3% large density ≈ +1 kit.
3. Small piece rotate liên tục + nhiều lần restart riêng cho phần fill (rẻ vì piece nhỏ) với objective = tổng diện tích small đặt được.
4. Dùng H2 chỉ như "post-pass" trên layout B (xoá SMALL của B rồi fill lại tối ưu) để rút ngắn đuôi.

## 5. Reproduce
```
PYTHONPATH=src:baselines H2_INFO_DIR=results/bench/hybrid_h2_info .venv/bin/python experiments/harness/bench.py \
  --solver hybrid_h2.solver:solve --split mini_30 --time 120 --seed 0 --workers 2 --out results/bench/hybrid_h2_t80_bl.csv
# variants: solve_contact, solve_t70, solve_t90 (cfg.mode="two_phase"; mode!="two_phase" = v1 large-only + stretch)
```
