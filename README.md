# IT Hackathon 2026 — Xếp mảnh vải (2D irregular nesting) bằng KAS

Repo nghiên cứu + lời giải của nhóm cho IT Hackathon 2026 (Khoa CNTT, Trường ĐH Quốc tế – ĐHQG-HCM).
Solver nộp bài là binary Rust **`kas`** (thư mục `kas/`); phần Python/Node là harness kiểm chứng, thí nghiệm và dashboard.

## 1. Bài toán và ý tưởng

**Bài toán.** Trên tấm vải 6000 × 1500 mm, đặt tối đa số **bộ (kit)** hoàn chỉnh gồm nhiều loại mảnh đa giác (có thể
có hình tròn ở bộ ẩn), xoay tự do, không lật, khe hở giữa hai mảnh ≥ 1 mm, 120 s mỗi instance. Chỉ số chính là
**n / UB**, UB = ⌊L·W / A_bộ⌋ (cận theo diện tích). Nghiệm sai (chồng lấn, lệch số lượng, ...) bị tính n = 0.

**Ý tưởng KAS (Kit-Aware Sparrow).** Thay vì xếp từng mảnh rời, KAS (1) dùng solver strip-packing **sparrow** để nén
một **khối k bộ** (k = 1…4) thành một khối hẹp, đóng gói chặt; (2) lặp khối đó và ghép các khối khác kích thước
bằng **quy hoạch động (DP)** theo chiều dài vải, cộng một bước xử lý phần đuôi (tail) để vớt thêm bộ; (3) mọi nghiệm
đi qua validator chính xác trong Rust (an toàn: nếu lỗi thì fallback). Chi tiết: `research/08_proposed_method.md`,
`research/exp_kas_gate2.md`, `research/exp_kas_m9.md`.

**Kết quả đã kiểm chứng** (số lấy từ `logs/experiment_log.md`, `research/exp_dev200_analysis.md`, `research/exp_kas_m9.md`):

| Thí nghiệm | Kết quả |
|---|---|
| dev-200 (200 instance, `--time 100`, seed 0), cấu hình mặc định (M9) | Σn = 3797, **n/UB = 0.8438** (Σ UB = 4485); **0 không hợp lệ / 400 lượt** chạy (new + base); wall tối đa **97.1 s** |
| mini_30, 100 s, M9 (2 seed) | 602 / 604 bộ, n/UB ≈ 0.8521 (trung bình 2 lượt) |
| q0 (18 instance tổng hợp), circles (20 instance có hình tròn) | 18/18 và 20/20 hợp lệ trên cả 3 checker; wall ≤ 97.5 s |

So sánh cùng điều kiện với sparrow (mini_30, cùng máy Apple M1 Pro, cùng 8 luồng, seed 0; bảng trong
`docs/proposal/btc_build/content_b.js`, mục B3.3):

| T | kas n/UB | sparrow n/UB | Chênh [CI 95%] | kas thắng/hòa/thua |
|---|---|---|---|---|
| 10 s | 0.8361 | 0.7377 | +0.0984 [+0.090, +0.107] | 30/0/0 |
| 30 s | 0.8434 | 0.7749 | +0.0685 [+0.055, +0.082] | 26/4/0 |
| 60 s | 0.8490 | 0.7958 | +0.0532 [+0.039, +0.069] | 23/7/0 |
| 100 s | 0.8490 | 0.7827 | +0.0664 [+0.044, +0.093] | 24/6/0 |

Lưu ý trung thực: n/UB đo theo cận diện tích nên không bao giờ tới 1; sparrow chạy theo giao thức do nhóm thiết kế
(≤ 3 lượt chia ngân sách); số liệu dev-200/mini_30 là số phát triển, eval-200 chỉ dùng xác nhận cuối.

## 2. Cấu trúc thư mục

