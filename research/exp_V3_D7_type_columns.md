# V3-D7: type-column composer (lattice regions) và trần của band layout

Trạng thái: đã dựng layout band thật (iter1) và hybrid (iter2); cả hai thua baseline, nên dừng. (Bản đầu của file này dừng ở bước trần; orchestrator yêu cầu đo số thật.) Mọi số bên dưới do script trong `experiments/v3_d7/` chạy ra; log ở `results/bench/v3_d7/`.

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

Kết luận: trần band layout (LP) = 0.873 trung bình, chưa tới ngưỡng 0.88 và còn thấp hơn mục tiêu 0.89. Số này là cận trên lạc quan (bỏ qua hao đầu cuối/seam), nên layout thực chỉ có thể thấp hơn; so với baseline chỉ hơn +1 bộ trên 5/10 set, bằng ở 4 set, -1 ở set_000041. Không dựng layout đầy đủ.

## Iter1: layout band thật từ nghiệm LP [M]
Code: `bandlay.py` (`build_band_part`, `compose_band`), `sweep_kappa.py`, `band_all.py`, `render.py`. Mỗi cấu hình LP là một section dọc x gồm các band (hàng lattice của một loại, vector chu kỳ a nằm ngang, chọn c' giảm lệch hàng), xếp chồng theo y và trượt cứng xuống tới gap 1.001 mm, rồi các section trượt trái vào nhau; xoá mảnh thừa (bên phải), loại nhỏ vào dải `blk` (T=30 s, k=1) ở cuối. Tại n = n_base, chiều dài ước lượng (band đo thật + dải nhỏ ở mật độ 0.83; `sweep_kappa.log`, kappa=1, tốt nhất trong kappa 1/2/3):

| set | n_base | dài/6000 |
|---|---|---|
| 000041 | 27 | 1.174 |
| 000159 | 29 | 1.201 |
| 000278 | 19 | 1.247 |
| 000408 | 16 | 1.046 |
| 000513 | 18 | 1.181 |
| 000595 | 14 | 1.169 |
| 000621 | 16 | 1.196 |
| 000705 | 21 | 1.215 |
| 000720 | 9 | 1.195 |
| 000883 | 12 | 1.149 |

Không set nào vừa 6000 ở n_base, nên không có layout hợp lệ để chạy `kas validate` (0 layout nộp được). Chạy thật với blk (`band_all_s0.03.log`, 5 set đầu): phần band dài hơn nghiệm LP +19% đến +33% (ví dụ 000041: 6523 vs 5481; 000159: 7076 vs 5646). PNG minh hoạ (không hợp lệ, vượt 6000, có vạch đỏ): `results/bench/v3_d7/band_set_000041.png`, `band_set_000408.png`, `band_set_000278.png`.

Phân rã tổn thất (đo, `dbg2.py` trên set_000041/000159): mỗi band trong mỗi section mất khoảng 1.0-1.2 lần |a| theo x (đầu/cuối band lởm chởm, lệch hàng), tức 110-400 mm mỗi band; vì section chỉ dài 400-3000 mm nên mật độ band thực chỉ 0.57-0.84 (so với rho_band 0.87-0.94 trong LP). Tăng kappa (phạt đầu cuối trong LP) làm kết quả xấu hơn (ratio 1.04-1.32). Seam giữa các section lấy lại được 0-78 mm. Chiều cao còn dư sau khi xếp chồng nhỏ (section cao 1447-1500 mm). Tổng kết: mất mát đầu/cuối band (khoảng 19-33% chiều dài phần band) lớn gấp nhiều lần mức chênh trần (+5 điểm).

Mật độ thật nếu mỗi loại lớn đứng một mình trong một section dài (`single_type.py`, 60 loại, `single_type.log`): trung bình 0.649; chỉ 2/60 loại >= 0.88 (set_000595 loại 1: 0.929, set_000621 loại 0: 0.882, cả hai q=3 và |a| nhỏ); 2/60 loại > baseline util + 0.03.

## Iter2: hybrid (band cho loại rho >= 0.88, phần còn lại bằng blk k=2) [M]
Chỉ 2 set có loại đạt ngưỡng 0.88 (595 loại 1, 621 loại 0). `hybrid.py`: kit rút gọn (bỏ loại band) đóng bằng `blk batch --k 2 --t 60 --seeds 0,1`, so với kit đầy đủ cùng tham số; dài ước lượng = phần band + n/2 * w2:

| set | band x | w2 kit rút gọn (2 seed) | w2 kit đủ | mật độ k=2 rút gọn vs đủ | dài hybrid | dài kit đủ |
|---|---|---|---|---|---|---|
| 000595 (n=14) | 598 | 770 / 789 | 857 / 862 | 0.826,0.806 vs 0.834,0.829 | 5986 / 6120 | 6002 / 6036 |
| 000621 (n=16) | 682 | 661 / 666 | 729 / 735 | 0.797,0.791 vs 0.826,0.820 | 5971 / 6013 | 5829 / 5877 |

Mật độ kit rút gọn thấp hơn kit đủ khi bỏ loại đều (0.79-0.83 vs 0.82-0.83), nên hybrid hoà (595) hoặc thua (621); các set còn lại không có loại đủ ngưỡng. Ước lượng thô (không dùng DP ghép block của kas, không validate).

## Portfolio (bước 3)
max(n_base, n_band, n_hybrid) = n_base ở cả 10 set (không layout band/hybrid nào hợp lệ hoặc ngắn hơn baseline): mean util 0.8208 = baseline, W/T/L = 0/10/0.

## Kết luận
Hướng band lattice không vượt baseline: trần LP +5 điểm bị đầu/cuối band (|a| mỗi band mỗi section) và mật độ kit rút gọn ăn hết. Đề xuất không đầu tư thêm hướng này, trừ ý tưởng phụ (chưa làm): lattice chu kỳ ngắn (|a| < 150 mm) cho vài loại nhỏ-mảnh và fill phần dư bằng raster filler.

## Hạn chế và chưa kiểm chứng
- Chưa có layout hợp lệ nào (iter0, iter1 vượt chiều dài); PNG chỉ là minh hoạ layout không hợp lệ; chưa chạy `kas validate`. `band_all` bị lỗi section rỗng ở set 595 (đã sửa sau đó), nên bảng dài/6000 lấy từ `sweep_kappa.log` (dải nhỏ ước 0.83, không chạy blk); số render lại của set_000278 (7252) lệch bản `band_all` (7464) do khác phiên chạy.
- Hybrid chỉ đo 2 set, mỗi set 2 seed, ước lượng bằng n/2 * w2 chứ không chạy DP của kas.
- Trần band bỏ qua việc khớp biên giữa hai band liền kề và mảnh nhỏ lấp phần dư; phần này có thể cộng vài điểm nhưng chưa đo.
- Loại nhỏ lấy rho cố định 0.80/0.83, chưa đo từng set; D6 chỉ có kết quả cho loại >= 3% share.
- Thời gian blk T=20 s, một seed.

## Lệnh
```
cd experiments/v3_d7; export PYTHONPATH=/Users/mac/Documents/ITHackathon/src
../../../../.venv/bin/python iter0.py   # iter0 (blk tạm v3d7_* trong data/official_repo/train/, đã xoá)
python ceiling.py; python knap.py
```
