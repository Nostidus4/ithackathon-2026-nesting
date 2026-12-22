# V3-D8: khởi tạo bằng lattice, cặp cứng, cột cứng, cụm mảnh nhỏ cho bộ nén khối (E1-E5)

Issue #18, nhánh `algo/v3-d8-lattice-seed`. Mọi số dưới đây đều đo thật. Tất cả cùng quy ước: khối k=2 (T=60 s) và k=4 (T=120 s), 2 worker, 2 seed, 8 set dev50 (000041, 000278, 000408, 000513, 000595, 000720, 000196, 000801), ghép cặp (set,k,seed) với nhánh default (`results/bench/v3_d8/e2/default`), tỉ lệ = rộng(arm)/rộng(default), median + bootstrap CI 95%. Mọi layout mở rộng được kiểm: 0 vi phạm khoảng cách >= 1.0 mm, đủ số bản sao, trong strip (y 0..1500).

## Code
* `kas/crates/sparrow` (`BlockSpec.presep`): nếu có warm start và `presep`, tách (separate) layout khởi tạo, nới strip 4% mỗi lần thất bại, rồi chạy explore/compress như thường; thời gian tách tính vào ngân sách explore. Mặc định không đổi hành vi.
* `kas-blocks` (`BlockSpec.presep`), `blk warm --set S --k K --start start.json --t T --seed N --workers W [--explore-frac F]` (F=0: chỉ compress).
* `experiments/v3_d8/`: `seedlib.py` (cụm lattice từ D6), `e1_*.py|sh`, `e2_build.py|run.py|analyze.py`.

## E1: một loại, c bản sao, warm start = cụm double-lattice D6 (20 s, 1 worker, 2 seed)
Bảng: `results/bench/v3_d8/e1/table.md`, `table_diag.md`. Mật độ = c*A/(1500*width).
| loại | lattice vô hạn | lattice trên strip hữu hạn (start) | cold | warm explore .5 | warm explore .1 | warm chỉ compress |
|---|---|---|---|---|---|---|
| 000595_t2 | 0.917 | 0.569 | 0.760/0.769 | 0.771/0.765 | 0.759/0.756 | 0.761/0.763 |
| 000278_t10 | 0.950 | 0.479 | 0.854/0.854 | 0.854/0.854 | 0.854/0.854 | 0.854/0.854 |
| 000408_t3 | 0.932 | 0.545 | 0.793/0.768 | 0.778/0.778 | 0.780/0.780 | 0.783/0.783 |
| 000513_t6 | 0.916 | 0.529 | 0.799/0.799 | 0.799/0.799 | 0.799/0.799 | 0.799/0.799 |
| 000041_t5 | 0.898 | 0.614 | 0.748/0.752 | 0.752/0.764 | 0.751/0.760 | 0.745/0.772 |
| 000720_t0 | 0.914 | 0.606 | 0.756/0.755 | 0.756/0.759 | 0.765/0.757 | 0.768/0.757 |
| median | | | 0.769 | 0.774 | 0.772 | 0.778 |

Giải thích các số trùng nhau (hỏi của orchestrator): (1) start hợp lệ ngay (khoảng cách tối thiểu cụm 1.004 mm, presep không phải nới), trace[0] = chiều rộng start (vd 820 mm ở 278_t10). (2) Cụm lattice cắt vào strip cao 1500 chỉ đạt mật độ 0.48-0.61 (thấp hơn cold 0.76-0.85), vì với c = 8-20 mảnh lớn thì hiệu ứng mép trên/dưới và hai đầu ăn mất phần lớn lợi thế (lattice vô hạn 0.90-0.95). (3) Mọi chế độ (explore 0.5/0.1, chỉ compress) đều thu strip từ 740-820 xuống ~500 trong 1-5 s và kết thúc ở cùng một chiều rộng với cold (vd 458.7 mm cho 278_t10 ở cả 5 chế độ, 494.0 cho 513_t6): đó là điểm hút cấu trúc, không phải start bị bỏ qua. Warm >= lattice-hữu-hạn trong 12/12 nhưng warm ~ cold (8 hơn, 4 kém trên 12 cặp). Kết luận E1: sparrow không giữ lattice (mật độ cuối bằng cold) và cũng không cải thiện hơn cold.