| Path | Nội dung |
|---|---|
| `kas/` | **Cargo workspace Rust** của solver (xem `kas/README.md`) |
| `kas/crates/kas-core` | Model hình học, I/O JSON, validator chính xác (an toàn) |
| `kas/crates/kas-blocks` | Tìm khối k bộ (gọi sparrow) |
| `kas/crates/kas-compose` | Ghép khối bằng DP, tail step |
| `kas/crates/kas` | Binary `kas` (CLI, scheduler, đồng hồ, e2e test) |
| `kas/crates/sparrow` | Bản fork thư viện sparrow 0.3.0 (MIT), xem `PATCHES.md` |
| `kas/crates/kas-bench` | Công cụ phụ: `validate-batch`, `safety-batch`, `replay` |
| `kas/scripts/` | Cổng kiểm tra: `check.sh`, parity Python↔Rust, `check_safety.py` |
| `src/nesting/` | Package Python: `instance.py`, `solution.py`, `validate.py` (validator chính xác theo spec), `oracle.py` (chạy worker checker demo bằng node), `oracle_repair.py`, `geometry.py`, `viz.py` |
| `baselines/` | Các baseline tự cài (NFP-BLF, module tiling, overlap-min, hybrid H1/H2, shelf) |
| `experiments/` | Script thí nghiệm theo chủ đề (`harness/`, `dev200/`, `compare/`, `overnight/`, `analysis/`, `circles/`, `h3*`, `lns/`, `dashboard/`, ...) |
| `results/` | `bench/` (kết quả thô JSONL/CSV; nghiệm từng instance phần lớn bị `.gitignore`, tái sinh được), `dataset_analysis/` (thống kê, `split.json`: mini_30 / dev / eval) |
| `research/` | Ghi chú nghiên cứu (mục 6) |
| `logs/` | `research_log`, `decision_log`, `experiment_log`, `ai_usage`, `third_party` |
| `web-react/` | Dashboard React/Vite (Compare, layout viewer, replay) |
| `web/` | Dashboard tĩnh bản cũ |
| `docs/proposal/` | Thuyết minh (bản BTC: `ThuyetMinh_ITHackathon2026_BTC.docx/.pdf`) và mã dựng trong `btc_build/` |
| `docs/competition/` | Đề thi, thể lệ, checklist (bản trích) |
| `tests/` | pytest: validator đối chiếu checker, offset, oracle repair, bench |
| `data/` | `official_repo/` (1000 instance train chính thức, **không phân phối lại**), `synthetic_q0/` (18 bộ tổng hợp), `synthetic_circles/` (20 bộ tròn, có `generate.py`) |

## 3. Cài đặt và chạy

**Rust.** `kas/rust-toolchain.toml` dùng kênh `stable` (không dùng nightly). Build offline (đã vendor/cached crates):

```bash
cd kas && cargo build --release --offline        # binary: kas/target/release/kas
```

**Chạy solver** (cờ đọc từ `kas/crates/kas/src/main.rs`):

```bash
kas --input X.json --output Y.json --time 100 [--threads N] [--seed S]
kas validate --instance X.json --output Y.json --json     # validator chính xác của Rust
```

`--time` mặc định 110 (giây, tổng ngân sách), `--threads 0` = tự chọn, `--seed` mặc định 0. Cờ ablation:
`--no-k34` (bỏ khối 3–4 bộ), `--no-tail`, `--no-rot180`, `--verbose`. (`--no-k34 --no-tail` = cấu hình "base".)

**Python.**
```bash
python3 -m venv .venv && .venv/bin/pip install numpy "shapely>=2" pandas matplotlib scipy pyclipper psutil pytest
git clone https://github.com/miqua2308/ITHackathon.git data/official_repo     # dữ liệu train chính thức
PYTHONPATH=src .venv/bin/python -m pytest tests -q
```

