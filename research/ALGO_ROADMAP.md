# Lộ trình cập nhật thuật toán KAS (đọc file này trước)

Cập nhật 16/12/2026. Tài liệu nội bộ cho các thành viên cùng phát triển thuật toán; **không** thuộc thuyết minh vòng loại.

## 1. Đọc theo thứ tự
1. `kas/README.md`: kiến trúc bộ giải `kas` (Rust), các flag, cách build và chạy.
2. `research/20_component_analysis.md`: pipeline tách thành 9 thành phần, kèm điểm mạnh, điểm yếu và hao hụt đo được. Mục §5 là các gói việc WP1–WP6.
3. `research/21_pipeline_v2.md`: trần thực tế (khoảng 0.86–0.88 n/UB; 0.90 và 0.95 không khả thi với dữ liệu quần), các hướng v2 V2-1/2/3, và danh sách hướng **đã loại** (đừng làm lại).
4. `research/22_plan_algo_update_esicup.md`: kế hoạch dùng benchmark của sparrow (ESICUP và Gardeyn) để cải tiến bộ nén khối, quy tắc "cổng kép" và lịch chạy.
5. `research/10_loss_anatomy_and_next_ideas.md`: hao hụt nằm ở đâu, gồm waterfall và quy đổi "khối hẹp 1% ≈ +1 điểm n/UB".
6. `logs/experiment_log.md`: nhật ký mọi thí nghiệm, gồm cả các kết quả âm tính.

## 2. Tóm tắt 30 giây
* Hiện tại: eval-200 n/UB **0.842** ở 100 s, dev-200 0.844, mini_30 0.851; không có nghiệm lỗi.
* Nút thắt là **độ khít bên trong khối**: khoảng 12 trên 17.6 điểm mật độ bị mất. Phần ghép DP, mối ghép và pha B còn rất ít dư địa.
* Hướng có lợi: thêm tính toán hoặc seed (WP1), nén nhanh và tốt hơn (V2-1 SIMD/throughput, V2-2 khởi tạo phân cấp, V2-3 lấy mẫu theo chỗ lõm), và chỉnh tỉ lệ explore:compress (WP3).
* Thứ tự ưu tiên ở chung kết: **không bao giờ cho ra nghiệm lỗi hay quá giờ** > nhiều bộ hơn > chạy nhanh hơn (tiêu chí phụ khi bằng WA).

## 3. Trạng thái các gói việc
| Gói | Nội dung | Trạng thái |
|---|---|---|
| WP1 | Quy luật compute × seed (300/600 s, best-of-n) | Đang chạy qua đêm 16→17/12 (`results/bench/quality/wp1_queue.log`, phân tích bằng `experiments/quality/wp1_analyze.py`) |
| WP3 | `--explore-frac`, build SIMD (nightly) | Code xong trong worktree, chờ review và gộp; script `experiments/quality/wp3_step1.sh` |
| WP4 | `--rounds R`, khối k = 5–6 qua `--jobs k2s0,k1s0,k5s0,k6s0` | Code xong trong worktree, chờ review và gộp; script `experiments/quality/wp4_run.sh` |
| E0 | Bộ chạy thử ESICUP cho bộ nén khối | Đang viết (`experiments/esicup/`) |
| K0 | Hiệu chuẩn so với sparrow trên ESICUP | Chạy sau E0 |
| WP2, WP5, WP6, V2-1/2/3 | Xem research/20 §5 và research/21 | Chưa bắt đầu |

## 4. Quy tắc làm chung (để hai người không giẫm chân nhau)
* **Mỗi người một gói và một nhánh git riêng** (`algo/<tên-gói>`). Không sửa cùng một file trong cùng một lúc. Các file "nóng" là `kas/crates/kas/src/main.rs` (khai báo flag) và `sched.rs`; ai cần sửa thì báo trước.
* **Mọi thay đổi phải nằm sau một flag.** Mặc định của `kas` phải cho kết quả như cũ. Kiểm bằng cách so file đầu ra cùng seed hoặc bằng unit test.
* **Đo theo cặp**: cùng instance, cùng ngân sách, cùng máy, ≥ 2 seed. Báo cáo Σn, n/UB, W/T/L và CI bootstrap. Bắt buộc 0 nghiệm lỗi (`kas validate`). mini_30 chỉ phát hiện được Δ ≳ 0.008; gain nhỏ hơn mức này phải dùng thêm seed hoặc tập dev-200 con.
* **Máy benchmark chỉ có một "khe" sạch**: mỗi lúc chỉ chạy một benchmark. Khi đang có benchmark thì build bằng `nice -n 19 … -j 1`. Benchmark dài phải chạy bằng `nohup caffeinate -dims`.
* **Tập kiểm tra giữ lại** (eval-200, fresh150, gardeyn*) chỉ chạy một lần cho ứng viên cuối cùng, không dùng để tinh chỉnh.
* Ghi kết quả vào `research/exp_<gói>.md`, đồng thời thêm một dòng vào `logs/experiment_log.md`. Kết quả âm tính cũng phải ghi.
* Code và tài liệu đẩy lên repo này. **Không commit dữ liệu cá nhân** (thông tin thành viên trong `docs/proposal/btc_build/assemble.py` và bản thuyết minh đầy đủ).

## 5. Gợi ý chia việc giữa hai người
| Người A (máy Mac, benchmark BTC) | Người B (nhánh ESICUP / v2) |
|---|---|
| Phân tích WP1; gộp WP3 + WP4; chạy WP3/WP4 trên mini_30; giữ bản `kas` mặc định ổn định | E0 → K0 trên ESICUP; V2-1 (throughput/SIMD), V2-2 hoặc V2-3; ứng viên nào qua cổng ESICUP thì chuyển cho A kiểm tra ở cổng BTC |

## 6. Build và chạy nhanh
```bash
export PATH=$HOME/.rustup/toolchains/stable-aarch64-apple-darwin/bin:$PATH
(cd kas && cargo build --release --offline)
kas/target/release/kas --input data/official_repo/train/set_000278.json --output /tmp/out.json --time 100
kas/target/release/kas validate --instance data/official_repo/train/set_000278.json --output /tmp/out.json --json
```
Dữ liệu đề: `data/official_repo` (clone https://github.com/miqua2308/ITHackathon). Benchmark sparrow: `external/sparrow/data/input` (clone sparrow; xem README gốc của repo để biết cách tạo thư mục `external/`).

## 7. Chuẩn bị máy mới (lần đầu)
```bash
git clone https://github.com/Nostidus4/ithackathon-2026-nesting.git && cd ithackathon-2026-nesting   # repo private: cần được cấp quyền
git clone https://github.com/miqua2308/ITHackathon.git data/official_repo                       # dữ liệu đề (1000 set)
git clone https://github.com/JeroenGar/sparrow external/sparrow                                  # benchmark ESICUP + sparrow gốc để so sánh
(cd kas && cargo build --release)   # lần đầu cần mạng để tải crate; về sau có thể thêm --offline
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt   # nếu có requirements.txt; các script phân tích dùng numpy
```
`kas` không phụ thuộc `external/` khi build (fork sparrow nằm trong `kas/crates/sparrow`).
