# Khởi tạo nhanh và tìm cấu trúc tốt trên KAS

Ngày 23/12. Mục tiêu là util toàn tấm trung bình, u_i = n_i A_i / 9.000.000. Các tỷ số rộng block dưới đây là phép sàng lọc. Chỉ số cuối cần chạy ghép block và kiểm nghiệm nguyên bộ trên từng file.

## 1. Kết quả chọn phương pháp

Ưu tiên S3 của D16 để đi nhanh tới layout chặt. Dùng nó trong cả giai đoạn tìm kiếm đầu. Cho giai đoạn sau, giữ một nhánh S3 và so với nhánh thả góc cho Sparrow, có và không có rot8. Chưa có bằng chứng trực tiếp rằng mở góc thắng S3 cố định. D22 đã có code thử lịch mở góc ở worktree v3-d22, commit ba191d7. Lúc xem chỉ có smoke, chưa coi là kết quả xác nhận.

Hôm trước nghi ngờ LBF yếu vì khoảng cách giữa layout đầu và cuối lớn. Khoảng cách đó đo phần việc của cả explore và compress. Muốn biết cải thiện riêng LBF có đáng giá phải so sau cùng một ngân sách. D8 seed bị phá, D18 warm explore 0,5 trung bình 0,997 so với mặc định. D16 thay cả miền góc trong quá trình tối ưu. Không thể quy toàn bộ lợi ích cho khởi tạo.

## 2. Phân tích mới từ 86 cặp trace

Với mỗi cặp cùng set,k,seed,T gọi W₀(T) là sp_width cuối của nhánh mặc định. Đặt τ = thời điểm đầu tiên trace có W(t) ≤ 1,01 W₀(T). Dùng min(τ,T) nếu không đạt, báo thêm số lần đạt. Chọn đích sau khi xem log để phân tích, khi chạy thật không biết W₀(T). Tỷ lệ t=10 s tính trên sp_width cùng thời điểm, cuối tính trên width đã chuẩn hóa. Tất cả là trung vị. So trong từng dòng vì tập và thời gian khác nhau.

| Nhánh | k, T | Số cặp | τ mặc định → thử (s) | Đạt đích nhánh thử | Rộng 10 s / chuẩn | Rộng cuối / chuẩn |
|---|---|---:|---:|---:|---:|---:|
| D16 S3 | 2, 60 | 16 | 35,27 → 6,89 | 16 | 0,9809 | 0,9910 |
| D16 S3 | 3, 120 | 16 | 65,07 → 9,60 | 16 | 0,9711 | 0,9860 |
| D17 rot8 | 2, 60 | 18 | 25,04 → 10,95 | 17 | 0,9889 | 0,9869 |
| D17 rot8 | 3, 180 | 12 | 95,88 → 40,73 | 12 | 0,9802 | 0,9924 |
| D9 poles_lo | 2, 120 | 24 | 46,17 → 33,16 | 22 | 0,9995 | 0,9912 |

D16 có 8 file × 2 seed × 2 k, bốn cặp tái dùng từ vòng sàng lọc. Ở 10 s S3 hẹp hơn mặc định cùng thời điểm 32/32. Nếu đòi bằng hoặc hẹp hơn hẳn nghiệm cuối mặc định thì đến 20 s đạt 9/16 ở k=2 và 8/16 ở k=3. Tỷ số trung vị thời gian 5,1 và 6,8 chỉ áp dụng cho đích 1%, không phải tốc độ toàn solver. Máy dùng chung và các arm D16 chạy lần lượt. D17 có một khóa lặp 445 k2 seed 2, lấy bản cuối giống script gốc. D9 dùng hai đợt xen kẽ i2 và s23. Không cộng các phần trăm cải thiện.

### Hai lần chạy cho cùng một block

