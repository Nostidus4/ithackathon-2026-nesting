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

## 2026-12-22 — V3-D1 homogeneous type strips (issue #6): KILL
- 10 set dev50, 122 type, blk k=1 20 s 2 workers (2 seed cho type >=8% share) vs mixed k=2 40 s: rho_homog median 0.796 vs rho_mix 0.836 (Δ -0.039, 10/10 set âm). Quy tắc GO >= +0.04 / KILL <= +0.015 => KILL. Chi tiết research/exp_V3_D1_type_strips.md.

## 2026-12-22 — V3-D2 chi phí mảnh nhỏ (issue #8, big-only k=2 probe, 10 set dev50, 40 s, 2 seed)
- cost_small median 1%/3%/8% = +0.018/+0.069/+0.182 (share 0.032/0.105/0.204): mảnh nhỏ đi nhờ ~1/3. Hole-fill greedy (1 mm gap): implied/w_full median 0.990 (1%), 0.997 (3%) => KILL (ngưỡng GO 0.98). Chi tiết: research/exp_V3_D2_small_piece_cost.md.

## 2026-12-22 — V3-D2b chèn mảnh nhỏ bằng sparrow_lns (issue #8, 10 set dev50, k=2, ngưỡng 3%, 2 seed)
- A (big pinned, strip minimise 30 s) / B (tất cả movable, 30 s) vs joint-from-scratch 70 s (cân bằng compute, blk batch --t 70): median w_A/w_joint 0.9998, w_B/w_joint 1.0033, min(A,B)/joint 0.992 (thiên lệch chọn-min; nhiễu seed ~1%). s* của A median +9.95%. 40/40 layout hợp lệ (shapely >= 1.0 mm). Không GO. Patch explore.rs (disrupt khi mọi mảnh lớn pinned) ở bản sao scratch. Chi tiết: research/exp_V3_D2_small_piece_cost.md (mục D2b).

## 2026-12-22 — V3-D5 bộ giải ngoài (PackingSolver) vs kas ở khâu nén khối (issue #9)
- k=2, 6 bộ dev50, 60 s, 2 luồng, hợp lệ shapely 100%. PackingSolver LS-DT (tắt tree search, 2 workers): rộng PS/kas = 0.993 (seed 0), 0.998 (seed 1), 1.009 (4 góc); nhiễu seed của kas lên tới 3.7% nên hòa. PS 15 s ngang kas 60 s trên 4/6 bộ (1 seed). Toàn tấm k=n+1 100 s: PS không ra lời giải (3/3). Dunnock không chạy (chặn cài đặt). Chi tiết: research/exp_V3_D5_external_solvers.md.

## V3-D7 type-column composer (2026-12-22)
Iter0 (cột full-height lattice D6 + dải blk): dài hơn 6000 mm 5-17% tại n_base trên 10 set (mật độ vùng 0.66-0.77). Trần band layout (LP column generation): mean 0.8729 vs base 0.8208; dừng trước khi dựng layout đầy đủ. Chi tiết: research/exp_V3_D7_type_columns.md, code experiments/v3_d7/.
V3-D7 tiếp: layout band thật từ LP: dài/6000 = 1.05-1.25 ở n_base (10 set), phần band dài hơn LP 19-33% do đầu/cuối band (~|a| mỗi band mỗi section); single-type section mật độ TB 0.649 (2/60 loại >= 0.88); hybrid (595, 621) hoà/thua kit đủ. Portfolio = baseline (0.8208, 0/10/0).

## 2026-12-22 — V3-D7c: audit lattice đôi hữu hạn (issue #19)
- D6 mật độ inf đúng (2A/cell trùng; cửa sổ 48000^2 -> -1.3%; min dist 1.004 mm đa giác gốc). Finite 6000x1500 một loại: 0.845 trung bình (62 loại), 3000x1500 0.805, 1500x1500 0.730 (D7 báo 0.649 do bandlay). Trần vùng: chỉ 595 t1, 621 t0 thắng 0.836; không set nào thêm 1 kit. Verdict: tổn thất biên có thật, không layout thật. Xem research/exp_V3_D7c_lattice_audit.md.

