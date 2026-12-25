# V5-P2: dimer (mảnh + đối tác xoay 180 độ) trên các set lõm nhất — KILL

Mọi số đo thật. Mã: `experiments/v5_p2_dimer/` (`lattice_d6.py` = bản sao D6, `plan.py`, `step1.py`, `build.py` = e2_build D8 chế độ `pairs` với góc S3, `run.py`, `analyze.py`). Số liệu: `results/bench/v5_p2_dimer/` (`step1.json`, `selected.json`, `types/`, `e2/{A,B,C}`, `table.md`, `run.log`). Không sửa Rust.

## Step 1 (offline, D6 lattice, 42 loại share >= 8%, nv >= 40, 12 set)
Lệnh: `python experiments/v5_p2_dimer/lattice_d6.py experiments/v5_p2_dimer/plan_hi.json {0,1} 2 results/bench/v5_p2_dimer/types` (2 shard, ~45 s/loại). Gain = double-lattice (P + rot180 P) / single lattice, mặt phẳng vô hạn: 31/42 loại >= 5% (cao nhất +12.6%, vd 000043_t0 0.812 -> 0.915). Nhưng trong strip hữu hạn 1500 x Wd (Wd = 600/1200, cỡ khối k=2) dimer chỉ đạt ~0.55-0.72 (chỉ đạt 0.78-0.85 khi Wd = 6000), tức thấp hơn mật độ solver ~0.77; nhiều loại d600 = s600 hoặc kém hơn (vd 000832_t1: 0.543 -> 0.475). Gain vô hạn qua ngưỡng 5% nên không dừng ở Step 1, nhưng gain không hiện thực hoá được trong dải khối. Chọn loại gain vô hạn >= 9%: `selected.json` (27 loại, mọi set có >= 1 loại).

## Step 2
Arm A = production (`blk batch --orient 0.7:0,0.3:free`, ROTBIAS=8, POLES=32:0,8:0.8,4:0.9). Arm B = dimer-seeded: `blk warm --explore-frac 0.5` (presep), start = cặp cứng-lỏng chỉ cho loại chọn, góc A là một trong v+{0,90,180,270} (S3, partner = +180 nằm trong tập), các loại khác rải như mảnh nhỏ. Arm C = default xoay tự do (`blk batch` không `--orient`). Lý do có C: `blk warm` KHÔNG hỗ trợ lịch S3/`--orient` (chỉ Rust mới thêm được) nên B chạy xoay tự do suốt T; B/A bị lẫn hiệu ứng S3, B/C là so sánh sạch. k=2, T=60 s, 2 worker, seed 0,1, 12 set, xen kẽ vòng tròn thứ tự arm, tuần tự (2 thread). 72 run. Lệnh: `caffeinate -is python experiments/v5_p2_dimer/run.py`; phân tích: `cd experiments/v5_p2_dimer && python analyze.py`.

| set | seed | sel types | A prod w | B dimer w | C free w | B/A | B/C | C/A |
|---|---|---|---|---|---|---|---|---|
| 000043 | 0 | [0, 5, 6] | 498.9 | 502.4 | 499.6 | 1.0071 | 1.0057 | 1.0013 |
| 000043 | 1 | [0, 5, 6] | 494.3 | 502.8 | 500.7 | 1.0173 | 1.0043 | 1.0129 |
| 000200 | 0 | [0, 2] | 566.9 | 581.0 | 575.3 | 1.0249 | 1.0100 | 1.0148 |
| 000200 | 1 | [0, 2] | 568.7 | 588.5 | 577.4 | 1.0349 | 1.0193 | 1.0153 |
| 000290 | 0 | [0, 9, 11] | 645.8 | 651.2 | 635.5 | 1.0084 | 1.0246 | 0.9841 |
| 000290 | 1 | [0, 9, 11] | 642.2 | 661.3 | 651.9 | 1.0297 | 1.0144 | 1.0151 |
| 000339 | 0 | [3, 4] | 463.3 | 465.2 | 469.5 | 1.0040 | 0.9908 | 1.0133 |
| 000339 | 1 | [3, 4] | 472.7 | 475.2 | 470.9 | 1.0054 | 1.0091 | 0.9963 |
| 000422 | 0 | [0, 4, 6] | 890.5 | 897.4 | 902.1 | 1.0077 | 0.9947 | 1.0131 |
| 000422 | 1 | [0, 4, 6] | 879.7 | 890.2 | 885.2 | 1.0119 | 1.0056 | 1.0062 |
| 000444 | 0 | [3, 8] | 814.8 | 845.4 | 820.5 | 1.0375 | 1.0303 | 1.0070 |
| 000444 | 1 | [3, 8] | 821.6 | 838.4 | 830.6 | 1.0204 | 1.0093 | 1.0110 |
| 000450 | 0 | [0, 2] | 397.3 | 397.3 | 408.4 | 1.0001 | 0.9730 | 1.0278 |
| 000450 | 1 | [0, 2] | 396.4 | 409.7 | 405.2 | 1.0337 | 1.0111 | 1.0223 |
| 000547 | 0 | [11] | 418.3 | 442.2 | 424.2 | 1.0574 | 1.0427 | 1.0141 |
| 000547 | 1 | [11] | 426.0 | 434.1 | 434.0 | 1.0191 | 1.0002 | 1.0189 |
| 000768 | 0 | [1, 2] | 754.2 | 769.2 | 758.5 | 1.0199 | 1.0141 | 1.0057 |
| 000768 | 1 | [1, 2] | 769.0 | 755.7 | 743.2 | 0.9828 | 1.0169 | 0.9665 |
| 000832 | 0 | [1] | 466.0 | 482.1 | 469.4 | 1.0346 | 1.0270 | 1.0073 |
| 000832 | 1 | [1] | 469.8 | 476.6 | 473.0 | 1.0144 | 1.0076 | 1.0067 |
| 000890 | 0 | [0, 2, 5] | 583.4 | 603.8 | 600.4 | 1.0350 | 1.0056 | 1.0292 |
| 000890 | 1 | [0, 2, 5] | 590.0 | 585.1 | 595.4 | 0.9918 | 0.9827 | 1.0092 |
| 000902 | 0 | [0, 1, 6] | 771.8 | 778.4 | 779.1 | 1.0085 | 0.9990 | 1.0095 |
| 000902 | 1 | [0, 1, 6] | 773.7 | 776.8 | 772.9 | 1.0040 | 1.0050 | 0.9990 |