Ghép lại D16 k=2 với cùng 2 × 60 s theo ngân sách danh nghĩa. F là free, S là S3, T là 42 s S3 + 18 s free compress. Lấy chiều rộng tốt hơn giữa hai seed mỗi file. Với hai nhánh khác nhau, trung bình hai cách gán seed trước khi chia cho min(F0,F1). Không chọn cách gán tốt hơn sau khi xem kết quả.

| Hai lượt | FF | FS | FT | SS | ST | TT |
|---|---:|---:|---:|---:|---:|---:|
| Trung vị trên 8 file | 1 | 0,99047 | 0,98920 | 0,98437 | 0,98415 | 0,98365 |

Chênh TT và SS rất nhỏ. So T/S theo từng cặp trong báo cáo D16 có trung vị 0,9960, CI bootstrap 0,9899–1,0046. Nếu chỉ được tích hợp một nhánh, ưu tiên S3 đơn giản. Tách tác dụng của S3 và rot8 vì v3-d22/kas/crates/sparrow/src/sample/search.rs dòng 33–34 chỉ sinh góc rot_bias khi cho phép xoay liên tục. Với S3 cố định, nhóm mảnh lớn không dùng đề xuất này.

## 3. Thử thêm bộ tạo nghiệm ngoài repo chính

D5 đã tắt tree search khi benchmark PackingSolver LS-DT. Lần này dùng binary D5 có sẵn, bật riêng tree search thường, tắt LS-DT, periodic và maximal spaces. 8 set D16, k=2, seed 0, 2 giây/set, khoảng cách 1,005. Mảnh lớn lấy 4 góc theo S3, nhỏ 0/90/180/270. Kiểm bằng geomcheck D5, cả 8 đạt. Chưa chạy validator trên tấm ghép. Tỷ số rộng trung vị so với LBF đầu 0,882, với mặc định ở 2 s là 1,040 (thắng 2/8), với S3 ở 2 s là 1,076 (0/8). So thăm dò vì máy khác thời điểm, tree dùng bbox còn trace dùng strip có padding, miền xoay mảnh nhỏ khác, thời gian khởi động khác. Chưa thử lấy output cây để warm start. Không ưu tiên thay engine.

## 4. Tài liệu đã đối chiếu

