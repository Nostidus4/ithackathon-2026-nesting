# V3-D8: khởi tạo (warm start) bằng lattice cho bộ nén khối (kết quả tạm, E1 + E2)

Issue #18, nhánh `algo/v3-d8-lattice-seed`. Mọi số dưới đây đều đo thật; E3/E4/E5 ghi ở các mục sau khi chạy xong.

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

## Giới hạn
Máy dùng chung (load 12-50) nên throughput thay đổi, nhưng hai nhánh chạy xen kẽ cùng điều kiện; start E2 mật độ ~0.7 (cụm chồng lấn) là lựa chọn của tôi, có thể khác một start "đúng" khác.
