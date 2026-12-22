# V3-D7c: audit mật độ hữu hạn của vùng lattice đôi (D6 vs D7)

Mọi số do script trong `experiments/v3_d7c/` chạy ra; log/JSON ở `results/bench/v3_d7c/`. Không sửa worktree v3-d6/v3-d7 (chỉ đọc JSON của D6).

## A. Audit
Lattice đôi của D6 (cell = mảnh + bản xoay 180, gap 1 mm) cho 5 loại (set_000408 t3, t1; set_000278 t10; set_000513 t6; set_000595 t2), `audit_a.py`, `audit_a2.py`, `audit_a.log`:

| loại | inf D6 | 6000x6000 | 12000x12000 | 24000^2 | 48000^2 | min dist (đa giác gốc, ~900 cặp) |
|---|---|---|---|---|---|---|
| 408 t3 | 0.9324 | 0.842 | 0.886 | 0.909 | 0.920 | 1.004 |
| 408 t1 | 0.9315 | 0.849 | 0.890 | - | - | 1.004 |
| 278 t10 | 0.9496 | 0.860 | 0.903 | - | - | 1.004 |
| 513 t6 | 0.9157 | 0.812 | 0.865 | - | - | 1.004 |
| 595 t2 | 0.9172 | 0.818 | 0.866 | 0.891 | 0.904 | 1.0041 |

- Mật độ D6 đúng: 2A/|v1 x v2| trùng `dens` (kiểm trực tiếp), cửa sổ lớn hội tụ về inf theo 1/L (48000: còn thiếu 1.3-1.4%). Lattice hợp lệ (min dist >= 1.004 mm, 338 mảnh/loại, kiểm bằng khoảng cách shapely giữa đa giác gốc). Chỉ kiểm lân cận quanh gốc 13x13 cell, không kiểm toàn bộ cặp xa (lattice tuần hoàn nên các cặp khác là tịnh tiến của cặp đã kiểm, nhưng cặp xa hơn 6 cell không nằm trong tập mẫu).
- Tổn thất biên có thật và lớn: ở cửa sổ 6000 mất ~145 mm bề dày hiệu dụng mỗi cạnh (1 - 0.842/0.9324 = 9.7% của cửa sổ 6000^2 / 4 cạnh).
- Kết luận A: D6 không sai. Đếm mảnh nguyên trong chữ nhật không phụ thuộc cơ sở lattice (mọi điểm lattice đều được đếm), nên bước "rút gọn cơ sở / chọn w với skew nhỏ" không đổi số đếm; chỉ góc xoay và offset quan trọng, và chúng đã quét ở dưới.

## B. Mật độ hữu hạn đúng (`finite.py`, `agg.py`)
Với mỗi loại lớn (62 loại share >= 3% có lattice đôi; D7 báo 60), quét góc 0-180 độ mỗi 1 độ + góc căn trục (v1, v2, v1+-v2 về x và y) + tinh chỉnh +-1 độ bước 0.1 độ cho 4 góc tốt nhất, offset lưới 10x10 rồi 28x28; mảnh P và bản 180 đếm độc lập (nửa cell được phép); mảnh nằm trọn trong chữ nhật (bbox, chính xác vì chữ nhật song song trục). Mật độ = n*A_loại/(Lx*Ly); trung bình theo loại:

| lớp share | #loại | inf | D6 strip 6000 | 6000x1500 | 3000x1500 | 1500x1500 | 6000x750 | 6000x500 |
|---|---|---|---|---|---|---|---|---|
| 3-8% | 21 | 0.944 | 0.878 | 0.881 | 0.852 | 0.792 | 0.845 | 0.816 |
| 8-15% | 15 | 0.936 | 0.847 | 0.848 | 0.812 | 0.745 | 0.811 | 0.737 |
| 15-30% | 20 | 0.922 | 0.813 | 0.815 | 0.767 | 0.671 | 0.770 | 0.712 |
| >=30% | 6 | 0.918 | 0.801 | 0.805 | 0.752 | 0.672 | 0.748 | 0.632 |
| tất cả | 62 | 0.932 | 0.842 | 0.845 | 0.805 | 0.730 | 0.803 | 0.746 |

Trung bình trọng số theo share từng set (chỉ các loại lớn):