B/A (gate: seeded vs production default): n=24 median 1.0158 CI95 [1.0077, 1.0249] mean 1.0171 narrower 2/24
  verdict: KILL
B/C (seeded vs matched free-rotation default): n=24 median 1.0084 CI95 [1.0050, 1.0141] mean 1.0085 narrower 5/24
  verdict: KILL
C/A (free vs production orient schedule): n=24 median 1.0102 CI95 [1.0067, 1.0141] mean 1.0086 narrower 4/24

retention arm A: selected-type pieces 228, nearest same-type nbr at rel rot 180+-2: 0.526
retention arm B: selected-type pieces 228, nearest same-type nbr at rel rot 180+-2: 0.316
retention arm C: selected-type pieces 228, nearest same-type nbr at rel rot 180+-2: 0.316
validation arm A: 24/24 valid (official validator, 2 complete kits), min gap found 1.004912, bad []
validation arm B: 24/24 valid (official validator, 2 complete kits), min gap found 1.004991, bad []
validation arm C: 24/24 valid (official validator, 2 complete kits), min gap found 1.005005, bad []

## Kết luận
Gate (median tỉ lệ rộng, CI bootstrap 95%): B/A = 1.0158 [1.0077, 1.0249], hẹp hơn 2/24 -> KILL (>= 0.997). B/C = 1.0084 [1.0050, 1.0141], 5/24 -> KILL. Seed dimer không hơn default ở bất kỳ so sánh nào; xấu hơn thật sự (CI hoàn toàn > 1).
Pair retention (nearest same-type neighbour ở góc tương đối 180 +- 2, 228 mảnh loại chọn): A 0.526 (S3 tự cho nhiều cặp 180), B 0.316, C 0.316 -> sparrow xoá cấu trúc seed như D8; seed không tăng tỉ lệ đối song so với control tự do.
Validation: 72/72 layout hợp lệ theo `nesting.validate` (2 kit đủ, trong strip, min gap thật >= 1.0049 mm).
Phụ: C/A = 1.0102 (xoay tự do suốt T kém hơn lịch S3 production ~1%), phù hợp D22.

## Chưa làm / không chắc
* Biến thể (c) "protected" (giữ cặp trong explore, thả ở compress) KHÔNG biểu diễn được bằng CLI hiện có: `--explore-frac` chỉ đổi tỉ lệ thời gian, không khoá cặp. Cần Rust. Không chạy.
* Seed B không chạy dưới lịch S3 (cần `blk warm --orient`, Rust); B/A bị lẫn S3 ~1%.
* Chỉ k=2, T=60, 2 seed, 12 set (n=24 cặp); step 1 bỏ các loại share < 8% (đã bỏ 14 loại; 000043_t3, 000200_t5 và 000450_t5 chạy xong: +6.7%/+4.5%/+0.8% nhưng không được chọn).
* Máy dùng chung (load 5-11), arm xen kẽ nhưng không đảm bảo công bằng tuyệt đối.
