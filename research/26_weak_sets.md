# Kéo nhóm util thấp lên được bao nhiêu?

Ảnh chụp 23/12. Phân tích chính dùng đúng dev-50 trong 62 hàng đầu của results/bench/int100_t300/bundle/progress.tsv, 300 s, 5 luồng. Mọi hàng khớp n trong .val.json, valid, diện tích đa giác khớp nA. So với M9 100 s, 8 luồng chỉ để đo thay đổi thực tế giữa hai lần chạy. Chưa tách tác dụng của ngân sách, thuật toán và nhiễu.

## Tác động lên trung bình

Dev-50 tăng 0,820675 → 0,838522. Trong 10 file thấp nhất **trước khi đổi cấu hình**, 583, 549, 720, 287, 795, 888, 809, 408, 459 tăng một bộ, 227 giữ nguyên. Nhóm này đóng góp 0,012556 trên 0,017846 tăng thêm, khoảng 70,4%. Xếp hạng theo lần chạy đầu có thể chịu hồi quy về trung bình. Chưa có cơ sở dự báo tỷ lệ thành công tương tự ở nhóm mới.

Xếp hạng lại theo V3-INT, trung vị 0,83979, cao nhất 295 đạt 0,90872. Với file i, thêm một bộ làm tăng trung bình A_i/(50×9.000.000). Kịch bản giữ nguyên các file ngoài nhóm:

| Kịch bản số học | 10 thấp nhất | 20 thấp nhất |
|---|---:|---:|
| Mỗi file thêm một bộ | 0,84905 | 0,85921 |
| Đưa trung bình nhóm bằng 10 file cao nhất | 0,85134 | 0,86015 |
| Gán cho từng file điểm của 295 | 0,85906 | 0,87559 |
| Cận diện tích có xét khe 1 mm | 0,86843 | 0,89603 |

Hai dòng giữa chỉ là mốc so sánh liên tục, không đảm bảo số bộ nguyên. Cận cuối dùng floor(6001×1501/B_i) bộ, B_i là diện tích các mảnh mỗi bộ sau nở 0,5 mm, xấp xỉ bằng buf_area trong sets.csv. Đây là cận lạc quan bỏ qua hình dạng còn lại. Do đó cần tăng cả ở nhóm giữa để nhắm 0,90.

## Yếu chỗ nào?

![Ba layout](../results/dataset_analysis/weak_layouts.png)

Chia tấm thành phần có vật liệu, đuôi sau xmax và vùng trống bên trong dải đã dùng. Vùng rộng là phần còn lại của vùng trống sau co rồi nở bằng đĩa bán kính 20 mm, cắt lại theo vùng trống gốc. Có thể lọt đĩa chưa chắc lọt mảnh cần thêm. Các tỷ lệ tính trên toàn tấm.

| Nhóm V3-INT | Util | Đuôi | Trống rộng | Khe còn lại | Điểm % thêm mỗi bộ trên file |
|---|---:|---:|---:|---:|---:|
| 10 thấp | 80,61% | 1,34% | 3,78% | 14,28% | 5,26 |
| 30 giữa | 83,88% | 0,22% | 1,92% | 13,98% | 5,38 |
| 10 cao | 87,01% | 0,09% | 0,27% | 12,62% | 3,62 |

Khoảng cách thấp–cao 6,41 điểm gồm 3,51 điểm vùng rộng, 1,24 điểm đuôi và 1,65 điểm khe còn lại, sai số do làm tròn. Đây là phân rã diện tích, không đo hiệu quả của thao tác chèn. Trên 556 file M9, nhóm 111 thấp so với 111 cao có 12,29 và 24,51 bộ/file, một bộ giá trị 7,30 và 3,93 điểm. Chênh lệch kích thước bộ quan trọng khi so hai cực trị.

## Phân loại theo việc cần làm

E là số mm dư nhỏ nhất ghi nhận cho đúng n+1 của n cuối. LP và compact là kết quả thử nén. B là ước tính trước khi hoàn tất phase B, không phải số dư tối ưu. Không lấy E của n làm E của n+1. Với E dương, tỷ lệ cần giảm trên phương án đó là E/(6000+E).

| File | Util → thêm một bộ (%) | E mm | Nguồn | Trống rộng (%) | Ưu tiên thử |
|---|---|---:|---|---:|---|
| 227 | 79,22 → 85,31 | 27,88 | compact | 2,65 | Kiểm tra lỗi load plan, giữ worker chạy nếu load thất bại |
| 441 | 79,71 → 83,33 | 192,21 | B | 5,31 | Đổi cấu trúc, thử S3 và mở góc chọn lọc |
| 596 | 80,05 → 85,39 | 302,26 | B | 6,41 | Thay cụm láng giềng quanh lỗ lớn, đo ở cấp block |
| 621 | 80,30 → 85,32 | 24,80 | LP | 3,52 | Nén kết hợp dịch và xoay |
| 232 | 80,60 → 87,32 | 138,49 | B | 5,82 | D22, cần giảm khoảng 2,26% trên plan |
| 438 | 80,87 → 87,61 | 141,01 | B | 6,64 | D22, thử thay cả nhóm mảnh cạnh lỗ |
| 021 | 81,01 → 85,06 | 6,10 | LP | 1,98 | D21 thử tinh chỉnh cuối |
| 422 | 81,22 → 87,47 | 141,08 | B | 1,73 | Ít lỗ rộng, thử mở góc ở chuỗi tiếp xúc dài |
| 513 | 81,45 → 85,97 | 132,28 | B | 2,66 | Đo lại plan, thử thay cặp láng giềng |
| 847 | 81,63 → 85,92 | 1,80 | LP | 1,10 | D21 thử tinh chỉnh cuối |

**Thứ tự chạy.** D21 trên 847, 021, 705 (thuộc nhóm giữa, còn 7,77 mm), 621, 227. Nếu cả năm thắng và không mất bộ nơi khác thì trung bình tăng khoảng 0,00467. D22 đã chọn 232, 438, 422, 441 để sàng lọc. Thêm 596 làm ca khó với nhiều lỗ rộng. So tại cùng 300 s, 5 luồng, đảo thứ tự, 2 seed. Ghi E trước và sau nén, n cuối, số bộ mất và wall. Với 227, log 14 block dư 47,8 mm trước nén rồi lỗi load, thoát ở 220,16 s, còn gần 80 s so với 300. Dư 27,88 mm sau fallback tương đương 1,99 mm/block nếu chia đều và mép không đổi. Ưu tiên tránh kết thúc sớm, chưa biết sửa load có giúp thêm bộ không.

**Mở rộng.** 12 file ngoài dev-50 trong snapshot có 048, 015, 083 thấp nhất toàn 62. 015 và 083 còn 37,5 và 68,8 mm sau LP, thêm một bộ được 86,27% và 88,45%. 048 có 7,21% lỗ rộng, dư 203,48 mm đầu phase B. Dùng các file đã xem làm chẩn đoán. Đánh giá cuối trên tập tách riêng, chọn nhóm bằng đặc trưng sớm trong lượt chạy thay vì danh sách id.

Tái lập từ gốc repo với .venv/bin/python experiments/analysis/weak_sets.py rồi .venv/bin/python experiments/analysis/weak_layouts.py. Bảng chi tiết ở results/dataset_analysis/weak_sets62.csv. Ba file 720, 795, 801 kết thúc ngay sau khi recompress thành công nên chưa có E tiếp theo.
