# V3-D3b: k lớn (8, 12) cho set kit nhỏ ở budget dài

Issue #16. Giả thuyết: set kit nhỏ có chi phí tường b = 17-28 mm/block (D3), nên block lớn hơn (k=8,12) bỏ bớt tường và hẹp hơn 3-6% mỗi kit.

## Thiết lập (đã chạy thật)
- `blk batch` (binary main, không cần patch: `k` không bị chặn ở 4; k=8, 12 chạy được), 2 workers, 1 job. Mã: `experiments/v3_d3b/run.sh`, `analyze.py`. Raw: `results/bench/v3_d3b/raw/results.jsonl`.
- Sets (4 trong 8 dự kiến, theo UB lớn nhất trong dev50): set_000196, 000801, 000295, 000400. **Chỉ seed 0**.
- Eq-compute: T = 30 s*k (k=2:60, 4:120, 8:240, 12:360). Eq-wall: T = 240 s cho mọi k.
- Máy dùng chung tải cao (load 25-30), nên số vòng lặp thực tế/k thấp hơn bình thường; hai protocol cùng điều kiện nên so sánh nội bộ vẫn hợp lệ.

## Kết quả: width/kit (mm) và tỉ lệ so với k=2
| set | k2 | k4 | k8 | k12 | r4 | r8 | r12 |
|---|---|---|---|---|---|---|---|
| **Eq-compute** | | | | | | | |
| 196 | 166.7 | 168.3 | 167.5 | 166.9 | 1.010 | 1.005 | 1.001 |
| 295 | 184.9 | 183.5 | 183.5 | 183.9 | 0.992 | 0.992 | 0.994 |
| 400 | 190.1 | 186.5 | 185.9 | 188.4 | 0.981 | 0.978 | 0.991 |
| 801 | 180.9 | 173.7 | 175.0 | 176.4 | 0.960 | 0.968 | 0.975 |
| median | | | | | 0.987 | 0.985 | 0.993 |
| **Eq-wall 240 s** | | | | | | | |
| 196 | 166.4 | 169.0 | 167.5 | 168.2 | 1.015 | 1.007 | 1.010 |
| 295 | 182.6 | 183.5 | 183.5 | 186.2 | 1.005 | 1.005 | 1.020 |
| 400 | 187.6 | 185.3 | 185.9 | 188.8 | 0.988 | 0.991 | 1.006 |
| 801 | 178.9 | 173.7 | 175.0 | 176.6 | 0.971 | 0.978 | 0.987 |
| median | | | | | 0.997 | 0.998 | 1.008 |

Số kit tối đa trong 6000 mm (DP knapsack trên width đo được, block k in {2,4,8,12}, không có k=1/3 nên phần dư thô): n(k<=4) = n(tất cả k) ở cả 4 set (196: 34/36, 295: 32, 400: 32, 801: 34; eq-compute/eq-wall cho 196 khác nhau do nhiễu k=2). Baseline dev50 n: 36, 32, 32, 34. Tức k lớn không thêm kit nào, và các n này không vượt baseline (bảng n chỉ là ước lượng từ width, không phải kết quả chạy đầy đủ `kas`).

## Kết luận
- **Không thắng**: k=8/12 không đạt ngưỡng >= 2% hẹp hơn k=2 ở eq-wall (median 0.998 và 1.008); tốt nhất luôn là k=4 (set 801: -2.9%, 400: -1.2%), còn k=12 thường tệ hơn k=4 (nhiều cặp rot/vị trí hơn, search kém hội tụ trong 240 s).
- Set 196 (kit nhỏ nhất, 167 mm) phẳng theo k: không có lợi ích bỏ tường như D3 dự đoán (b của 196 nhỏ hoặc bị bù bởi chất lượng search giảm).
- Mức tăng k=2 -> k=4 đã có sẵn trong kas (k<=4); không cần đổi sched.rs / kas-compose kmax. Khuyến nghị: không thêm k>4. Nếu muốn thử tiếp: chạy k=3,4 dài hơn cho set kit nhỏ (không phải k lớn).

## Hạn chế
Chỉ 4/8 set, 1 seed (nhiễu width ~1% giữa seed không được đo); không có k=1,3 trong DP; set 101/159/026/128 và seed 1 chưa chạy (dừng vì kết luận rõ và tốn ~25 phút/set-seed). Run 101 dang dở bị loại khỏi raw.
