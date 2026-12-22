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
