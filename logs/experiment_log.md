# Experiment Log
| ID | Ngày | Mục đích | Lệnh / cấu hình | Seed | Kết quả | Ghi chú |
|---|---|---|---|---|---|---|
| E001 | 2026-12-13 | Thống kê dataset | `.venv/bin/python experiments/dataset_analysis/analyze_dataset.py` | 42 | UB_area 6/21/44; 0 polygon invalid | Opus đã kiểm lại độc lập set area/UB/convexity |
| E002 | 2026-12-13 | Probe checker demo bằng node | `node experiments/checker_probe/probe.js` | – | ngưỡng khe 0.999999; biên ±1e-6; flip bị từ chối | Worker gốc không chỉnh sửa |

## 2026-12-14 09:40 — Cổng 2 + ACC-2 (Opus xác minh)
- Cổng 2 (replay khối H3e bằng Rust DP): 600/600 (S2), 601/601 (rot180), 30/30 khớp n với Python [agent T2c].
- ACC-2 `kas --time 100` mini_30 seed 0: tổng 601 bộ, n/UB 0.8502 (H3e 0.8471); wall max 80.43 s.
  Opus tự kiểm: Python exact validator 30/30 hợp lệ, tổng n=601; node oracle 0 invalid. `cargo test --release --offline --workspace` pass toàn bộ (gồm e2e 5/5).
- ⇒ Qua kill criterion 15/12: đường chính thức = Rust `kas`.
- Hạn chế: 1 seed; mảnh tròn hiện chỉ có nghiệm shelf (guard); chưa dùng 20 s cuối ngân sách.
- Q4 (T1): thư viện +k3+k4+hier+rot180 offline 606 bộ, 0.8545, 30/30 qua 2 checker sau repair — tốn thêm 25–75% compute, chưa so cùng ngân sách.

## 2026-12-14 14:00 — M9, phân tích nguồn mất, P1, benchmark tròn (Opus xác minh)
- Loss anatomy (research/10): density loss 17.6 pt = nội khối 12.0 + seam 2.6 + mép 1.5 + kerf 1.35; elasticity DP: khối hẹp 1% ⇒ 0.859, 2% ⇒ 0.867 (Opus kiểm file elasticity.txt).
- M9 mini_30 100 s: new (k1,k2,k3,k4 + tail) s0/s1 = 602/604 (0.8521 TB) vs base 599/602 (0.8486). Opus: Python exact + oracle 0 invalid trên new s0, s1 và q0 18/18. cargo test workspace pass (e2e 7/7). Gain +2.5 bộ trong nhiễu seed ⇒ cần dev/eval-200.
- Tail phase B: chỉ kích hoạt 2/60 lần (+1 bộ).
- Tròn: proxy 48-gon, q0 tròn 14/7/8/4 vs shelf 5/3/3/2.
- P1 periodic block (8 set, máy rảnh, 60 s): P/w60 trung vị ≈ 1.002 (0.998–1.004) ⇒ KILL (ngưỡng go ≤ 0.985). 1 set +1 bộ (070). Âm tính, khớp H3d.
- Benchmark tròn data/synthetic_circles (20 set) + bounds sẵn sàng, chưa chạy.

## 2026-12-14 15:40 — S race âm tính; benchmark tròn; bắt đầu dev-200
- S (seed racing): Spearman width@t0 vs @80s: k1 0.08/0.31/0.56/0.62 (10/15/20/30 s), k2 0.29/0.36/0.46/0.73; equal-compute gain ≤ 0.2% width ⇒ STOP (research/exp_S_race.md). Opus kiểm analysis_T80.txt.
- Circles m9_t100: 20/20 valid cả 2 checker, wall ≤ 97.1 s; n/UB 0.78–0.89; kas > hex ref trên 6/6 set toàn tròn.
- 15:40 khởi chạy dev-200 paired (new vs base, seed 0, 100 s, binary đóng băng 81c0773): results/bench/dev200/s0.

