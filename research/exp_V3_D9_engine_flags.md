# V3-D9: engine settings ở budget dài (block level, paired)

Issue #15. Code: WP3 (`--explore-frac`, feature `simd`) + WP4 (`--rounds`, `--kmax`) re-apply lên `algo/v3-d9-engine-flags`; thêm env-var knob trong `kas/crates/sparrow/src/config.rs` (`KAS_SAMPLES`, `KAS_POLES`, `KAS_SIMPL_TOL`; vắng mặt = default không đổi).

## Setup
6 set dev50 trải theo baseline util (set_000720 .765, 000596 .80, 000565 .818, 000648 .83, 000190 .842, 000278 .864), seeds 0,1, 2 workers, 1 blk tại một thời điểm, T=120 s (k=2). Metric: log(width/kit so với default) ghép theo (set, seed); 12 cặp; bootstrap CI 95%. Noise seed ~0.7-1% mỗi run, nên chỉ hiệu ứng >= ~0.6% là phát hiện được.
Runner: `experiments/v3_d9/run_d9.sh`; phân tích: `experiments/v3_d9/analyze_d9.py`; số liệu thô: `results/bench/v3_d9/<cfg>/results.jsonl`.

## Kiểm tra default không đổi
blk cũ vs blk mới (set_000596, k=2, T=20, seed 0, 2 workers): 808.5/810.3 (cũ) vs 801.5/815.1/807.2 (mới, kể cả `--explore-frac 0.5`). Sparrow KHÔNG bit-deterministic với 2 workers (giới hạn thời gian), nên so phân phối: nằm trong cùng dải noise. Unit test `split_budget(b,0.5)` bit-identical với split cũ pass. `cargo test --release -p kas -p kas-blocks -p kas-compose`: toàn bộ pass; `kill_midway` (e2e) fail 1 lần dưới load ~38 rồi pass 2/2 khi chạy lại (timing, không liên quan thay đổi). Có `ctrl_old` (blk cũ, T=120) để đo noise cặp binary nếu chạy xong.

## Kết quả (xem bảng được cập nhật ở dưới)
Lưu ý: cột evals/s so với default KHÔNG đáng tin vì máy chia sẻ, load thay đổi mạnh giữa các lượt (load avg 20-40); chỉ width là so được, và cũng bị ảnh hưởng load (ít CPU hơn = ít evals hơn).
