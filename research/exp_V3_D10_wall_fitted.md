# V3-D10: wall-fitted column pattern per type + composer theo x

Issue #23. Mọi số do `experiments/v3_d10/` chạy; dữ liệu thô `results/bench/v3_d10/`. Nhãn [M] = đã đo, [H] = giả thuyết.

## Phương pháp
- `pat.py`: cột = chồng dọc của motif (1 mảnh, hoặc cặp P(th)+P(th+180) tiếp xúc theo hướng phi) trong [0,1500], tiếp xúc dọc bằng sphere tracing (khoảng cách 1-Lipschitz nên không bao giờ lấn); cột kề = cùng cột / xoay 180 + dịch s (mảnh vượt biên bị bỏ); pitch x bằng first-contact + quét "nested" bước 3 mm xuống một bề rộng mảnh. Quét th: 14 góc căn bbox + lưới 6 độ, phi trong {-, 0,45,...,315}; proxy (cột đơn + cột xoay 180, s=0) -> top 50 -> 3 shift -> top 4 tinh chỉnh +-3 độ .. +-0.1 độ. Mọi khoảng cách tính trên đa giác gốc, GAP 1.002.
- Chưa làm (so với brief): band nửa chiều cao (c), motif cặp theo mã D6 lattice, cột cuối khác hướng. [M] không chạy.
- `phase1.py`: 346 loại (share >= 2%, 50 set dev50), 346/346 được dựng 3 chu kỳ và kiểm: min dist >= 1.002 mm, nằm trong [0,1500] (cột `verified`).
- `phase2.py`: composer: vùng cột cho mỗi loại (N = n*q mảnh, cột cuối cắt bớt từ trên), thứ tự/xoay 180 vùng thử mọi hoán vị (<=3 vùng) + seam nested first-contact, phần còn lại qua `blk batch` (k=2,3,4, T=60, 2 workers x 2 jobs, instance tạm `v3d10_*.json` đã xóa), DP chọn tổ hợp k, tìm n lớn nhất có chiều dài <= 6000. Xuất định dạng chính thức, kiểm bằng `kas validate` và `nesting.validate`.

## Phase 1 [M]
rho_col theo lớp share (mật độ chu kỳ trên chiều cao 1500):
| share | #loại | mean | p10 | p90 |
|---|---|---|---|---|
| 2-5% | 84 | 0.891 | 0.849 | 0.935 |
| 5-15% | 139 | 0.864 | 0.815 | 0.915 |
| 15-30% | 89 | 0.833 | 0.800 | 0.877 |
| >=30% | 34 | 0.830 | 0.800 | 0.876 |
Median 0.856; 111/346 >= 0.88. util_est = 1/(sum share/rho + rest/0.83): trung bình 0.841 (mọi loại lớn), 0.849 (chỉ loại rho>=0.84), 0.846 (>=0.86); >=0.87: 2 set, >=0.89: 0 set. So với mật độ baseline 0.836: tối đa +1.3 điểm, chưa tính seam, đuôi, phần còn lại. Bảng chi tiết `results/bench/v3_d10/phase1e_table.txt`.

## Phase 2 [M] (T=60 cho khối còn lại, seed 0; n_base/UB từ dev50.json)
| set | n_base | n_new | UB | length | kas valid | py valid | cấu hình |
|---|---|---|---|---|---|---|---|
| 000468 | 24 | 23 | 29 | 5894 | yes | yes | thr .84 (iter1, 4 cột) |
| 000445 | 24 | 22 | 28 | 5945 | yes | yes | thr .84 (iter1, 4 cột) |
| 000801 | 34 | 30 | 39 | 5768 | yes | yes | thr .84, 6 cột |
| 000101 | 30 | 26 | 35 | 5695 | yes | yes | 5 cột |
| 000648 | 21 | 18 | 25 | 5894 | yes | yes | 7 cột |
| 000681 | 28 | 24 | 33 | 5853 | yes | yes | 6 cột |
| 000173 | 19 | 18 | 22 | 5677 | yes | yes | 3 cột |
| 000892 | 20 | 18 | 23 | 5431 | yes | yes | 3 cột |
| 000110 | 18 | 17 | 21 | 5894 | yes | yes | 7 cột |
9 set (không phải 20: máy quá tải, mỗi set ~4-8 phút; dừng chủ động). n_new < n_base trên 9/9 set; mean util 9 set: new thấp hơn baseline ~0.07-0.08 (7 set của lần 2: 0.7486 vs 0.8379); portfolio max(new, base) = baseline, tức không có set nào thắng.
Đối chứng (gain-mode: không loại nào đủ lợi nên chỉ còn khối blk, cùng pipeline): 000445 23 (base 24), 000468 24 (24), 000801 34 (34), 000101 30 (30) -> pipeline composer + blk thuần ngang hoặc -1 baseline; phần mất ở trên do vùng cột.

## Phân tích tổn thất [M] (`diag.py`, set_000445 và 000468, lần 1)
Chiều dài thực của vùng so với lý tưởng N*A/(rho*1500): set_000445 piece1 2662 vs 2242 (+420), piece0 415 vs 348, piece3 967 vs 968, piece5 375 vs 279; tổng dư ~583 mm (~10% chiều dài). set_000468: +236, +167, +21, +112 = 536 mm. Nguyên nhân: lượng tử hóa cột. Một cột (pitch 150-960 mm) chứa 10..66 mảnh; N = n*q mảnh không chia hết nên cột cuối nửa trống vẫn chiếm trọn pitch (ví dụ piece1: 44 mảnh = 4.4 cột x 510 mm). Kỳ vọng lãng phí ~0.5 cột/loại, lớn hơn mức lợi (rho 0.86 so với 0.83 chỉ cho ~3.5%). Phần còn lại (blk, kit rút gọn) cũng không rẻ hơn kit đầy đủ (control = baseline -1 đến 0).
Gain-mode (loại chỉ thành cột nếu chiều dài vùng < N*A/(0.83*1500) - 20 mm tại n_base+1): 0 loại đạt ở 4 set thử (gain -22 .. -662 mm).

## Kết luận
Hướng này, với họ pattern đã dùng, không thắng baseline: mật độ cột lớn (share >= 15%) chỉ ~0.83 (= mật độ baseline), loại nhỏ đạt 0.86-0.93 nhưng lượng tử hóa cột và seam ăn hết (~10%). Chưa thử (có thể thu hồi một phần): lấp lỗ ở cột cuối và đầu vùng bằng mảnh nhỏ (exact greedy), chọn n theo cột chẵn, cột cuối xếp lại thành dải hẹp, band nửa chiều cao. [H] mức thu hồi tối đa bằng ~ toàn bộ 0.5 cột/loại nhưng nhỏ hơn dư ~10% hiện tại chỉ khi lấp lỗ gần hoàn hảo; để thắng baseline cần thu hồi > ~7 điểm trong số ~10%, khó.

## Lệnh
`phase1.py OUT.jsonl` (4 process); `report1e.py`; `run2.sh THR set...` (THR>0: ngưỡng rho; THR<0: gain-mode, -THR = mật độ phần còn lại giả định); `diag.py SET TAG`; `render.py SET...`.

## Hạn chế
Một seed, T=60 cho blk, 9 set (không đủ 20), không có hole-fill, không band nửa chiều cao, thứ tự vùng chỉ hoán vị khi <= 3 vùng, baseline n lấy từ dev50.json (kas M9 T=100) nên so sánh không cùng ngân sách đuôi với composer.
