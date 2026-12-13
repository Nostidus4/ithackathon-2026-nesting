# H3e: "invest the compute in the repeated unit"

## Giả thuyết và setup
- Thay vì 4 block (k=1..4) x 20 s như H3a, dồn thời gian cho block k=1 và k=2 (best-of-S seeds), rồi compose bằng DP của H3a (`experiments/h3/h3.py::compose/assemble`, remainder = DP trên {b1, b2}).
- Build `external/sparrow_s1/target_simd`, split compress-heavy theo `best_split.json` (explore = compress = T/2), 2 workers/run, seeds 0..3, 30 instance `mini_30`.
- Code: `experiments/h3e/{blkrun,analyze,build_final}.py`; raw: `results/bench/h3e/blocks.jsonl` (480 runs + block solutions), `dp_log.txt`, `final_S2.jsonl`, `build_S2.log`.
- Lưới đã chạy: k=1: T=20 (S=4), T=80 (S=4), T=10 (S=2), T=40 (S=2); k=2: T=20 và T=80 (S=2). (Rút gọn so với đề: T=10/40 chỉ 2 seeds, k=2 bỏ T=40, vì CPU bị chia với S1 ceiling/chain đến tận ~06:00; S1 chạy 6 workers song song gần hết thời gian, load 6–10 trên 8 core, nên các run 80 s có thể bị thiếu CPU, tức width là cận pessimistic.)

## Width/kit (mean over 30 sets, mm; tỉ lệ so với k=1, T=20, S=1)
| k | T (s) | S=1 | S=2 | S=4 |
|---|---|---|---|---|
| 1 | 10 | 1.0076 | 1.0019 | - |
| 1 | 20 | 1.0000 (379.5) | 0.9937 | 0.9915 |
| 1 | 40 | 0.9957 | 0.9892 | - |
| 1 | 80 | 0.9908 | 0.9857 | 0.9837 (-1.6%) |
| 2 | 20 | 0.9816 | 0.9792 | - |
| 2 | 80 | 0.9705 | 0.9659 (-3.4%) | - |

(H3a p3 tham chiếu: k=1 380.9, k=2 377.6 mm/kit.) Width/kit giảm chậm theo log(T): 20->80 s cho -1% (1 seed), best-of-4 thêm -0.7%. Seeds đóng góp nhỏ nhưng đơn điệu. Block k=2 có lợi thế -2..-3% so với k=1 ở cùng budget (nhiều cơ hội interlock hơn).

## n/UB bằng DP offline (mean 30 sets; H3a/p3 = 0.8380)
| Config | n/UB |
|---|---|
| k=1 only, 20 s S=1 / 80 s S=1 / 80 s S=4 | 0.8162 / 0.8268 / 0.8324 |
| b1+b2, T=20, S=1 | 0.8388 (~ H3a, 1 block size ít hơn nhưng tương đương) |
| b1+b2, T=20, S=2 | 0.8408 |
| b1+b2, T=80, S=1, 2 hoặc 4 | **0.8471** (cùng n cho mọi S) |

=> Phần lớn lợi ích đến từ (a) mix k=1+k=2 và (b) tăng T 20->80 s (+0.8 pt); S>1 không đổi n (n là số nguyên, cải thiện 0.5-1% width không vượt ngưỡng).

## Config thực tế
2 seeds x k=1 + 2 seeds x k=2, mỗi run 80 s/2 workers = 8 core, wall ~80 s + compose 0.2-2.6 s (<= ~85 s; còn dư cho 1 bước warm-start H3b nếu muốn). (S=1 cho cùng n, chỉ cần 4 core.)

Kết quả build thật (`build_final.py 2`, 30 sets):
- n/UB = **0.8471** vs H3a/p3 0.8380 (+0.91 pt, +8 kit tổng/600).
- Theo instance so với p3: +1: 9, 0: 20, -1: 1 (set_000925: 17 vs 18, p3 dùng block k=3/4), +2: 0.
- Invalid: exact 0/30, demo oracle (raw) 0/30 => repair không cần thiết; min gap 1.0030 mm.

## Verdict và caveats
- Giả thuyết đúng một phần: đầu tư vào unit cho +0.9 pt (khớp dự đoán "vài %" width -> chỉ ~1-3% width, tức +~0.3-0.5 kit/instance), nhưng không phải bước nhảy; lợi ích bị ceiling bởi làm tròn nguyên của n và bởi plateau của sparrow (T 20->80 chỉ -1%).
- Không gian còn lại: nhiều instance dư 100-500 mm cuối tấm (vd 925: xmax 5689, 033: 5776), tức vấn đề là remainder/biên chứ không phải width unit; kết hợp thêm block k=3/4 của p3 (hybrid max) có thể sửa -1 và thêm ít nhất vài kit; chưa thử.
- Mẫu nhỏ (30 sets, +8 kit); chênh lệch từng instance +-1 kit nằm trong nhiễu của lựa chọn seed. Phép đo bị nhiễu CPU (S1 chạy song song). Không chạy H3b warm start trên đầu ra này.
