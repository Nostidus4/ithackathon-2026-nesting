# V5-sym2: khối k=2 đối xứng tâm (`KAS_SYM`)

Ngày 24/12/2026. Nhánh `algo/v5-sym2` (chưa commit). Code: `kas/crates/sparrow/src/optimizer/sym.rs` và các chỗ đánh dấu
`KAS V5` / `V5`. Scripts: `experiments/v5_sym2/`. Bảng: `results/dataset_analysis/v5_sym2.csv` (chỉ số tổng hợp, không có
toạ độ). Layout nằm trong `results/bench/v5_sym2/` (gitignore).

## Câu hỏi
Trong khối 2 bộ, nếu bộ B luôn là ảnh đối xứng tâm của bộ A (xoay 180 độ quanh tâm dải), không gian tìm kiếm giảm một nửa.
Khối k=2 có hẹp hơn tìm kiếm tự do ở cùng thời gian không, và nếu có thì ở 100 s có thành thêm bộ không?

## Tiêu chí dừng (đặt trước khi chạy)
- Giai đoạn 1 (mức khối): KILL nếu trung vị tỉ lệ rộng sym/base > 0.995.
- Giai đoạn 2 chỉ chạy khi giai đoạn 1 qua: solver đầy đủ 100 s, ghép cặp, mọi kết quả sym phải hợp lệ.

## Phương pháp
- Bất biến: mỗi mảnh có một mảnh sinh đôi cùng loại, pose = (theta + 180 độ, 2c - t), c là tâm container. Mỗi lần mảnh di
  chuyển thì mảnh sinh đôi được đặt lại ngay ở pose đối xứng.
- Hàm đánh giá: bỏ mảnh sinh đôi khỏi danh sách va chạm (nó sẽ đi theo), cộng riêng va chạm giữa mảnh và ảnh đối xứng của
  chính nó (chỉ tính khi tâm c nằm trong hộp bao của mảnh), hệ số 1/2.
- Đổi bề rộng dải: mảnh bên trái giữ chỗ hoặc dịch delta/2, mảnh sinh đôi được lấy đối xứng lại qua tâm mới.
- Hoán đổi phá vỡ (exploration): chạy như cũ, sau đó mảnh sinh đôi của các mảnh vừa đổi chỗ đi theo.
- Khởi tạo: dựng LBF như cũ, giữ nửa trái của mỗi loại, lấy đối xứng nửa còn lại, tách chồng lấn (nới dải 4 % mỗi lần thất bại).
- Phía KAS: `KAS_SYM=1` chia ngân sách của job k=2 đầu tiên: `KAS_SYM_FRAC` (mặc định 0.5) cho một job k=2 đối xứng chạy
  nối tiếp trong cùng slot. Khối đối xứng vào thư viện như một khối riêng (`k2s500`), DP tự chọn. Không thêm compute.
- Không đặt `KAS_SYM`: mọi nhánh code như cũ, không rút thêm số ngẫu nhiên.
- 20 set = 20 set đầu của `results/dataset_analysis/dev50.json`. Máy 6 nhân (không phải máy chuẩn 8 luồng). Seed 0.

## Kết quả giai đoạn 1 (blk, k=2, 30 s, 2 worker, 3 job song song)
| | |
|---|---|
| Trung vị tỉ lệ rộng sym/base | **0.9785** (trung bình 0.9747, min 0.936, max 1.012) |
| Sym hẹp hơn / hoà / rộng hơn (ngưỡng 0.1 %) | 18 / 0 / 2 (rộng hơn: 232 +1.2 %, 268 +0.5 %) |
| Mật độ khối trung bình | 0.832 -> 0.854 |
| Số lần đánh giá sym/base | 0.937 (sym chậm hơn 6 % mỗi giây) |
| Hợp lệ | 40/40 khối hợp lệ, n = 2, khe nhỏ nhất 1.0046 mm |
| Bất biến | lệch tâm lớn nhất giữa mảnh và ảnh đối xứng của mảnh sinh đôi: 0.0002 mm, lệch góc 0 |

Kiểm tra hội tụ ở 80 s trên 6 set (21, 84, 190, 232, 268, 287): trung vị 0.990, trung bình 0.986, 4 hẹp hơn / 2 rộng hơn
(232 +0.3 %, 268 +0.1 %). Cùng 6 set đó ở 30 s có trung bình 0.991, nên lợi thế không biến mất khi cho thêm thời gian.

**Giai đoạn 1: QUA** (0.9785 < 0.995).

## Kết quả giai đoạn 2 (solver đầy đủ, `--time 100 --threads 6 --seed 0`, mặc định vs `KAS_SYM=1`)
| | mặc định | KAS_SYM=1 |
|---|---|---|
| n/UB trung bình (20 set) | 0.8444 | **0.8506** |
| Thắng / hoà / thua (theo n) | | 3 / 17 / 0 (106: 17->18, 159: 28->29, 278: 18->19) |
| Hợp lệ | 20/20 | 20/20, khe nhỏ nhất 1.0030 mm |
| Thời gian chạy lớn nhất | 97.2 s | 97.2 s |
| Khối đối xứng là khối chủ đạo của phương án pha B | | 14/20 set |