| set | #loại | share phủ | util base | inf | 6000x1500 | 3000x1500 | 1500x1500 | 6000x750 | 6000x500 |
|---|---|---|---|---|---|---|---|---|---|
| 000041 | 4 | 0.91 | 0.840 | 0.909 | 0.815 | 0.776 | 0.691 | 0.795 | 0.729 |
| 000159 | 7 | 0.98 | 0.850 | 0.921 | 0.840 | 0.804 | 0.729 | 0.800 | 0.728 |
| 000278 | 7 | 0.95 | 0.864 | 0.941 | 0.840 | 0.795 | 0.700 | 0.806 | 0.747 |
| 000408 | 5 | 0.90 | 0.789 | 0.929 | 0.809 | 0.759 | 0.697 | 0.774 | 0.748 |
| 000513 | 4 | 0.97 | 0.814 | 0.922 | 0.809 | 0.746 | 0.657 | 0.773 | 0.597 |
| 000595 | 5 | 0.97 | 0.834 | 0.932 | 0.816 | 0.768 | 0.702 | 0.750 | 0.586 |
| 000621 | 6 | 0.97 | 0.803 | 0.924 | 0.817 | 0.767 | 0.677 | 0.778 | 0.756 |
| 000705 | 8 | 0.98 | 0.821 | 0.923 | 0.822 | 0.781 | 0.691 | 0.784 | 0.762 |
| 000720 | 11 | 0.97 | 0.765 | 0.931 | 0.849 | 0.809 | 0.718 | 0.773 | 0.758 |
| 000883 | 5 | 0.93 | 0.827 | 0.927 | 0.825 | 0.779 | 0.707 | 0.756 | 0.661 |

Đếm của tôi (6000x1500 trung bình 0.845) khớp strip-6000 mà D6 đã đo (0.842): D6 đã có sẵn số đúng; con số 0.649 của D7 là của `bandlay` (section có đầu/cuối band lởm chởm + chiều rộng theo n), không phải mật độ hình học tốt nhất của một loại đứng riêng. 17/62 loại >= 0.88 trên 6000x1500 (D7: 2/60), 32/62 >= 0.836.

## C. Trần theo vùng (thay cho layout thật)
Không set nào có trung bình trọng số 6000x1500 >= 0.88 (lớn nhất 0.849), nên theo tiêu chí của task không dựng layout đầy đủ. Thay vào đó đo thẳng thứ quyết định: chiều rộng nhỏ nhất w của vùng [0,w]x1500 chứa n*q mảnh của loại (`plan.py`, bisect, n = n_base và n_base+1); loại nào mật độ vùng > mật độ phần còn lại (0.836 hoặc 0.82) thì dùng lattice, phần còn lại ở mật độ cố định (không chạy blk). `plan_table.md`:
- Chỉ 2 loại lọt: set_000595 t1 (w=607, mật độ 0.914) và set_000621 t0 (w=711, mật độ 0.846). Các loại còn lại, ở độ rộng vùng tương ứng share (thường 1000-3000 mm), có mật độ vùng 0.65-0.80 < 0.836.
- Chiều dài ước lượng tại n_base: 000595 5928 (so với 5985 nếu cả kit ở 0.836; -1%), 000621 5755 vs 5763; với phần còn lại 0.82: 6032 và 5853 (tức hoà hoặc thua). Không set nào cho n_base+1 vừa 6000 (nhỏ nhất 6116, set_000621). Ước lượng bỏ qua seam, làm tròn, và giả định phần còn lại đóng được như kit đầy đủ (D7 đo kit rút gọn thấp hơn 0.01-0.03).

## D. Verdict
D6 đúng, D7 không sai về kết luận cuối nhưng con số 0.649 là sai lệch do cách thực hiện (section/đầu band); đo đúng (đếm tối ưu chữ nhật) cho 0.845 trên 6000x1500, tức hơn D7 nhiều nhưng vẫn dưới 0.932 (inf) vì tổn thất biên ~145 mm mỗi cạnh dài (mảnh dài ~ 300+ mm, chỉ 3-6 hàng trong 1500). Vùng theo loại hẹp hơn (3000: 0.805, 1500: 0.730) thấp hơn nữa. Kết luận: tổn thất hữu hạn là thật; nhóm theo loại không vượt 0.836 (hoà ở 2/10 set, thua phần còn lại), vì mật độ vùng lattice tại độ rộng tương ứng share là 0.75-0.80. Hướng này chỉ còn khả thi nếu lấp phần biên bằng mảnh khác (tức đã là mixed packing).

## Hạn chế
- Chỉ lattice đôi tốt nhất của D6 mỗi loại (không thử lattice thứ 2-3, lattice đơn); nghiệm không-lattice (biên thích nghi) không xét.
- Mật độ phần còn lại là tham số (0.836 / 0.82), không chạy `blk`; không dựng/validate layout đầy đủ (C bị bỏ do tiêu chí không đạt).
- 62 loại ở đây vs 60 ở D7 (khác ngưỡng/lọc: share >= 0.03 và double không rỗng).
- Offset: lưới 28x28 trên một cell, không tinh chỉnh cục bộ thêm.

## Lệnh
```
cd experiments/v3_d7c; export PYTHONPATH=/Users/mac/Documents/ITHackathon/src OMP_NUM_THREADS=1
PY=/Users/mac/Documents/ITHackathon/.venv/bin/python
$PY audit_a.py; $PY audit_a2.py; $PY finite.py 0 1; $PY agg.py; $PY plan.py 0 2; $PY plan.py 1 2; $PY plan_agg.py
```