## E2: khối hỗn hợp k=2 (60 s) và k=4 (120 s), 2 worker, 2 seed, 8 set
Start = các cặp cứng-lỏng (mảnh + đối tác xoay 180 độ ở offset lattice D6, tối thiểu bbox) xếp trái->phải bằng trượt tới chạm (thử 12 độ cao y), nén theo x (cụm dịch cứng, cho phép chồng lấn giữa cụm) tới mật độ khoảng 0.7, mảnh nhỏ rải ngẫu nhiên bên phải; `presep` rồi explore+compress như mặc định. 8 set: 000041, 000278, 000408, 000513, 000595, 000720, 000196, 000801 (hai set sau có UB 42 và 39; lattice tính thêm bằng code D6).
Bảng đầy đủ: `results/bench/v3_d8/e2/table_pairs.md`.
* Tất cả 32 cặp: median tỉ lệ rộng seeded/default **1.0037** (95% CI bootstrap 0.9980..1.0130), seeded hẹp hơn trong 13/32; k=2: 1.0075 (0.9980..1.0193); k=4: 1.0018 (0.9974..1.0107). **KILL (>= 0.995)**.
* Giữ cặp sau nén: tỉ lệ mảnh lớn có láng giềng cùng loại gần nhất ở góc tương đối 180±2 độ: seeded 0.140, default 0.173; offset còn trong 5 mm của offset lattice: 0.003 vs 0.002 (1776 mảnh). Tức sparrow phá cấu trúc đã cho.
* Số lần cải thiện: seeded median 194 nghiệm khả thi vs default 271; thời điểm cải thiện cuối ~0.97-0.99 T cả hai.
* Hình: `results/bench/v3_d8/set_000278_k2_s0_pairs_{seeded,default}.png` (và set_000041).

## Tổng hợp quyết định (GO nếu median <= 0.98, KILL nếu >= 0.995)
| thí nghiệm | n cặp | median tỉ lệ | CI 95% | hẹp hơn | quyết định |
|---|---|---|---|---|---|
| E2 seed cặp lattice (k=2,4) | 32 | 1.0037 | 0.9980..1.0130 | 13/32 | KILL |
| E3 cặp cứng, share>=3%, hull (k=2,4) | 32 | 1.0105 | 1.0036..1.0245 | 7/32 | KILL |
| E3 cặp cứng, share>=8%, hull (k=2) | 16 | 0.9958 | 0.9794..1.0127 | 10/16 | KILL (sát ngưỡng, mean 1.011) |
| E3 cặp cứng, share>=3%, mrr (k=2) | 16 | 1.0207 | 0.9980..1.0339 | 6/16 | KILL |
| E4 cột cứng D10 (k=4/5, 3 set) | 6 | 1.0323 | - | 0/6 | KILL |
| E5a cụm nhỏ <3% (k=2) | 16 | 1.0164 | 1.0100..1.0306 | 1/16 | KILL |
| E5a cụm nhỏ <8% (k=2) | 16 | 1.0395 | 1.0255..1.0602 | 0/16 | KILL |
| E5b cặp cứng + cụm nhỏ (k=2) | 16 | 1.0340 | 1.0231..1.0750 | 0/16 | KILL |

Bảng chi tiết: `results/bench/v3_d8/e3/table_*.md`, `e4/table.md`, `e5/table_*.md`.

## E3: cặp cứng (mảnh + đối tác xoay 180 độ) làm một item
Cặp: offset d nằm trên biên vùng no-fit N = Pb (+) Pb (Pb = mảnh nở 0.502 mm, khe thật 1.004 mm), chọn d tối đa hóa 2A / diện tích bao lồi (hoặc / hình chữ nhật xoay nhỏ nhất); nối hai mảnh bằng cầu rộng 0.5 mm qua khe, lấy exterior (lỗ nhỏ bị lấp). Meta-polygon hợp lệ; tỉ lệ diện tích meta / (2A) = 1.0000 (median), max 1.0001. Instance tổng hợp chạy `blk batch --k 1`, mở rộng về mảnh gốc và kiểm chính xác bằng shapely trên polygon gốc.
Độ gọn cặp (47 loại share >= 3%, `e3/pair_compactness_hull.md`): hull ratio mảnh đơn median 0.904, cặp tốt nhất 0.900 (cặp tốt hơn đơn ở 18/47 loại); mrr ratio đơn 0.731 -> cặp (chọn theo mrr) 0.803.
Vì sao thất bại: (1) cặp 180 độ không gọn hơn mảnh đơn theo bao lồi (0.900 vs 0.904), nên không có "mảnh to đặc hơn" để xếp; (2) meta-item to làm sparrow mất bậc tự do xoay từng mảnh, số item ít nên nén kém: nhiều set tệ hơn rõ (000196 k=2: 383 vs 333 mm ở seed 0; 000041 k=2: 469 vs 445); (3) k=4 gần hòa (1.0045) vì nhiều item hơn, nhưng không hơn default. Cầu 0.5 mm không làm hao diện tích; nguyên nhân không nằm ở biểu diễn.