Số bộ từng set: xem `v5_sym2.csv`.

## Kết luận
- Mức khối: tín hiệu rõ, khối k=2 đối xứng hẹp hơn khoảng 2 % ở 30 s và 1 đến 1.4 % ở 80 s.
- Mức solver: +0.6 điểm n/UB, 3 thắng 0 thua trên 20 set. **Chưa đủ để kết luận**: kiểm định dấu 3/0 cho p = 0.25, một seed.
- Lưu ý quan trọng: ở cả 3 set thắng, số bộ của `KAS_SYM` bằng đúng cột `n_100s` đã ghi trong `upper_bounds.csv` (đo trên máy
  chuẩn). Trên máy này bản mặc định thấp hơn cột đó ở 4 set (106, 159, 268, 278), bản sym thấp hơn ở 1 set (268) và không
  vượt ở set nào. n/UB theo cột đó là 0.8532. Tức là phép đo này cho thấy sym bù được phần thiếu của máy chậm hơn, chưa cho
  thấy nó vượt mức solver hiện đạt trên máy chuẩn.
- Đề xuất: KHÔNG kill, KHÔNG bật mặc định. Cần đo lại trên máy chuẩn 8 luồng, nhiều set hơn (dev-200) và ít nhất 2 seed.

## Giới hạn
- Chỉ k=2. Khối k=4 đối xứng chưa thử (code chạy được với k chẵn bất kỳ nhưng chưa đo).
- Hệ số 1/2 của va chạm mảnh/ảnh đối xứng và giả định trọng số GLS đối xứng là xấp xỉ; trọng số không được ép đối xứng.
  Tính hợp lệ không phụ thuộc xấp xỉ này vì tổn thất cuối do tracker tính lại đầy đủ.
- Job warm của pha B chạy tiếp trên khối đối xứng KHÔNG giữ đối xứng (cố ý: nới ràng buộc ở cuối).
- Job đối xứng bỏ qua lịch định hướng S3 (`KAS_ORIENT`); chưa đo kết hợp với `--preset v4`.
- Không hỗ trợ kết hợp với `KAS_KICK`, `KAS_LNS`, `KAS_RASTER`, `KAS_FIT`, `KAS_SPLIT` (không gãy, nhưng các bước đó làm lệch
  đối xứng cho tới lần đổi bề rộng kế tiếp).
- `KAS_SYM_FRAC` chưa tinh chỉnh; 6 luồng nên chỉ có 3 slot (k2, k1, k3), không có k4.
- Tương đương mặc định: với sym tắt, vết exploration (1 worker, seed 0) của bản vá trùng từng bit với main trên 2 set (148 và
  193 lần cải thiện); pha compression phụ thuộc đồng hồ nên không so được.

## Lệnh
Chạy từ thư mục gốc repo, trong bash (macOS: Terminal; Windows: Git Bash). Dữ liệu ở `data/official_repo/train`
(`blk` và `stage2.sh` tự tìm đường dẫn tương đối này; đặt `KAS_TRAIN_DIR` nếu để chỗ khác).

Build:
```
# macOS
(cd kas && cargo build --release)                       # ra kas/target/release/{kas,blk}
# Windows (PowerShell, toolchain GNU vì không có MSVC Build Tools)
cd kas; $env:CARGO_NET_OFFLINE='false'; $env:CARGO_TARGET_DIR='target-gnu'; cargo +stable-x86_64-pc-windows-gnu build --release
                                                        # ra kas/target-gnu/release/{kas,blk}.exe
```
`stage2.sh` tự chọn `kas/target-gnu/release/kas.exe`, `kas/target/release/kas.exe` hoặc `kas/target/release/kas` (hoặc
`KAS_BIN`). Dưới đây `blk` là `kas/target/release/blk` (macOS) hoặc `kas/target-gnu/release/blk.exe` (Windows).
```
blk batch --sets <20 set> --k 2 --seeds 0 --t 30 --workers 2 --jobs 3 --out results/bench/v5_sym2/s1/base
blk batch --sets <20 set> --k 2 --seeds 0 --t 30 --workers 2 --jobs 3 --out results/bench/v5_sym2/s1/sym --sym
python experiments/v5_sym2/stage1.py results/bench/v5_sym2/s1
python experiments/v5_sym2/check_sym.py results/bench/v5_sym2/s1/sym
bash experiments/v5_sym2/stage2.sh results/bench/v5_sym2/s2 100 6 <20 set>
python experiments/v5_sym2/stage2.py results/bench/v5_sym2/s2
```
