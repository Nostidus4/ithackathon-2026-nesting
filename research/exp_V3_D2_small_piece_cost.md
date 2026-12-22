# V3-D2: mảnh nhỏ tốn bao nhiêu chiều rộng khối? (big-only probe + hole-fill)

Issue #8. Nhánh `algo/v3-d2-small-cost`. Mọi số dưới đây là [M] (đo thật) trừ khi ghi [H].

## Câu hỏi
Mảnh nhỏ (< 3% diện tích bộ, ~11.7% diện tích) có "đi nhờ" miễn phí trong lỗ của khối, hay tốn chiều dài strip gần tỉ lệ với diện tích? Nếu tốn, một khối 2 pha (mảnh lớn trước, mảnh nhỏ lấp lỗ sau) có thể hẹp hơn.

## Phương pháp
- 10 set trong dev50 (sort theo baseline util, lấy mỗi set thứ 5 từ chỉ số 2): `experiments/v3_d2/make_instances.py`.
- Bước A: instance chỉ giữ loại mảnh có area/A_kit >= ngưỡng (1%, 3%, 8%; ngưỡng cùng tập giữ thì dùng chung 1 instance). `blk batch --k 2 --t 40 --workers 2 --seeds 0,1`, 1 tiến trình/lần. width = min 2 seed. `cost_small = (w_full - w_big)/w_full`; `share_small` = tỉ lệ diện tích mảnh bị bỏ. Instance big-only tạm đặt tại `data/official_repo/train/v3d2_*.json` (gitignored, đã xoá sau khi chạy).
- Bước B (`fill.py`): lấy layout big-only k=2 (output official), raster 1 mm vùng trống (obstacle buffer 1.02 mm), với mỗi mảnh nhỏ của 2 bộ (giảm dần theo diện tích) thử 24 góc xoay, tìm vị trí khả thi bằng fftconvolve, chọn trái-nhất/thấp-nhất, kiểm tra lại bằng shapely `distance >= 1.0` với mọi mảnh và biên [0,w]x[0,1500]. Phần chưa xếp được: `implied = w_big + (diện tích chưa xếp)/(2*A_kit) * w_full` (tức nối đuôi với mật độ của khối đầy đủ). Lấy min 2 seed, chạy cho ngưỡng 1% và 3%.

## Kết quả (w = mm, k=2, 40 s)
Bảng đầy đủ: `results/bench/v3_d2/table.txt`, `summary.json`.

| ngưỡng | median share_small | median cost_small | mean cost_small | median implied/w_full |
|---|---|---|---|---|
| 1% | 0.032 | +0.018 | +0.020 | 0.990 |
| 3% | 0.105 | +0.069 | +0.094 | 0.997 |
| 8% (9 set) | 0.204 | +0.182 | +0.208 | không chạy |

- [M] Ở 3%: cost_small ≈ 0.65 x share_small (median 0.069 vs 0.105): mảnh nhỏ đi nhờ được khoảng 1/3, phần còn lại tốn chiều dài gần tỉ lệ.
- [M] Fill (3%): chỉ xếp lại được một phần diện tích mảnh nhỏ (median frac_placed ~0.4; từ 0.07 đến 1.0), implied/w_full trải 0.965..1.005, median 0.997. Chỉ set_000595 (share 3.4%) xếp hết (0.965).
- [M] Ở 1%: 5/10 set đạt implied <= 0.981 (0.965-0.981), 5/10 >= 0.993; median 0.990.

## Quyết định
Quy tắc: GO nếu median implied <= 0.98, KILL nếu >= 0.995. Ngưỡng 3% (ngưỡng chính): median 0.997 => **KILL**. Ngưỡng 1% median 0.990 nằm giữa hai ngưỡng, nhưng lợi < 1% trung vị, dưới nhiễu giữa seed (~1% chiều rộng) và không đủ vì 5.8 điểm util cần.

## Giới hạn
- Hole-fill là greedy đơn giản (24 góc, trái-nhất, không đổi chỗ); một solver chèn tốt hơn (hoặc sparrow chạy tiếp với mảnh nhỏ) sẽ xếp nhiều hơn => implied là cận trên của width (bi quan). Tuy vậy kết quả [M] là cost_small ≈ 0.65 share: mức "cứu được" tối đa ~ 1/3 diện tích nhỏ ~ 3.5% tổng, và fill thực đạt ít hơn nhiều.
- w_big/w_full chỉ 2 seed x 40 s, 10 set; nhiễu ~1%. `implied` dùng min-seed cho cả hai phía.
- Công thức nối đuôi giả định mật độ bằng khối đầy đủ ([H]).
- Không đo fill bằng solver (sparrow với big cố định) nên không loại trừ GO với cơ chế mạnh hơn.

## Nếu GO (thiết kế, không implement) 
Thêm `Phase::BigThenFill` vào `run_block` (`kas/crates/kas-blocks/src/run.rs`): pha 1 nén chỉ loại lớn (ngưỡng 1-3%) trong nửa thời gian; pha 2 thêm mảnh nhỏ vào cùng strip ở width cố định (chèn bằng collision-resolve của sparrow với các mảnh lớn tự do), nếu infeasible nới width theo bước nhỏ. Không khuyến nghị vì KILL.

## Lệnh
```
python experiments/v3_d2/make_instances.py results/bench/v3_d2/instances.json
experiments/v3_d2/run_probe.sh        # blk batch ... --k 2 --seeds 0,1 --t 40 --workers 2
experiments/v3_d2/run_fill.sh         # fill.py SET THR SEED
python experiments/v3_d2/aggregate.py
python experiments/v3_d2/fill.py set_000595 3 0 --png   # PNG: results/bench/v3_d2/*_big.png / *_fill.png
```
PNG: `set_000595_t3_big.png`/`_fill.png` (xếp hết), `set_000408_t3_*` (xếp 31% diện tích).

