# V5-bands: làn theo loại mảnh lớn chạy dọc chiều dài tấm (offline, chỉ số tổng hợp)

Ngày 24/12/2026. Nhánh `exp/v5-bands`. Scripts: `experiments/analysis/type_bands.py`, `experiments/analysis/type_lanes.py`.
Bảng: `results/dataset_analysis/type_bands.csv`, `type_lanes.csv`. Không ghi toạ độ mảnh. Không sửa solver.

## Câu hỏi
M2 xếp mỗi loại mảnh lớn thành một đoạn lưới đôi nối tiếp nhau theo x; mỗi đoạn có đầu răng cưa 300-380 mm và các hao phí
đó cộng dồn (550-920 mm). M2 ghi "chưa tính: type bands along x". Nếu mỗi loại nằm trong một làn ngang chạy hết 6000 mm
thì đầu răng cưa nằm cạnh nhau thay vì nối tiếp. Cách đó có cho thêm bộ không?

## Tiêu chí dừng (đặt trước khi chạy)
KILL nếu không set nào trong 5 set (596, 227, 232, 441, 295) đạt n_solver + 1 khi mảnh nhỏ tính ở 0.65 lần diện tích và
phải đạt mật độ <= 0.80 trong phần diện tích trống.

## Phương pháp
- Mẫu lưới từng loại: chạy lại `large_density_constructive.py` (30 lưới tốt nhất mỗi loại; mật độ khớp bảng M2).
- `type_bands.py`: một làn cho mỗi loại. Làn = m hàng con liên tiếp của lưới đã xoay cho chu kỳ nằm ngang; đếm chính xác số
  mảnh nguyên trong [0, L] (đầu răng cưa tính đủ); DP min-plus theo ngân sách chiều cao chọn một phương án mỗi loại.
- `type_lanes.py`: tổng quát hơn. Tấm chia thành 2-6 làn, mỗi làn chứa một dãy đoạn của các loại khác nhau; MILP (HiGHS)
  chọn chiều cao làn và số mảnh từng đoạn, sau đó kiểm lại bằng độ dài nguyên chính xác.
- Mọi dòng dưới đây đã dựng đa giác thật và kiểm từng cặp bằng shapely: đủ số mảnh, 0 vi phạm, khoảng cách >= 1.0007 mm.
- `need_small` = n x diện tích mảnh nhỏ / diện tích trống: mật độ mảnh nhỏ phải đạt trong phần trống. Mảnh nhỏ KHÔNG được
  xếp thật; đây là kế toán diện tích.

## Kết quả
| set | n solver | một làn/loại: n chỉ mảnh lớn | nhiều đoạn/làn: n chỉ mảnh lớn | need_small tại n solver (x0.65) | n solver + 1 |
|---|---|---|---|---|---|
| 596 | 15 | 13 | 15 | 1.114 (0.724) | mảnh lớn không vừa |
| 227 | 13 | 12 | 13 | 1.162 (0.756) | mảnh lớn không vừa |
| 232 | 12 | 15 | >= 16 (chạm trần tìm kiếm) | 0.821 (0.533) | vừa; need_small 1.057 (0.687) |
| 441 | 22 | 19 | 21 | mảnh lớn không vừa ở 22 | không vừa |
| 295 | 33 | 32 | 33 | 3.512 (2.283) | mảnh lớn không vừa |

- Mật độ mảnh lớn trên phần diện tích đã dùng: 0.76-0.80 ở mọi phương án, không hơn mức 0.79-0.83 của solver khi chỉ xếp
  mảnh lớn. Lệch chiều cao giữa các làn và đầu đoạn ăn hết mật độ thân lưới 0.83-0.91.
- Ở chính số bộ của solver, mảnh nhỏ phải đạt mật độ > 1.0 trong phần trống trên 596, 227, 295: không thể.
- 232 là set duy nhất qua tiêu chí theo câu chữ (0.687 ở n = 13), nhưng mảnh "nhỏ" ở đó chiếm 42 % diện tích bộ và cần mật
  độ 1.057 nếu không áp hệ số 0.65. Hệ số 0.65 lấy từ layout của solver (D2), không có cơ sở cho thân lưới.

## Kết luận
**KILL.** Xếp theo làn không tạo ra bộ thứ n+1 trên set nào một cách đáng tin; trên 4/5 set, riêng mảnh lớn đã không vừa
n+1. Lượng tử hoá chiều cao làn (M2 đã dự đoán "chỉ 5-8 hàng vừa") là nguyên nhân chính.

## Giới hạn
- "Không vừa" là trong mô hình đã cắt tỉa (30 lưới mỗi loại, tối đa 6 làn, 80 chiều cao ứng viên, giới hạn thời gian MILP),
  không phải chứng minh. Một lần chạy 596 với 140 chiều cao dừng ở n = 14 do hết giờ; bản 80 chiều cao giải tới tối ưu ra 15.
- Các làn tách nhau bằng hộp bao (không ăn khớp giữa hai làn); lưới được tối ưu cho dải 1500 mm, không phải cho làn hẹp.
- Rà soát độc lập `type_bands.py`: không có lỗi làm sai kết quả; một thiếu sót làm mô hình hơi bi quan (không liệt kê hàng
  con có chỉ số âm, thêm 5-10 % phương án, không đổi kết quả trên 596 và 227 khi thử).
- Một seed tìm lưới; 5 set.

## Lệnh
```
export M2_TMP=results/bench/v5_bands/ld
for i in 596 227 232 441 295; do python experiments/analysis/large_density_constructive.py --inst $i --workers 5; done
python experiments/analysis/type_bands.py --inst 596,227,232,441,295 --workers 5
python experiments/analysis/type_lanes.py --maxh 80 --tlim 90   # lần chạy cuối; mặc định của script là --maxh 36
```