## 2026-12-14 20:xx — "kas thoát trễ" = máy Mac ngủ (Opus xác minh pmset)
- 3 lượt dev-200 có wall ngoài 102/435/663 s (212 base, 400 base, 402 new) trùng Idle Sleep 17:34:36 (23 s), 19:19:16 (355 s) + Maintenance Sleep 19:25:21 (567 s). Instant (mach_absolute_time) đứng yên khi ngủ ⇒ log kas wall=80 s là đúng.
- Fix phòng vệ: watchdog thêm kiểm tra SystemTime → process::exit(0) tại start+time+1.5 s (sched.rs). e2e exit_time_within_budget thêm, CHƯA chạy.
- Đã bật `caffeinate -dims -t 172800` (48 h). Wall của 3 lượt trên phải dùng wall= trong log.
- Hồ sơ: bỏ cáo buộc "lỗi nghiêm trọng" — n các lượt này hợp lệ.

## 2026-12-15 01:55 — dev-200 paired kết thúc (Opus kiểm tổng)
- 200 set, --time 100, seed 0: new Σn 3797 (n/UB 0.8438) vs base 3793 (0.8436); W/T/L 12/180/8; 0 invalid / 400 lượt (Opus đếm lại từ summary.jsonl).
- Phân tích (research/exp_dev200_analysis.md): diff +0.0002, CI95 [-0.0021,+0.0024], sign p=0.50 ⇒ KHÔNG khác biệt có ý nghĩa. Portfolio max(new,base) 0.8460. 37 set cần ≤60 mm cho n+1; trung vị 143 mm.
- Số chính thức cho hồ sơ: n/UB ≈ 0.844 trên dev-200 (kas mặc định).
- 01:5x: compare/go.sh đã bắt đầu E-B (T=10 trước).

## 2026-12-16 03:10 — eval-200 (held-out) xong (Opus xác minh)
- 200 instance từ eval 800 (seed lấy mẫu 20261214), kas mặc định, --time 100, seed 0: n/UB 0.8422 (CI95 [0.838, 0.846]), Σn 3680, 0 invalid (Python exact + node oracle), wall max (log) 97.13 s. dev-200 0.8438 ⇒ không có dấu hiệu overfit.
- RAM đỉnh (passive RSS, 9 534 mẫu) 111 056 KB ≈ 108 MB.
- E-A 113 instance: kas 0.8398 vs sparrow 0.7801, 87/25/1.

## 2026-12-16 04:50 — Canh sợi {0°,180°} (Opus chạy analyze.py)
- mini_30, 100 s, 8 luồng: kas 583 (0.8271) vs sparrow 566 (0.8037) 13/16/1 (−2.9% vải/bộ); NFP-BLF R2 532 (−8.7%), module tiling R2 30 s 537 (−7.9%). Chi phí canh sợi cho kas −3.0% bộ (17/13/0). sparrow tốt lên với {0,180} (555→566). 0 invalid; góc lệch ≤ 5e-8 rad (kas).

## 2026-12-16 13:10 — C2 âm tính; replay thật (Opus xác minh)
- C2 (phase A 60%, window 2%, seeded tail): 63 near-miss: 1289 vs 1288, 1/62/0; targeted 49/63, chuyển 1. Control 20: 2/16/2. 0 invalid (3 checker). ⇒ trần là chất lượng nén khối.
- Replay set_000278 (--snapshots): 0.01 s n=4, 0.12 s 16, 1.65 s 18, 57.1 s 19; output valid.

## 2026-12-16 14:30 — Tập góc xoay (Opus xác minh)
- 10 mini_30, 100 s: free 238; r4 233 (0/5); r8 232 (0/6); r16 231 (0/7); {0,180} 230 (0/7). Không lỗi code. Xoay liên tục tốt nhất; mất ~3% khi canh sợi là chi phí hình học. Giữ mặc định.
- Tất cả thí nghiệm đã chạy xong; số liệu chốt.

## 2026-12-16 21:10 — WP1 chuẩn bị (Sonnet)
- Kiểm run_cfg.sh + binary (sha 715a2c49 khớp); t100_s0 tái dùng kas_m9/mini_new_s0 (602 kit, 0.8510; cùng mã nguồn m9, không sửa .rs giữa 14/12 11:20 và 15/12 21:29). Hàng đợi `experiments/quality/wp1_queue.sh` đã nohup, chờ fresh150 ALLDONE + fresh150_result.json; chưa có số liệu mới. Doc: research/exp_WP1_compute_seed.md.