## D2b: chèn mảnh nhỏ bằng solver (big pinned) và 2 pha mềm (2026-12-22)

Câu hỏi: một bộ chèn MẠNH (sparrow GLS) có đưa được (gần) hết mảnh nhỏ vào khối big-only với ít nới rộng không? Mọi số là [M] trừ khi ghi khác. Ngưỡng 3%, k=2, 10 set của D2, 2 seed (0,1), 2 luồng, chạy tuần tự.

### Phương pháp
- Engine: bản sao `external/sparrow_lns` + 1 patch nhỏ trong `explore.rs` (`disrupt_solution` panic "failed to choose first item" khi mọi mảnh lớn đều pinned: nếu không có mảnh movable nào đạt cutoff thì cho phép mọi mảnh movable). Build ở thư mục scratch, không đụng binary dùng chung. Patch chưa nằm trong repo (external/ không thuộc nhánh).
- Layout big-only = `results/bench/v3_d2/blk/blocks/*_k2_T40_s{seed}.json` (khớp `official/*.json` bằng symmetric difference).
- A (big pinned): mảnh lớn pinned đúng vị trí big-only; mảnh nhỏ của 2 bộ xếp thành cột bên phải (khả thi), sparrow tối thiểu hoá chiều dài strip (`SPARROW_LNS`, split nằm ngoài mọi mảnh pinned) 30 s (explore 15 + compress 15), 2 luồng. Một lần chạy cho ra chiều rộng nhỏ nhất khả thi thay vì lưới s. `s* = w_A/w_big - 1`.
- B (mềm 2 pha): cùng khởi tạo nhưng TẤT CẢ mảnh movable (warm start), 30 s.
- Đối chứng cân bằng compute: `blk batch --k 2 --t 70 --workers 2 --jobs 1 --seeds 0,1` trên set đầy đủ (40 s big-only + 30 s pha 2 = 70 s), ghép cặp theo (set, seed); và w_full40 của D2.
- Kiểm bằng shapely: mọi cặp >= 1.0 mm, nằm trong [0,1500] theo y; 40/40 lần chạy A/B hợp lệ (min gap 1.0015 - 1.044).

### Kết quả (w = mm; bảng đầy đủ `results/bench/v3_d2b/table.txt`)
| chỉ số (20 cặp set x seed) | median |
|---|---|
| w_A / w_joint70 | 0.9998 |
| w_B / w_joint70 | 1.0033 |
| min(w_A,w_B) / w_joint70 | 0.9922 (chọn tốt hơn trong 2 lần chạy: thiên lệch lạc quan) |
| min(w_A,w_B) / w_full40 (D2) | 0.9950 |
| theo set, min 2 seed: A / B / best so với joint70 | 0.9948 / 1.0009 / 0.9930 |
| s* của A (w_A/w_big - 1) | +0.0995 (0 .. +0.41) |

- [M] Cách riêng lẻ, A ~ hoà (0.9998), B kém nhẹ (1.003). Chỉ 6/20 lần A <= 0.99, 8/20 lần A >= 1.01. Khoảng "tốt hơn" của min(A,B) (0.992) phần lớn là hiệu ứng chọn min của 2 mẫu nhiễu (nhiễu seed ~1%, joint40 vs joint70 chênh ~0.3%), không phải năng lực chèn.
- [M] set_000595 và set_000621 seed1: A xếp hết mảnh nhỏ vào lỗ (s*=0, ratio 0.966-0.970), nhưng ở đó mảnh nhỏ chỉ chiếm 3% diện tích. Với share_small >= 12% (000278, 000408, 000705, 000720, 000883) s* = 0.13-0.41: lỗ không đủ chỗ, mảnh nhỏ cuối cùng vẫn thành một cột phía phải (xem PNG `set_000883_A_s1_*`).
- Mảnh "nhỏ" ở ngưỡng 3% vẫn có cỡ đáng kể (tới ~3% bộ, ~1/7 chiều rộng khối), nên lỗ của khối big-only (hẹp, vụn) không chứa được.

### Quyết định
GO nếu median ratio của (tốt hơn A/B) <= 0.98: không đạt (0.992). KILL nếu >= 0.995: 0.992 nằm giữa, nhưng A đơn lẻ 0.9998 / B 1.0033 và phần chênh còn lại nằm trong nhiễu => **KHÔNG GO (đóng hướng)**, không có tiết kiệm ~5% như kỳ vọng. Không viết thiết kế `run_block` hai pha.

### Giới hạn
- 10 set, 2 seed, 30 s/pha; chưa chạy ngưỡng 1% (D2 đã chỉ ra trần lợi 1% chỉ ~1-2%). Pha 2 dài hơn hay B khởi tạo từ nghiệm A chưa thử (B2).
- Đối chứng kas (blk) và A/B dùng hai bản sparrow khác nhau (kas Rust vs sparrow_lns); so sánh là "pipeline vs pipeline" ở compute tương đương, không loại sai lệch do engine.
- Load máy cao (load avg ~13) khi chạy, ảnh hưởng nhẹ tới số vòng/s của cả hai phía.

### Lệnh
```
export D2B_BIN=<scratch sparrow_lns patched>/target/release/sparrow
experiments/v3_d2b/run_all.sh          # d2b.py SET SEED A|B 30 3 cho 10 set x 2 seed, rồi blk batch --t 70
python experiments/v3_d2b/aggregate.py # -> results/bench/v3_d2b/table.txt, summary.json
python experiments/v3_d2b/render.py set_000883 1 A   # PNG trước/sau
```