## 2026-12-22 — V3-D6 lattice / double-lattice density (exact, no sparrow)
- 110/122 loại của 10 set D1; khe 1 mm chính xác, kiểm chứng 40 vá lattice + 12 layout strip bằng mảnh gốc (min dist 1.002 mm, 52/52 hợp lệ). Trung vị theo set: rho_mix 0.836, sparrow-homog 0.796, lattice vô hạn (single/double tốt nhất) 0.926 (+0.090), strip Wd=600 0.662 (-0.174), Wd=6000 0.821 (-0.015). Quyết định: KILL type-column composer thuần lattice (tổn thất biên vô hạn->hữu hạn 0.06-0.17, mảnh lớn 0.10-0.28); trần vô hạn cao nên thử lattice lõi + lấp biên/warm start (H, chưa chạy). Doc: research/exp_V3_D6_lattice.md, issue #11.

## 2026-12-22 — V3-D3 wall cost + periodic kill test (issue #7)
- Step A (8 set dev50, blk k=1/2/4, T=30/60/120 s, 2 seed): median b 5.5 mm, median gain_periodic -0.1% (set rộng ~0, set hẹp UB>=36 3-5% nhưng nhiễu; k=4 xấu hơn k=2 ở 6/8 set).
- Step B (P1 kill test, 16 set-k, equal compute, máy tải 9-20): median P/w early 1.0063, warm 1.0012 (ngưỡng GO 0.985) -> KILL. Chi tiết: research/exp_V3_D3_periodic.md; data results/bench/v3_d3/.

## V3-D3b: k lớn (8,12) cho set kit nhỏ (issue #16)
4 set (196, 801, 295, 400), seed 0, eq-compute và eq-wall 240 s. Median width/kit vs k=2 ở eq-wall: k4 0.997, k8 0.998, k12 1.008; không đạt ngưỡng -2%. Kết luận: không đổi kmax. Chi tiết: research/exp_V3_D3b_large_k.md.

## V3-D10 (2026-12-22): wall-fitted column patterns + composer
346 loại pattern cột (rho median 0.856, big types >=15% share ~0.83); composer thật trên 9 set dev50: n_new < n_base trên 9/9 (-1..-4), hợp lệ 2 validator; control blk thuần = baseline hoặc -1. Mất chính: lượng tử hóa cột cuối (~10% chiều dài). Chi tiết `research/exp_V3_D10_wall_fitted.md`, issue #23.

## 2026-12-22 — V3-D13 threshold-targeted 300 s schedule: KILL
- `--schedule target300` (phase A 40 %, then 30 s rounds warm-squeezing the cheapest n+1 plan, re-planned each round), 8 smallest-excess dev-50 sets, 300 s, seed 0, load 12-20: 0 gains / 1 loss (set_000583 9 -> 8) / 7 ties vs default; excess squeezed 24 -> 9 mm, 64 -> 11 mm but never crossed; 0 invalid. See research/exp_V3_D13_target_schedule.md.

## 2026-12-22 — V3-D15 final per-piece compaction (issue #32, branch algo/v3-d15-final-compact)
- Offline on 50 dev-50 baseline layouts, used-length reduction mm (mean/median/max): x-push 14.6/14.1/37, full greedy (y shifts + rotations) 21.2/19.3/51, LP compaction (clarabel, convex parts, translation only) 54.6/47.6/126; all valid. Stage 2 (--time 100, 2 threads, 16 sets, paired): 16 ties, 0 kits gained (n+1 excess 69-274 mm at 2 threads). On 6 real n+1 plans LP gains 19-62 mm vs excess 78-119: 0 rescued; SLP with rotation broken (exact check rejects). KILL at this operating point; LP is the useful part, needs an 8-thread paired run. research/exp_V3_D15_final_compact.md

## 2026-12-22 — V3-D12 loss anatomy of worst dev-50 sets (issue #27)
- W10 (util/convexity outliers): not shape-driven; small n (11.7 vs 20.8), wide kits, flat type mix; density in block 0.792 vs 0.836, tail 2.0% vs 0.3%. blk convergence 60/240/900 s: only set_000583 keeps dropping (684->650 mm/kit, DP n+1 reachable at 240 s, 5984 mm); others near flat, n+1 needs 6007-6097 mm. kas --time 300 --threads 2 vs 100: no change in n (4 sets, valid); rotation restriction no effect. Doc: research/exp_V3_D12_worst_sets.md; code experiments/v3_d12/.

