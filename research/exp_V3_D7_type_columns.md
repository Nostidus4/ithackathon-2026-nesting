# V3-D7: type-column composer (lattice regions) và trần của band layout

Trạng thái: prototype dừng sau bước kiểm tra trần (theo chỉ đạo của orchestrator: trần < 0.88 thì không dựng tiếp layout đầy đủ). Mọi số bên dưới do script trong `experiments/v3_d7/` chạy ra; log ở `results/bench/v3_d7/`.

## Iter0 (negative baseline): cột full-height theo từng loại [M]
`experiments/v3_d7/composer.py` (`compose`), `iter0.py`. Mỗi loại có area share >= 3% (và có kết quả D6) được cắt từ lattice đôi (lattice của D6, quét góc 1 độ + góc căn trục, offset 8x8..24x24 rồi tinh chỉnh) thành vùng cao 1500 với số mảnh đúng n*q_t, chiều rộng nhỏ nhất; các vùng trượt cứng sát nhau (gap 1.001 mm, `slide_left`); loại nhỏ đóng bằng `blk batch` (k=1, quantity nhân n, T=20 s) rồi trượt vào cuối. Tại n = n_base (dev50.json), chưa validate vì chiều dài đã vượt 6000:

| set | n_base | UB | chiều dài cần | tỉ lệ so với 6000 |
|---|---|---|---|---|
| 000041 | 27 | 32 | 6789 | 1.131 |
| 000159 | 29 | 34 | 6716 | 1.119 |
| 000278 | 19 | 21 | 7035 | 1.173 |
| 000408 | 16 | 20 | 6332 | 1.055 |
| 000513 | 18 | 22 | 6678 | 1.113 |
| 000595 | 14 | 16 | 6767 | 1.128 |
| 000621 | 16 | 19 | 6591 | 1.098 |
| 000705 | 21 | 25 | 6827 | 1.138 |
| 000720 | 9 | 11 | 6380 | 1.063 |
| 000883 | 12 | 14 | 6489 | 1.082 |

Phân rã (xem `iter0.log`, ví dụ set_000041): mật độ vùng hữu hạn 0.66-0.77 so với 0.90-0.96 của lattice vô hạn; seam (độ chồng sau khi trượt) gần 0 (0-50 mm trên mỗi seam) tức biên ragged không khớp nhau; dải loại nhỏ đạt 0.80-0.86. Nguyên nhân chính: lattice xoay tuỳ ý chỉ giữ 2-3 hàng trong 1500 mm nên hao 15-25% ở hai mép trên/dưới. `filler.py` (lấp lỗ bằng raster FFT + kiểm tra shapely) viết xong nhưng chạy quá chậm (> 6 phút một set) và bị bỏ khi đổi hướng; chưa có số.

## Hướng band (hàng dọc theo trục x) và trần [M]
`ceiling.py`: với mỗi loại lớn, mỗi lattice (double và single của D6), 4 vector chu kỳ a (v1, v2, v1-v2, v1+v2) xoay về trục x, mỗi chiều (flip 180), band m hàng cao H(m) = (m-1)*cell/|a| + E (E = bề cao y của một hàng, gồm cả mảnh xoay 180), mật độ band rho = m*nper*A / (|a| * (H+1)) (1 mm gap giữa các band chồng), H <= 1500. Loại nhỏ (<3%) lấy 0.80. Trần điều hoà (mỗi loại tự chọn m tốt nhất, bỏ qua việc tổng cao phải = 1500): mean 0.8843 so với baseline 0.8208 (`ceiling.log`).

`knap.py`: cutting-stock bằng LP + column generation (cấu hình = các band xếp chồng với tổng cao <= 1500, pricing là unbounded knapsack DP theo mm, HiGHS); loại nhỏ coi như dải 0.83 riêng. Kết quả (`knap.log`), chưa tính tổn thất đầu cuối band, seam, làm tròn số mảnh, và không tính lợi ích khớp biên giữa các band:

| set | util base | trần LP | n_max (không tính hao đầu cuối) | n_base | UB |
|---|---|---|---|---|---|
| 000041 | 0.840 | 0.840 | 26 | 27 | 32 |
| 000159 | 0.850 | 0.883 | 30 | 29 | 34 |
| 000278 | 0.864 | 0.901 | 19 | 19 | 21 |
| 000408 | 0.789 | 0.878 | 17 | 16 | 20 |
| 000513 | 0.814 | 0.851 | 18 | 18 | 22 |
| 000595 | 0.834 | 0.879 | 14 | 14 | 16 |
| 000621 | 0.803 | 0.873 | 17 | 16 | 19 |
| 000705 | 0.821 | 0.884 | 22 | 21 | 25 |
| 000720 | 0.765 | 0.877 | 10 | 9 | 11 |
| 000883 | 0.827 | 0.863 | 12 | 12 | 14 |
| mean | 0.8208 | 0.8729 | | | |

Kết luận: trần band layout (LP) = 0.873 trung bình, chưa tới ngưỡng 0.88 và còn thấp hơn mục tiêu 0.89. Số này là cận trên lạc quan (bỏ qua hao đầu cuối/seam), nên layout thực chỉ có thể thấp hơn; so với baseline chỉ hơn +0..+1 bộ trên 6/10 set, bằng ở 3 set, -1 ở set_000041. Không dựng layout đầy đủ.

## Hạn chế và chưa kiểm chứng
- Chưa có layout hợp lệ nào (iter0 vượt chiều dài), chưa có PNG; chưa chạy `kas validate`.
- Trần band bỏ qua việc khớp biên giữa hai band liền kề và mảnh nhỏ lấp phần dư; phần này có thể cộng vài điểm nhưng chưa đo.
- Loại nhỏ lấy rho cố định 0.80/0.83, chưa đo từng set; D6 chỉ có kết quả cho loại >= 3% share.
- Thời gian blk T=20 s, một seed.

## Lệnh
```
cd experiments/v3_d7; export PYTHONPATH=/Users/mac/Documents/ITHackathon/src
../../../../.venv/bin/python iter0.py   # iter0 (blk tạm v3d7_* trong data/official_repo/train/, đã xoá)
python ceiling.py; python knap.py
```