**Kiểm nghiệm một nghiệm bằng Python** (validator chính xác; cần `PYTHONPATH=src`):
```python
import json
from nesting.instance import load_instance
from nesting.validate import validate
inst = load_instance("X.json"); out = json.load(open("Y.json"))
print(validate(inst, out))            # dict có valid, n, lỗi (nếu có)
```
**Oracle node** (worker gốc của checker demo; cần node và bundle checker đặt tại `docs/competition/checker_site/`,
bundle này không phân phối lại): `from nesting.oracle import oracle_check; oracle_check(inst, out)`. Cầu nối là
`experiments/harness/node_oracle.js`. `tests/` và `kas/scripts/check.sh --parity` dùng cả hai.

**Dashboard** (`web-react/`): sinh dữ liệu rồi build:
```bash
PYTHONPATH=src .venv/bin/python experiments/dashboard/build_data_v2.py      # ghi web-react/public/data/**
cd web-react && npm install && npm run dev        # hoặc: npm run build (tsc + vite) ; npm run preview
```

## 4. Tái lập kết quả

Cần `data/official_repo/` và binary `kas` đã build. Đường dẫn trong script là tuyệt đối (`/Users/mac/Documents/ITHackathon`);
sửa biến `R=` nếu đặt repo ở chỗ khác.

| Bảng / hình | Script | Dữ liệu |
|---|---|---|
| dev-200, kas new vs base | `experiments/overnight/run_dev200.sh OUTDIR [seed]` rồi `experiments/dev200/analyze.py`, `analyze2.py`, `analyze3.py` | `results/bench/dev200/s0/summary.jsonl`; phân tích: `research/exp_dev200_analysis.md`; split: `results/dataset_analysis/split.json` |
| eval-200 (xác nhận cuối) | `experiments/overnight/run_eval200.sh` | `results/dataset_analysis/eval200.json` |
| So sánh cùng ngân sách kas vs sparrow | `experiments/compare/go.sh` (gọi `runner.py plan/run`, `postcheck.py`) rồi `analyze.py` | `results/bench/compare/{runs,postcheck}.jsonl`, `fig_time_sweep.png` |
| Loss anatomy (phân rã phần vải thừa) | `experiments/analysis/loss_anatomy*.py` (`_agg`, `_pairs`, `_elasticity`) | `research/10_loss_anatomy_and_next_ideas.md` |
| Circles | `experiments/circles/run.py --tag t100 --time 100`, cận: `bounds.py` | `data/synthetic_circles/`, `results/bench/circles/` |
| M9 (mini_30, q0) | `kas-bench`, `experiments/m9/eqcompute.py` | `results/bench/kas_m9/`, `research/exp_kas_m9.md` |
| Phân tích dataset | `experiments/dataset_analysis/analyze_dataset.py` | `results/dataset_analysis/`, `research/02_dataset_analysis.md` |
| Baseline tự cài trên mini_30 | `experiments/harness/bench.py --solver module_tiling.solver:solve --split mini_30 --time 120 --out results/bench/run.csv` | `results/bench/*.csv` |
| Thuyết minh BTC (docx/pdf) | `docs/proposal/btc_build/build.sh` (cần node, python3, zip, soffice) | `btc_build/content_b.js` + số liệu `results/` |

## 5. Mã nguồn bên thứ ba, giấy phép, dữ liệu, AI

- **sparrow** (Gardeyn, Vanden Berghe, Wauters; **MIT**, © 2025 Jeroen Gardeyn, KU Leuven): được fork vào
  `kas/crates/sparrow/` (giữ `LICENSE`; mọi chỗ sửa ghi trong `PATCHES.md`, đánh dấu `// KAS:` trong code).
  Bản gốc dùng làm mốc so sánh ở `external/` (không commit).
- **jagua-rs 2.0.0** (**MPL-2.0**): dependency của sparrow và `kas-blocks`, dùng nguyên bản từ registry, không sửa.
- Thư viện Python (numpy, shapely, pandas, matplotlib, scipy, pyclipper, pytest, psutil) và các license: `logs/third_party.md`.
- **Checker demo của BTC** (worker JS) chỉ chạy cục bộ làm oracle, không phân phối lại; `docs/competition/checker_site/`
  bị `.gitignore`. Chưa có xác nhận bằng văn bản về quyền dùng, đã ghi trong `logs/third_party.md`.