## 2026-12-22 — V3-D18: active row/column-building constructive layout for large pieces (Sonnet, issue #33)
- Python (shapely + numpy ray-cast bottom-left, pocket-waste score, tilt/180/lift candidates, lying roofs). Stage 1 large-only (types >= 5%) vs GLS at 60 s: rows density >= GLS on 0/8 sets at N=2 and 0/8 at N=4 (rows 7-35% wider, median about 1.15); GATE 1 failed. Stage 2 (panel set >= 300 mm in columns + greedy hole insertion, N=2): width/kit 8.5-38% above default blk (mean +18.8%, 0/8 within 1%); `blk warm` polish from that start: mean ratio 1.006 (ef 0) / 0.997 (ef 0.5), structure survives but final width = GLS plateau (445: 0.95/0.97 over 2 seeds, rest noise). Stage 3 not run. Write-up research/exp_V3_D18_row_builder.md.

## V3-D9 engine settings at long budgets (interim, 2026-12-22)
Block level, 6 dev50 sets x seeds 0,1, k=2, T=120 s, 2 workers. explore-frac 0.2/0.35: within noise; 0.7: about -0.5% width (CI excludes 0 but small, load-confounded); k=4 @240 s vs k=2 @120 s: see research/exp_V3_D9_engine_flags.md. Issue #15.

## V3-D9 final (2026-12-23)
poles_lo (KAS_POLES=32:0,8:0.8,4:0.9) replicates interleaved: pooled 24 pairs -1.09% width/kit [-1.68,-0.49], 17/24. simpl003 and samples_hi do not add on top; very-low poles no better; explore-frac, SIMD within noise; k=3@180 / k=4@240 about -1% per kit vs k=2@120 (sequential, load-confounded). Full-solver step not run (CPU cap). See research/exp_V3_D9_engine_flags.md.
- V3-D17 search mods (knobs, PR #41, issue #31): KAS_ROTBIAS=8 -> width ratio 0.988 (k2 T60, 15/18) and 0.991 (k3 T180, 9/12); pose clone 0.994, contact-guided sampling 0.996, void-guided 1.008 (halves evals/s), jam/adapt/size-weights worse; see research/exp_V3_D17_search_mods.md

## 2026-12-22 — V3-D8: lattice seed / rigid pairs / columns / small clusters (Sonnet, issue #18, PR #26)
- 8 set dev50, k=2 (60 s) / k=4 (120 s), 2 worker, 2 seed, ghép cặp với default cùng T. median tỉ lệ rộng: E2 seed cặp lattice 1.0037 (CI 0.998..1.013), E3 cặp cứng th3 hull 1.0105 / th8 0.9958 / th3 mrr 1.0207, E4 cột cứng D10 1.0323 (chỉ 1 cột/khối, 6 cặp), E5a cụm nhỏ <3% 1.0164 / <8% 1.0395, E5b 1.0340. Tất cả KILL; layout mở rộng 0 vi phạm. E1: warm start lattice == cold (mật độ median 0.774 vs 0.769; start lattice trong dải 1500 chỉ 0.48-0.61). Doc: research/exp_V3_D8_lattice_seed.md; code experiments/v3_d8/.

## 2026-12-22 — V3-D16: orientation chiều theo loại cho mảnh lớn (Sonnet, issue #39)
- 8 set, k=2 T60 / k=3 T120, 2 seed, 32 cặp so với default (tất cả free). Median tỉ lệ rộng: S3 trục song song {0,90,180,270} 0.987 (26/5/1 W/T/L, CI 0.983..0.991), S1 dựng đứng 0.993, S6 3 hàng dựng + nằm 0.995; screen 4 set: S5 0.998, S2 1.016, S7 1.012, S4 height-fit tilt 1.064 (KILL). Hai giai đoạn S3 42 s + free warm 18 s: 0.982 vs default (16 cặp k=2), chỉ hơn S3 hằng 0.4% (không có ý nghĩa). Cờ: `blk batch --rot-map FILE`. Chưa thử ở 300 s.
