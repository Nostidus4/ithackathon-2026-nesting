# V5-P3: Throughput hypothesis (H3) — concave vs convex sets

Setup: k=2, 2 workers, seeds 0,1, T=40 vs T=160; production env (KAS_ROTBIAS=8, KAS_POLES=32:0,8:0.8,4:0.9), orient schedule qua `--orient 0.7:0,0.3:free` (blk không đọc KAS_ORIENT nên dùng flag tương đương). Script: `experiments/v5_p3_throughput/run.sh`, `analyze.py` (python3.11, numpy). Raw: `results/bench/v5_p3_throughput/T{40,160}/results.jsonl`.

## 1. Throughput
blk log sẵn `evals`, `moves`, `iters`, `n_feas` (RunStats.prof). Corr(mean vertex count, evals/s) = -0.72 (20 runs). Median evals/s: concave (mean V 58-73) ~ 2.8e5; convex (V 20-26) ~ 4.0e5 (xem script cho moves/iters). Tức complex sets có ~30% ít evaluations/s, KHÔNG phải 3-4x. (Giả định: stats.prof trong run_schedule là tổng; evals/s T40 ~ T160 nên hợp lý.)

## 2. Time sensitivity (width gain T160 vs T40, %)
Concave (n=12): median 0.97%, mean 1.20%. Convex (n=8): median 0.64%, mean 0.77%.
Diff of medians = +0.32 pt, bootstrap 95% CI [-0.30, +1.04] (10k resamples, seed-level, không cluster theo set).
Per-run: concave 0.04..2.96%, convex 0.15..1.67%. Mọi nhóm đều có gain nhỏ (<3%) dù 4x thời gian.

## Verdict
Theo decision rule: H3 KHÔNG được ủng hộ (diff 0.32 < 1.0, CI chứa 0) và cũng không bị bác hẳn (0.32 > 0.3, ngay biên). Kết luận thực tế: 4x time chỉ cho ~1% ở cả hai nhóm, chênh lệch concave-convex <=0.3 pt điểm ước lượng; nghiêng về H3' (loss do hình học, không phải computation). Step 3 (KAS_SIMPL_TOL=0.003) KHÔNG chạy vì điều kiện >=1% không đạt.

## Uncertain / not done
- n nhỏ (10 sets, 20 pairs); CI rộng, không loại trừ gain chênh ~1 pt. Noise width 0.7-1% cùng cỡ với tín hiệu.
- Throughput mới đo evals/s, không đo chi phí/eval riêng theo vertex; sets concave cũng khác về kích thước/số piece.
- Chưa test k khác, chưa chạy SIMPL_TOL arm.
