# KAS Gate 2 (M7 compose) + M8 scheduler, ACC-1 / ACC-2

Ngày: 2026-12-14. Mã: `kas/crates/kas-compose` (M7), `kas/crates/kas/src/{clock,sched,main}.rs` (M8), `kas/crates/kas-bench/src/bin/replay.rs`, tests `kas/crates/kas/tests/e2e.rs`.
Số liệu thô: `results/bench/kas_gate2/` (`replay_s2*`, `replay_rot*`, `acc2/summary.jsonl` + log từng set, `run_acc2.sh`).

## 1. GATE 2 / ACC-1 — `replay` (compose block H3e đã lưu)

| Cấu hình | Kết quả |
|---|---|
| Thư viện H3e S=2 (best-of-2-seed theo width, b1/b2, không rot) | **30/30 trùng n, tổng 600 kit** (ref `final_S2.jsonl` = 600) |
| Thư viện H3f `rot` (4 block × 2 hướng 0/180) | **30/30 trùng n, tổng 601** (ref `final_rot.jsonl` = 601) |
| Hợp lệ | 30/30 qua `finalize_layout`, **và** Python `nesting.validate` + node oracle (cả hai cấu hình: 30/30 valid) |
| Thời gian | compose (DP + assemble) <= 0.011 s/set; finalize <= 0.02 s |

Ghi chú: `seq` Rust khác Python (Python chọn theo `min(x_origin_last, seq)` của `h3.compose`, Rust chọn theo extent nhỏ nhất như `h3f.min_extent`); n bằng nhau, xmax Rust thường nhỏ hơn hoặc bằng. Offset/slide giữ nguyên ngữ nghĩa Python (quét 3 mm, bisect 14 lần, target 1.003, GAP 1.0).

## 2. M7/M8 đã làm

- `kas-compose`: `PolyGroup`, `slide_left`, `pair_offset`, `Lib` (cache offset, `min_extent` DP, `dp_compose`, `excess_for`, `assemble` trượt theo hợp mọi khối đã đặt), `compose_best` (nếu extent thực tế sau assemble > L thì lùi K, tối đa 3 lần).
- `kas` bin: ghi fallback ngay; `plan_jobs(threads)`: T>=8 -> 4 job x w=2 [(k2,s0),(k1,s0),(k2,s1),(k1,s1)], T 4–7 -> 2–3 job, T 2–3 -> 2 job w=1, T=1 -> tuần tự k1 40 % rồi k2 60 %; T>=16 -> tối đa 8 job. Mỗi job explore/compress = 50/50 của `job_frac x time` (mặc định 0.8 -> 80 s ở `--time 100`, đúng T80 của H3e). Coordinator nhận block qua channel, ghép thư viện (mỗi (k,seed) một block, cả rot180), DP+assemble mỗi >= 1.5 s khi có cải thiện, chỉ commit khi `finalize_layout` valid và n lớn hơn, ghi atomic. Dừng sớm khi n == UB. Deadline cứng của job (`time − reserve`, reserve 3 s), watchdog `hard + 1.5 s` (`exit(0)`, file luôn hợp lệ), `catch_unwind` quanh job và compose, job panic -> chạy lại với seed khác nếu còn >= 25 % thời gian, SIGTERM/SIGINT -> dừng mềm + compose cuối. Ngoài phạm vi (ub > 500, > 400 mảnh/kit, circle) -> giữ fallback.
- Flags: `--time --threads --seed --workers-per-job --job-frac --no-rot180 --verbose`.
- Test (`cargo test --release -p kas -- --test-threads 1`, 5/5 pass, 76 s): `deadline_hard` (--time 8, wall <= 8.6 s, 2 set), `kill_midway` (SIGKILL và SIGTERM ở 30/600/2500/4000 ms, file luôn parse + valid; SIGTERM thoát < 3 s), `panic_injection` (env `KAS_INJECT_PANIC=k1s0`, n >= 20 vẫn valid), `threads_sweep_valid` (1,2,3,5), `degenerate_inputs` (kit không vừa -> n=0, tam giác lớn, mảnh nhỏ UB 90000 -> giữ fallback).

## 3. ACC-2 — `kas --time 100`, mini_30, 1 instance/lần, seed 0 (1 lượt)

Máy: 8 lõi (6P+2E). Trước khi chạy, load ban đầu 11–15 do Track 1 (Q4); chờ đến khi load 1 phút < 4 (8:53). Trong lúc chạy, `ps` cho thấy chỉ `kas` (~650 % CPU) chiếm CPU đáng kể (Q4 không chạy); load ghi trong `summary.jsonl` (8–13) chủ yếu là chính 8 thread của kas. Coi như máy yên tĩnh nhưng có tiến trình nền thông thường (Discord, Zalo).

| Chỉ số | Kết quả | Ngưỡng |
|---|---|---|
| Tổng kit | **601** (H3e 600; H3f rot 601) | median >= 600, min >= 597 (chỉ có 1 lượt: 601) |
| Mean n/UB | **0.8502** (H3e 0.8471, H3f 0.8503) | — |
| So với H3e theo set | +1: set_000903, set_000925; −1: set_000037; còn lại bằng | — |
| Wall max / mean | **80.43 s** / 80.34 s (đo từ lúc fork) | <= 100 s |
| Invalid | **0/30** (Rust exact, Python exact, node oracle) | 0 |
| Thoát | rc = 0 cả 30 | — |

Bảng từng set (UB, n, H3e, H3f-rot) nằm trong `results/bench/kas_gate2/acc2/summary.jsonl` (cột `rust_validate.n`).

## 4. Chưa làm / rủi ro

- ACC-2 yêu cầu 3 seed (median/min); mới chạy 1 seed (0) do mỗi lượt 40 phút. Kiểm tra seed khác nên làm khi máy rảnh.
- Wall 80 s vì `job_frac = 0.8` (khớp T80 của H3e). Dùng đến ~94 s (`--job-frac 0.94`) có thể thêm vài kit nhưng chưa đo (thuộc ACC-3).
- Chưa làm: policy B (target/warm/rot cuối), early stop mức job, `oversubscribe` test, SIGTERM test chỉ kiểm file valid + thoát < 3 s. Kết quả sparrow không tất định (timing), n có thể ±1 giữa các lượt (set_000037 −1 so với H3e).
- `std::thread` job không bị ép dừng nếu sparrow treo; watchdog `exit(0)` xử lý nhưng thoát có thể trễ ~0.5 s (thấy ở ca UB=90000 đã bị chặn bằng guard ub > 500).
- Trên macOS `available_parallelism` = 8 gồm 2 E-core; chưa đo sweep `--threads` về chất lượng (chỉ kiểm valid/deadline).
