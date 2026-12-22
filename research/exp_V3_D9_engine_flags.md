# V3-D9: engine settings ở budget dài (block level, paired)

Issue #15. Code: WP3 (`--explore-frac`, feature `simd`) + WP4 (`--rounds`, `--kmax`) re-apply lên `algo/v3-d9-engine-flags`; thêm env-var knob trong `kas/crates/sparrow/src/config.rs` (`KAS_SAMPLES`, `KAS_POLES`, `KAS_SIMPL_TOL`; vắng mặt = default không đổi).

## Setup
6 set dev50 trải theo baseline util (set_000720 .765, 000596 .80, 000565 .818, 000648 .83, 000190 .842, 000278 .864), seeds 0,1, 2 workers, 1 blk tại một thời điểm, T=120 s (k=2). Metric: log(width/kit so với default) ghép theo (set, seed); 12 cặp; bootstrap CI 95%. Noise seed ~0.7-1% mỗi run, nên chỉ hiệu ứng >= ~0.6% là phát hiện được.
Runner: `experiments/v3_d9/run_d9.sh`; phân tích: `experiments/v3_d9/analyze_d9.py`; số liệu thô: `results/bench/v3_d9/<cfg>/results.jsonl`.

## Kiểm tra default không đổi
blk cũ vs blk mới (set_000596, k=2, T=20, seed 0, 2 workers): 808.5/810.3 (cũ) vs 801.5/815.1/807.2 (mới, kể cả `--explore-frac 0.5`). Sparrow KHÔNG bit-deterministic với 2 workers (giới hạn thời gian), nên so phân phối: nằm trong cùng dải noise. Unit test `split_budget(b,0.5)` bit-identical với split cũ pass. `cargo test --release -p kas -p kas-blocks -p kas-compose`: toàn bộ pass; `kill_midway` (e2e) fail 1 lần dưới load ~38 rồi pass 2/2 khi chạy lại (timing, không liên quan thay đổi). Có `ctrl_old` (blk cũ, T=120) để đo noise cặp binary nếu chạy xong.

## Kết quả (xem bảng được cập nhật ở dưới)
Lưu ý: cột evals/s so với default KHÔNG đáng tin vì máy chia sẻ, load thay đổi mạnh giữa các lượt (load avg 20-40); chỉ width là so được, và cũng bị ảnh hưởng load (ít CPU hơn = ít evals hơn).

## Kết quả cuối (xem `results/bench/v3_d9/summary_d9.md`, số thô trong `*/results.jsonl`)
Quy ước: % = thay đổi width/kit so với default (âm = hẹp hơn = tốt), ghép theo (set, seed).

### Cảnh báo thiết kế
Phần A chạy tuần tự từng config (default chạy đầu tiên, lúc máy tải nặng: evals/s trung bình default 295k so với 640-660k của default chạy lại sau đó). `ctrl_old` (binary cũ, cùng config) có evals/s 1.6x default nhưng width -0.05%: evals/s KHÔNG so được giữa các lượt, và width cũng có thể bị lệch nhỏ do load. Vì vậy chỉ phần B-D (xen kẽ theo thời gian: mỗi (set, seed) chạy tất cả config liên tiếp) là bằng chứng chính; phần A chỉ mang tính tham khảo.

### Kết luận theo knob
- explore-frac 0.2/0.35: không có tác dụng (trong noise). 0.7: -0.5% median, CI loại 0 nhưng nằm ở ngưỡng noise và bị confound load; chưa dám khuyến nghị. k=4 + ef0.7 không hơn k=4 default.
- poles_lo (`KAS_POLES=32:0,8:0.8,4:0.9`, giảm số pole của fail-fast surrogate 64/16/8 -> 32/8/4, mỗi truy vấn va chạm rẻ hơn, nhiều evals/s hơn ~1.4x): A -1.5% (10/12); B replicate seeds 2,3 interleaved -1.29% [-2.08,-0.50] (9/12); C (seeds 0,1 interleaved) -0.89% [-1.76,+0.01] (8/1/3). Pooled 24 cặp interleaved: xem số ở cuối file. Replicate được về hướng, độ lớn ~1%.
- poles_vlo (16/4/2): -0.57% [-1.38,+0.37], không tốt hơn poles_lo => xu hướng không tiếp tục; dừng ở poles_lo.
- simpl003 (`KAS_SIMPL_TOL=0.003`): A -0.64% (8/12) trong noise; trong combo `pl+sp` -0.24% < `pl` một mình (-0.89%) => không cộng dồn, có thể làm giảm. Không khuyến nghị.
- samples_hi (`KAS_SAMPLES=100,50,3`): A -0.68% (7/12, CI sát 0); combo `pl+sp+sh` k=2 -0.89% [-1.45,-0.37] (10/12), tương đương `pl` một mình. samples_lo: trong noise. 
- Combo k=3 T=180 (chỉ seed 0, n=4 vì bị dừng sớm): `pl+sp` -0.68% (4/4), `pl+sp+sh` +0.59% (1/4): quá ít mẫu, không kết luận.
- k=3 @180 s và k=4 @240 s vs k=2 @120 s (cùng compute/kit), sequential: -1.2% (10/12) và -0.8% (9/12) width/kit; k=3 default xen kẽ (n=4, seed 0) -2.0% so với k=2 default (4/4). Hướng nhất quán (block lớn hơn có lợi ở budget dài), nhưng k=3/k=4 trong solver còn phụ thuộc scheduler nên chưa kiểm ở full solver.
- SIMD (nightly, build riêng): -0.57% [-1.16,+0.05] 8/12, trong noise; evals/s không so được do load. Không khuyến nghị (cần nightly).
- Binary mới vs cũ ở default: -0.05% (5/2/5): hành vi default không đổi.

### Chưa kiểm / cắt ngắn
- Bước full solver `kas --time 300` (8 set n+1) bị huỷ do giới hạn CPU 75% và nhường máy cho integration benchmark; env var knob đi qua `run_block -> SpBlockSpec::sparrow_config` nên kas dùng được, nhưng CHƯA chạy.
- combo k=3 chỉ n=4; chưa có kết quả block-level trên toàn dev50, chỉ 6 set; noise ~1%/run.

Pooled poles_lo interleaved (seeds 0-3, 24 cặp): mean -1.09%, CI95 [-1.68, -0.49], 17/24 hẹp hơn (tính bằng bootstrap trên log ratio).