- [Song và Bennell, mục 3.2](https://eprints.soton.ac.uk/352258/1/Song%2526Bennell_JORS_final.pdf) dùng beam search trên thứ tự mảnh, phát sinh nhiều phương án. Hợp để đa dạng hóa thứ tự khi LBF bị kẹt. [PackingSolver](https://github.com/fontanf/packingsolver) là mã nguồn thử cây có sẵn, không đồng nhất với thuật toán trong bài.
- [Gardeyn, Vanden Berghe và Wauters, Sparrow](https://arxiv.org/html/2509.13329v3) mô tả khởi tạo BLF, exploration và compression. Bảng 2–3 cho kết quả mạnh trên benchmark strip với ngân sách 20 phút. Đây là lý do giữ solver làm đối chứng cho tìm kiếm toàn cục lẫn nén. Không có so sánh 1.000 bộ của nhóm trong bài.
- [Sato và cộng sự, Raster penetration map](https://www.sciencedirect.com/science/article/pii/S0377221719304837) quét toàn lưới dịch chuyển để tìm vị trí mới. Đáng mượn khi cần nhảy một mảnh qua vùng khác. D17 M7 thiên về lấy mẫu theo vùng trống, khác với tối thiểu hóa va chạm của một hình cụ thể. Kết quả trên lưới cần kiểm lại bằng đa giác thật.
- [Large neighborhood search cho irregular bin packing](https://www.sciencedirect.com/science/article/abs/pii/S0377221726005941) dùng thay đổi lớn trên phân bổ mảnh giữa nhiều bin và góc hữu hạn. Chỉ mượn ý tưởng thay đổi nhóm. Chưa có cơ sở gọi nó tốt nhất cho một strip xoay tự do.

## 5. Thử nghiệm phân biệt giả thuyết

**A. Cô lập khởi tạo.** Cùng k, seed, worker và 60 s tính cả tạo nghiệm. F = free suốt. I = chỉ dựng LBF với S3 rồi chuyển ngay sang free. S = S3 suốt. T = S3 42 s + 18 s free compress. Nhánh I cần chuyển vị trí qua đúng hệ tọa độ như D16 twostage.py, bỏ qua tối ưu trước chuyển. Giữ cùng lịch explore/compress tổng thể cho F/I. Nếu I chỉ hơn ở 2 s và S còn hơn ở cuối, đầu tư vào ràng buộc trong search. Đo thêm thời điểm chạm mức tuyệt đối theo kế hoạch DP.

**B. Thay đổi cấu trúc có mục tiêu.** Trên nhánh S tốt nhất, chỉ khi kẹt, chọn 1 mảnh lớn và 2–4 hàng xóm. Giữ phần còn lại, quét raster thô 5 mm tại 4 góc S3 để tìm vài điểm có chi phí xuyên lấn thấp ở xa vị trí cũ. Lấy tối đa 3 phương án khác nhau theo hàng xóm, đặt lại nhóm, bật separator tự do rồi nén. So với dùng cùng thời gian để restart S3. Không khóa cặp, không dùng raster để xác nhận hợp lệ. Đây là đề xuất mới, chưa đo.

**C. Đích là thêm bộ.** Với chuỗi n+1 đang dài hơn tấm E mm và block b xuất hiện m lần, mức giảm cần nhắm là E/m mm mỗi bản nếu các khối khác và offset mép giữ nguyên. Khi ghép thật phải tính lại DP và kiểm tra khoảng cách. Ví dụ 28 mm dư, 7 lần lặp cần 4 mm mỗi lần. Đổi từ S3 sang free/rot8 khi đã gần ngưỡng. Theo dõi xác suất thêm bộ trong thời gian còn lại. D13 chỉ đổi lịch đã không đạt, nên so với V3-INT cùng thời gian, luồng và seed. Tận dụng screen D22 đã viết trước khi mở rộng. Xác nhận trên file chưa dùng để chọn nhánh, ghép cặp theo file và bootstrap theo file.

## 6. Kiểm tra mốc 0,95

Đặt B là tổng diện tích từng mảnh sau khi nở bán kính 0,5 mm trong một bộ. Các phần nở của hai mảnh có nội thất rời nhau nếu khoảng cách ít nhất 1 mm. Chúng nằm trong hình chữ nhật 6001 × 1501 bao ngoài. Nếu tỷ lệ chiếm chỗ sau nở tối đa trên mọi file là ρ thì

    util trung bình ≤ mean_i [(A_i / 9000000) floor(ρ × 6001 × 1501 / B_i)].

Dùng buf_area trong sets.csv, xấp xỉ cung tròn Shapely. Trên 1.000 file, ρ=1 cho 0,95893, ρ=0,99 cho 0,94976, ρ=0,95 cho 0,90983. Giới hạn ρ là giả thiết chung, không phải mật độ trung bình. Với 0,95, chỉ riêng cận diện tích đã yêu cầu ít nhất một số layout vượt 99% chiếm chỗ sau nở. Đây là kiểm tra số gần đúng, chưa chứng minh bất khả thi. Không dùng kết quả 8 file để ngoại suy đến 0,90.

## Tái lập

Từ thư mục gốc, dùng các worktree và binary D5 hiện có. Script thứ hai chỉ đọc log có sẵn và ghi seed_structure.csv. Lưu kết quả mới ở đường dẫn khác nếu muốn giữ lần probe đầu.

    .venv/bin/python experiments/analysis/seed_structure.py
    .venv/bin/python experiments/analysis/seed_tree_probe.py > /tmp/seed_tree_repeat.jsonl

CSV lưu các tỷ số và thời gian đạt ngưỡng của từng cặp. seed_tree_probe.jsonl lưu số đo tree. Không thay đổi solver.