- **Dữ liệu**: 1000 instance train chính thức nằm ở `data/official_repo/` (`.gitignore`, không đưa vào repo; clone từ
  nguồn của BTC). Bộ tổng hợp `synthetic_q0/` và `synthetic_circles/` do nhóm sinh (có `generate.py`) và có trong repo.
- **Sử dụng AI**: toàn bộ công cụ, model, phạm vi được khai trong `logs/ai_usage.md` (Claude Code: Opus điều phối/review,
  Sonnet/Haiku subagent triển khai/tìm kiếm). Thảo luận về vai trò của AI trong giải pháp: `research/12_ai_positioning.md`.

## 6. Chỉ mục ghi chú nghiên cứu (`research/`)

| File | Nội dung |
|---|---|
| `01_problem_analysis` | Phân tích đề, thể lệ, tiêu chí chấm |
| `02_dataset_analysis` | Thống kê 1000 instance train |
| `03_checker_analysis` | Phân tích checker chính thức (FACT vs INFER) |
| `04a_lit_constructive`, `04b_lit_sota` (+ `references_{a,b,c}.bib`) | Khảo sát tài liệu: constructive/metaheuristic và SOTA overlap-minimisation |
| `06_algorithm_comparison` | So sánh các thuật toán giữa kỳ, chẩn đoán hạn chế |
| `07_why_coverage_and_final_method` | Vì sao độ phủ thấp và lập luận cho phương pháp cuối |
| `08_proposed_method` | Thiết kế KAS và solver Rust |
| `09_master_plan`, `09a_plan_quality`, `09b_plan_speed` | Kế hoạch tổng, track chất lượng, track tốc độ/Rust |
| `10_loss_anatomy_and_next_ideas` | Phân rã phần vải thừa và các ý tưởng kế tiếp |
| `11_dashboard_redesign_plan` | Kế hoạch redesign dashboard |
| `12_ai_positioning` | Vị trí trung thực của AI trong giải pháp |
| `exp_A_nfp_blf`, `exp_B_module_tiling`, `exp_C_overlap_min` | Baseline: NFP-BLF, module tiling, overlap minimisation |
| `exp_C1_ai_select` | Chọn thuật toán theo instance bằng ML (new vs base) |
| `exp_D_sparrow_reference` | sparrow làm benchmark tham chiếu |
| `exp_H1_warmstart_compaction`, `exp_H2_big_then_fill` | Hybrid: warm-start nén; mảnh lớn trước, mảnh nhỏ lấp sau |
| `exp_H3_kit_aware_sparrow` | Nhân bản sub-strip theo bộ (nền tảng của KAS) |
| `exp_H3d_interlocking_blocks`, `exp_H3e_invest_in_unit`, `exp_H3f_tail_slack` | Khối lồng nhau (âm tính); dồn tính toán vào khối; slack cuối vải |
| `exp_LNS_gap_targeted`, `exp_P1_periodic`, `exp_S_race` | LNS theo khoảng trống; khối tuần hoàn; seed racing (âm tính) |
| `exp_S1_sparrow_compute_ceiling` | Trần chất lượng/tính toán của sparrow |
| `exp_E1_parallelism`, `exp_Q4_blocks` | Song song mức job vs worker; khối k = 3/4 |
| `exp_kas_gate2`, `exp_kas_m9`, `exp_kas_exit_fix` | Ghép DP + scheduler; M9 (tròn, k3/4, tail); sửa lỗi kas chậm thoát |
| `exp_dev200_analysis` | Phân tích dev-200 new vs base |
| `exp_circles_setup`, `exp_oracle_repair` | Benchmark hình tròn; vá cảnh báo giả của checker demo |

Nhật ký quyết định và thí nghiệm theo thứ tự thời gian: `logs/decision_log.md`, `logs/experiment_log.md`.