## E4: cột cứng full-height (D10), orientation {0}
Thêm `--fixed-prefix col_` (`BlockSpec.fixed_prefix`, mặc định None): item có id bắt đầu bằng tiền tố chỉ cho góc {0}. Chỉ 3 set trong dev50 có loại 'same' với rho_D10 >= 0.88, share lớn và đủ bản sao: 000468 (k=4, 1 cột 12 mảnh, fill outline 0.930), 000173 (k=4, 1 cột 15, 0.981), 000101 (k=5, 1 cột 13, 0.977); các set còn lại của 8 set không có loại đạt 0.88 (000041 có loại nhỏ share 2-4% với cột 62/25/14 mảnh nhưng q*k không tới m). Với k nhỏ mỗi khối chỉ có **1 cột**, nên sparrow không có cột kề nhau để lồng vào nhau (phần mà D10 đo mật độ 0.88-0.89 dựa vào) và item chỉ là một mảnh khổng lồ không xoay: rộng 1.032x default (0/6 hẹp hơn), outline cột lãng phí 10.7k-53k mm2. Kết luận hẹp: thí nghiệm này không kiểm được giả thuyết "nhiều cột lồng nhau"; cần k lớn (~13-15 bộ, vượt khả năng khối hiện tại) hoặc kiến trúc khác (compose các cột ở mức DP).

## E5: gom mảnh nhỏ thành cụm cứng
Cụm = các loại share < thr của MỘT bộ, nén bằng `blk` k=1 (20 s, 2 worker) trong dải cao H in {150,250,400} mm, chọn fill hình chữ nhật (diện tích mảnh / (rộng x H)) cao nhất, outline = hợp các mảnh nở 0.5 mm, đóng 3 mm, lấp lỗ (chứa mọi mảnh), khối có k bản sao cụm. Fill (bbox / outline) theo set, thr 3%: 000278 0.88/0.91, 000595 0.84/0.90, 000041 0.85/0.89, 000408 0.81/0.85, 000513 0.39/0.92, 000720 0.82/0.96, 000196 0.82/0.90, 000801 0.86/0.88; thr 8%: 0.77/0.85, 0.89/0.93, 0.88/0.91, 0.83/0.88, 0.50/0.52, 0.85/0.85, 0.83/0.92, 0.66/0.66 (`e5/table_*.md`, `cluster_*` trong results.jsonl, diện tích lãng phí 0.6k-7.9k mm2 mỗi cụm cho thr 3%).
Kết quả: E5a thr 3% 1.0164 (1/16 hẹp hơn), thr 8% 1.0395 (0/16), E5b 1.0340 (0/16). Đúng dự đoán của D2: cụm đã nén riêng đạt fill 0.8-0.9 nhưng khi bó lại thì mất phần "đi nhờ" vào các hố giữa mảnh lớn, và cụm hình khối cứng phải xếp như một mảnh to (mất 1.6% với thr 3%, 4% với thr 8%). Thời gian dựng cụm (3 x 20 s mỗi set) không được tính vào T của E5, tức E5 còn được ưu ái, mà vẫn thua.

## Kết luận
Không hướng nào trong E1-E5 đạt GO; tất cả KILL (median 0.996-1.040). Điểm chung đo được: sparrow xóa cấu trúc đều đặn nếu để nó tự do (E1/E2: giữ offset cặp 0.3%), nhưng khi cấu trúc được đóng cứng (E3-E5) thì mất bậc tự do và tổng thể kém hơn khoảng 0-4%; mảnh đơn lẻ tự do hóa ra gọn tương đương cặp (hull 0.904 vs 0.900). Lattice D6 0.92 chỉ có ở vô hạn; trong dải cao 1500 với số bản sao 8-20 lattice cắt chỉ đạt 0.48-0.61.

## Giới hạn
* Máy dùng chung (load 12-50): throughput dao động; các nhánh chạy xen kẽ / liên tiếp cùng điều kiện nhưng không đảm bảo tuyệt đối công bằng. E3/E5 và default không chạy xen kẽ trong cùng phút (default lấy từ E2 chạy trước).
* Start E2 mật độ ~0.7 (cụm chồng lấn) là lựa chọn riêng; cặp E2 và E3 chỉ dùng D6 lattice offsets / NFP biên lấy mẫu mỗi 1.5-8 mm.
* E4 chỉ có 3 set, 1 cột / khối; E3 th8 và th3mrr chỉ k=2; E5 chỉ k=2.
* Lattice D6 cho hai set mới (000196, 000801) tính lại bằng code D6 (`lattice_extra.py`).
* `kas/target_e4` (build có `--fixed-prefix`) không commit.
