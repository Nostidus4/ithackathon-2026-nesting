# V3-D5: bộ giải nesting mã nguồn mở khác có hơn sparrow (kas) ở khâu nén khối không?

Issue #9. Ngày 22/12/2026. Nhãn: **[M]** = đã đo trong repo này, **[H]** = từ tài liệu/giả thuyết, chưa tự kiểm.

## 1. Khảo sát (web)
| Bộ giải | Licence | Xoay | Khoảng cách tối thiểu | Mục tiêu | Chất lượng theo tài liệu | Chạy được bài này? |
|---|---|---|---|---|---|---|
| PackingSolver `irregular` (Fontan) https://github.com/fontanf/packingsolver | MIT [H] | liên tục (`{"start":0,"end":360}`) và rời rạc [H] | `item_item_minimum_spacing` [H] | open-dimension-x/y, knapsack, bin, feasibility | Bảng ESICUP trong paper sparrow (https://arxiv.org/html/2509.13329v2, 1 lần chạy): thấp hơn sparrow trên 12/13 instance, vd JAKOBS1 81.67 vs 89.09, MAO 75.94 vs 86.14; cao hơn trên SHAPES2 85.49 vs 84.68 [H] | **Có, đã chạy** |
| sparrow (Gardeyn et al.) https://github.com/JeroenGar/sparrow | MIT | liên tục | không có tham số riêng (kas tự xử lý gap) | strip | SOTA mã nguồn mở theo paper [H] | đã là nền của kas |
| Dunnock (Polhem) https://github.com/Polhem-AB/dunnock, arXiv 2612.29492 | Apache-2.0 [H] | chỉ `(0,90,180,270)`, `(0,180)` hoặc `(0,)` [H] | `spacing_mm` | tấm cố định nhiều tấm (bin), không phải strip | báo cáo hơn 6 chương trình mã nguồn mở khác 19/23 instance ở 10 s; ở bài 1 tấm chỉ tiết kiệm trung vị 0.3% [H] | **Chưa chạy**: `pip install dunnock` bị chặn bởi quyền (auto mode); ngoài ra chỉ có 4 góc, mục tiêu bin |
| libnest2d https://github.com/tamasmeszaros/libnest2d | LGPL-3.0 [H] | chỉ danh sách góc rời rạc [H] | có offset trong cấu hình (chưa kiểm) | bin, heuristic NFP | không có số trên ESICUP [H] | Không thử (xoay rời rạc, thiết kế cho in 3D) |
| SVGnest (https://github.com/Jack000/SVGnest), Deepnest | MIT [H] (một nguồn ghi GPL cho nhánh deepnest-next, chưa kiểm) | góc rời rạc | có | GA + NFP, bin | không có số ESICUP | Không thử (GUI/JS, paper sparrow cho thấy các GA-NFP yếu hơn SOTA học thuật) |
| Athlici/Packing https://github.com/Athlici/Packing | chưa kiểm | liên tục | chưa kiểm | nesting | chưa kiểm | Không thử |
| WasteOptimiser, 2024–26 khác | – | – | – | – | không tìm thấy kết quả công bố vượt sparrow trên strip | – |

Tìm kiếm chung: không thấy giải pháp mã nguồn mở 2024–2026 nào công bố hơn sparrow trên strip packing; Dunnock tự nhận bin-packing.

## 2. Thiết lập đo [M]
* PackingSolver (shallow clone, HEAD ngày 22/12/2026) build bằng cmake 4.5 + ninja cài trong `external/ext_venv`, `nice -n 19 ... -j 2`, mất khoảng 10 phút, 1 lần cấu hình thất bại tạm thời khi tải boost rồi chạy lại là qua. Không cần CLP/HiGHS bật (tắt cờ, HiGHS vẫn được fetch).
* **Giới hạn luồng**: mặc định PackingSolver dùng ~4–5 core (cây tìm kiếm 4 luồng + `separator_parameters.number_of_workers = 3`). Đã sửa 2 hằng số mặc định trong `external/` (không commit): `src/irregular/tree_search_relative_positions.hpp:104` 4→2 và `src/irregular/direct_trigonometry/separator.hpp:88` 3→2. Log `-v 2` cho thấy chỉ thuật toán **LS-DT SF** (local search direct-trigonometry, họ GLS giống sparrow) cải thiện chiều dài ở mục tiêu open-dimension, nên chạy riêng nó: `--use-tree-search 0 --use-tree-search-periodic-packing 0 --use-tree-search-maximal-spaces 0 --use-local-search-direct-trigonometry 1`. Đo CPU còn khoảng 160–220% (máy đang tải).
* Instance: 6 bộ từ dev50 trải theo util baseline (583: 0.735, 459: 0.795, 261: 0.817, 648: 0.830, 106: 0.844, 295: 0.881), k=2 kit (quantity x2), bin 6000x1500, `open-dimension-x`, `item_item_minimum_spacing = 1.0` (có tham số nên **không** inflate 0.5 mm), 60 s, seed 0 và 1. Xoay: `free` và `{0,90,180,270}`.
* kas: `blk batch --sets ... --k 2 --seeds 0 --t 60 --workers 2` (seed 0, 1; thêm `--rotations 0,90,180,270`).
* Rộng = bbox x của đa giác đặt (cả hai phía đều tính lại bằng `experiments/v3_d5/geomcheck.py`). Kiểm hợp lệ bằng shapely: đủ số lượng từng loại, diện tích khớp bản gốc, nằm trong dải y∈[0,1500], mọi cặp distance >= 1 - 1e-6. Tất cả 18 lời giải PackingSolver (cộng 6 lời giải 15 s) và 18 lời giải kas dùng ở đây đều hợp lệ (min distance PS 1.001–1.041 mm).
* Máy dùng chung và đang tải (nhiều probe khác); độ rộng tuyệt đối có thể sai lệch nhẹ, so sánh chỉ mang tính cặp.

## 3. Kết quả khâu khối k=2, 60 s, 2 luồng (rộng mm, càng nhỏ càng tốt) [M]
| Bộ | kas s0 | kas s1 | PS free s0 | PS free s1 | kas {0,90,180,270} | PS {0,90,180,270} |
|---|---|---|---|---|---|---|
| 583 | 1357.3 | 1371.4 | 1349.4 | 1346.6 | 1355.2 | 1368.2 |
| 459 | 892.4 | 895.3 | 900.5 | 899.6 | 895.8 | 912.8 |
| 261 | 621.1 | 622.1 | 620.5 | 623.4 | 620.1 | 614.1 |
| 648 | 579.7 | 575.3 | 567.7 | 569.4 | 581.5 | 572.8 |
| 106 | 689.9 | 664.8 | 669.3 | 660.0 | 686.7 | 690.2 |
| 295 | 369.4 | 367.5 | 371.2 | 374.4 | 369.6 | 385.1 |

Tỉ lệ rộng PS/kas (trung bình 6 bộ): free seed 0 **0.993** (PS hẹp hơn ở 4/6), free seed 1 **0.998** (3/6), 4 góc **1.009** (2/6); best-of-2 seed PS/kas 0.998 (khoảng 0.987–1.010 theo bộ).
Nhiễu seed của chính kas cùng cỡ: chênh giữa seed 0 và 1 lên tới 3.7% (bộ 106: 689.9 vs 664.8) và 1% ở các bộ khác, lớn hơn mọi chênh lệch trung bình PS vs kas. Kết luận thống kê: **hòa trong nhiễu**, n=6.

Thời gian đến chất lượng: PS free seed 0 với 15 s ra rộng 1358.9 / 900.5 / 633.4 / 572.8 / 678.1 / 372.7 (bộ 583/459/261/648/106/295) [M]; kas ở mốc 15 s theo trace (sp_width, lệch ~2 mm so với bbox): 1387.0 / 920.3 / 633.7 / 610.1 / 693.6 / 374.1. So với kas seed 0 ở 60 s: PS 15 s hẹp hơn ở 648 (-1.2%) và 106 (-1.7%), ngang (<=0.9%) ở 583 và 295, rộng hơn ở 261 (+2.0%) và 459 (+0.9%). Nghĩa là PS hội tụ nhanh hơn trong 15 s đầu (1 seed, máy tải, chưa lặp), còn ở 60 s thì ngang nhau.

## 4. Cấu trúc layout (PNG `results/bench/v3_d5/side_by_side_set_000106.png`, `side_by_side_set_000648.png`)
Cả hai đều lấp tương tự: mảnh dài/cong đặt xen kẽ, mảnh nhỏ lấp lỗ. PackingSolver có xu hướng đặt các mảnh lớn gần trục (góc 0/90 và các mảnh ngang) gọn hơn mắt thường ở bộ 106 (block util 0.841 vs 0.816, một seed), ở 648 block util 0.836 (PS) vs 0.818 (kas seed 0), tức PS hẹp hơn 2% ở seed 0 nhưng kas seed 1 đạt 575.3, nên phần lớn là nhiễu. Không thấy cấu trúc mới (ví dụ chu kỳ/tiling) mà kas thiếu.

## 5. Toàn tấm [M]
PackingSolver với mục tiêu open-dimension-x trên bin 6000x1500, k = n_kas + 1 kit (bộ 583: k=9, 459: k=14, 106: k=19), 100 s, cùng cấu hình LS-DT: **cả 3 bộ không ra lời giải nào** (certificate `null`, 0/351 mảnh ở bộ 583 trong lần chạy thử 20 s). Không biểu diễn được "bộ kit trọn vẹn" bằng knapsack nên chỉ thử cách này. Giới hạn: chỉ thử k=n+1, một cấu hình, 100 s; chưa thử k=n hay thời gian dài hơn, nên chỉ kết luận "không dùng được ở quy mô toàn tấm trong ngân sách này".

## 6. Verdict
* **Không có bộ giải ngoài nào hơn rõ rệt kas ở khâu nén khối.** PackingSolver (module irregular, thuật toán LS-DT, thực chất là cùng họ GLS với sparrow) cho rộng bằng kas trong nhiễu seed ở 60 s (tỉ lệ 0.993/0.998), với xoay tự do. Ở xoay rời rạc 4 góc thì hơi kém (1.009).
* Điểm đáng chú ý duy nhất: PS ở 15 s đã ngang hoặc hơn kas ở 60 s trên 4/6 bộ (hơn ở 2). Đó là tín hiệu về throughput/khởi tạo (PS dùng "SF" columns khởi tạo rồi thu hẹp dần), có thể xem lại như hướng V2-1/V2-2, nhưng **chưa đủ bằng chứng** (1 seed, máy tải) và nếu thật thì lợi ích là tiết kiệm thời gian, không phải mật độ cuối.
* Không có khâu nào mà bộ giải ngoài cho mật độ cao hơn hẳn; khoảng cách 82% → 89% của đội dẫn đầu không đến từ bộ nén khối ngoài sparrow-họ. PackingSolver không giải được toàn tấm trong 100 s.
* Dunnock chưa được chạy (bị chặn cài đặt; chỉ 4 góc xoay, bin-packing). Chưa kiểm libnest2d, SVGnest, Deepnest (xoay rời rạc, theo tài liệu yếu hơn).

## 7. Lệnh
```bash
# build (đã làm, ngoài git)
cd external && git clone --depth 1 --recurse-submodules https://github.com/fontanf/packingsolver
python3 -m venv ext_venv && ext_venv/bin/pip install cmake ninja
cd packingsolver && PATH=../ext_venv/bin:$PATH cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DPACKINGSOLVER_USE_CLP=OFF -DPACKINGSOLVER_USE_HIGHS=OFF -DPACKINGSOLVER_BUILD_TEST=OFF
nice -n 19 cmake --build build --target packingsolver_irregular -j 2   # sau khi sửa 2 hằng số luồng ở §2
# đo
SETS=set_000583,set_000459,set_000261,set_000648,set_000106,set_000295
kas/target/release/blk batch --sets $SETS --k 2 --seeds 0 --t 60 --workers 2 --out DIR            # (seeds 1; --rotations 0,90,180,270)
.venv/bin/python -I experiments/v3_d5/run_ps.py DIR 60 free $SETS [K] [SEED]                      # hoặc 0,90,180,270 thay free
.venv/bin/python -I experiments/v3_d5/geomcheck.py kas|ps FILE SET 2                              # kiểm hợp lệ + rộng
.venv/bin/python -I experiments/v3_d5/render.py SET KAS.json PS_CERT.json OUT.png
```
Code: `experiments/v3_d5/{ps_convert,run_ps,geomcheck,render}.py`. Kết quả gọn: `results/bench/v3_d5/block_k2_summary.jsonl`, `whole_sheet_ps_k_nplus1.jsonl`.

## 8. Giới hạn
6 bộ, 1–2 seed, máy dùng chung đang tải (tải ~11 khi bắt đầu), PS không chạy đúng 2 luồng cứng (ước lượng 160–220% CPU) trong khi kas dùng 2 worker; PS bị tắt cây tìm kiếm nên không phải cấu hình mặc định của nó; PS dùng seed cố định + thời gian thật nên không lặp lại chính xác; chưa kiểm khâu tương tác với DP/ghép khối (D5 chỉ đo khâu nén khối).