## 2026-12-16 21:30 — fresh150 (third held-out set) — kas + frozen AI forecaster
- kas (frozen binary results/bench/compare/bin/kas, --time 100, 8 threads, seed 0) on 150 never-run eval instances (results/dataset_analysis/fresh150.json, seed 20261216): mean n/UB 0.8451 (bootstrap 95% CI [0.8408, 0.8494]), Σn 2969, 0 invalid (rust validate), demo checker (node oracle, src/nesting/oracle.py) 150/150 valid, max wall 97.42 s (summary) / 97.12 s (solver log).
- Frozen AI model v2 (sha e4491ef2…), one-shot eval (results/bench/ai_forecast/fresh150_eval.log): two-stage exact 82.0% [76.0, 88.0]; features-only 74.7%; const 66.0%; raw n_5s 36.0%; gating 56.7% @ 90.6%, 76.0% @ 88.6%; conformal α=5% 96.0% no-shortfall, +0.99% over-buy.

## 2026-12-16 — DP ablation offline (Sonnet)
- mini_30, thư viện khối lưu sẵn (Q4 +all_rot, 14 mục/instance), 1 luồng, không chạy solver: Σn naive 1-kit 581, naive best-block 597, alt rot180 599, greedy 595, DP 606 (khớp q4/dp.json 30/30). DP hơn naive +9 kit (W/T/L 8/22/0, ΔUB-ratio +0.0091 CI [+0.0038,+0.0151]); phần lớn lợi thế đến từ khối nén k>=2 và chọn khối, không phải DP. Doc: research/exp_DP_ablation.md; code experiments/dp_ablation/.

## 2026-12-17 — fresh150 kas seed 1 (frozen bin, --time 100, AC power)
- n/UB 0.8445 [0.840, 0.849], Σn 2967 (seed 0: 0.8451, 2969); per-instance Δn: −1×9, 0×134, +1×7; Δ n/UB −0.0006 [−0.003, +0.002]; 0 invalid; max wall 97.39 s. Best-of-2 0.8470 (Σn 2976).
- ESICUP bench3 (T=80, 2 workers, 4 seeds, no gap): ours vs upstream sparrow Δρ −0.08 pp [−0.20, +0.04], W/T/L 3/4/5 (sparrow part rerun 17/12 on battery).

## 2026-12-22 — V3-D8: lattice seed / rigid pairs / columns / small clusters (Sonnet, issue #18, PR #26)
- 8 set dev50, k=2 (60 s) / k=4 (120 s), 2 worker, 2 seed, ghép cặp với default cùng T. median tỉ lệ rộng: E2 seed cặp lattice 1.0037 (CI 0.998..1.013), E3 cặp cứng th3 hull 1.0105 / th8 0.9958 / th3 mrr 1.0207, E4 cột cứng D10 1.0323 (chỉ 1 cột/khối, 6 cặp), E5a cụm nhỏ <3% 1.0164 / <8% 1.0395, E5b 1.0340. Tất cả KILL; layout mở rộng 0 vi phạm. E1: warm start lattice == cold (mật độ median 0.774 vs 0.769; start lattice trong dải 1500 chỉ 0.48-0.61). Doc: research/exp_V3_D8_lattice_seed.md; code experiments/v3_d8/.

## 2026-12-22 — V3-D18: active row/column-building constructive layout for large pieces (Sonnet, issue #33)
- Python (shapely + numpy ray-cast bottom-left, pocket-waste score, tilt/180/lift candidates, lying roofs). Stage 1 large-only (types >= 5%) vs GLS at 60 s: rows density >= GLS on 0/8 sets at N=2 and 0/8 at N=4 (rows 7-35% wider, median about 1.15); GATE 1 failed. Stage 2 (panel set >= 300 mm in columns + greedy hole insertion, N=2): width/kit 8.5-38% above default blk (mean +18.8%, 0/8 within 1%); `blk warm` polish from that start: mean ratio 1.006 (ef 0) / 0.997 (ef 0.5), structure survives but final width = GLS plateau (445: 0.95/0.97 over 2 seeds, rest noise). Stage 3 not run. Write-up research/exp_V3_D18_row_builder.md.
