# M2 — Phân rã để quyết định giữ hay bỏ từng thay đổi

Đọc cùng [nghiên cứu M2](29_M2_search_and_learning.md). Đây là phân tích offline và thiết kế phép thử, chưa có kết quả chính thức D31/D32. Không chạy benchmark mới.

## 1. Phần nào tạo và giữ lợi thế?

Lấy hai lượt cùng file, seed, k, thời gian và số worker. Đặt d(t) = 100 ln(W_đối_chứng(t)/W_mới(t)). Dương nghĩa là nhánh mới hẹp hơn. Tách đúng bằng phép trừ liên tiếp.

    d(cuối) = d(đầu) + [d(giữa) − d(đầu)] + [d(hết trace) − d(giữa)] + [d(xuất) − d(hết trace)]

Chạy `.venv/bin/python experiments/analysis/m2_parts.py` từ gốc với dữ liệu D17 trong worktree v3-d17. Dùng bản ghi cuối nếu trùng khóa. Mốc đầu là điểm trace đầu tiên, giữa là nghiệm tốt nhất ở 50% thời gian danh nghĩa, cuối trace là chiều rộng Sparrow tốt nhất, xuất là width hình học. Tất cả D17 dùng explore_frac 0,5. Không có marker pha chính xác nên chỉ ước lượng đóng góp theo thời gian. Không đồng nhất điểm đầu với M1 hay biến chênh lệch thành hiệu ứng nhân quả.

| rot8 so với default | Đầu | Tăng tới giữa | Tăng nửa sau | Xuất | Tổng |
|---|---:|---:|---:|---:|---:|
| k=2, 60 s, 18 cặp | +0,085 | +1,101 | −0,028 | +0,007 | +1,164 |
| k=3, 180 s, 12 cặp | +2,472 | −1,709 | +0,140 | +0,002 | +0,904 |

Cả 13/13 và 9/9 cặp dẫn ở giữa vẫn dẫn khi xuất. Hai cặp khác lật kết quả muộn ở k=2. Tín hiệu đến sớm, cơ chế khác nhau theo k. Đây là đơn vị 100 ln tỷ số chiều rộng, không phải điểm util. Với D22 phải log mốc thực từng stage vì đổi góc và pha tìm kiếm không trùng giữa thời gian.

## 2. Bản đồ loại trừ

| Quyết định M2 | Bằng chứng đã có | Câu hỏi còn mở | Đo trước khi mở rộng |
|---|---|---|---|
| Chọn W tiếp theo | D17 thử bước thích nghi ở compression, D9 thay tỷ lệ thời gian | Khi explore, liệu bước 0,1% quá lớn ở đoạn cuối? | Cùng snapshot, so 1 bước với 2 nửa bước tới cùng W, cùng số eval |
| Chọn vị trí dịch khi ép | Explore dùng giữa, compression chọn ngẫu nhiên, D19 cửa sổ cuối | Chọn theo số vi phạm mới tại cùng W | Xem mục 3 |
| Sửa va chạm | D17 thứ tự, trọng số, lấy mẫu, rot8 | Phần thời gian mắc ở vài cụm hay rải đều? | D31 ghi cụm, số eval và tỷ lệ lặp trừ mốc xáo trộn |
| Chọn trạng thái để quay lại | Pool ưu tiên loss thấp | Đa dạng cụm có giúp? | Chờ D31, không làm nếu lặp <30% hoặc ngang xáo trộn |
| Đổi cấu trúc | D23 âm, D30 không đặt lại được, D32 có code | Nới có giúp riêng hay phải kết hợp swap? | Tách tương tác ở mục 4 |
| Truyền nghiệm cho M3 | D21 nén được, D22 lịch góc | Nghiệm hẹp nhất có còn tốt nhất sau nén? | Lưu 2–3 nghiệm khác hàng xóm, nén cùng lịch, đo số lần đảo hạng và lợi thế sau trừ chi phí |

Chưa thấy đối chứng riêng cho ba câu hỏi về vị trí dịch trong explore, chia đôi bước tới cùng W, và đảo hạng sau nén trên cùng block trong các tài liệu đã rà. Đây là khoảng trống trong bằng chứng nội bộ.

## 3. Phép thử mới rẻ nhất — Chọn vị trí dịch

Trong explore.rs gọi change_strip_width(next_width, None). separator.rs dùng W/2 nếu None, dịch các mảnh có tâm bên phải đi −δ. Với W mới cố định, δ=0,001W, đổi vị trí cắt chỉ thay đổi tập mảnh được dịch. Các mảnh cùng phía không đổi khoảng cách. Chỉ cần xét cặp ban đầu cách nhau ≤1+δ mm và kiểm biên.

Lấy 180 block cuối D17 (6 file × 10 cấu hình × 3 seed). Dùng polygon xuất, tâm diện tích, khe 1 mm, đếm các cặp vi phạm và mép trái/phải vi phạm sau một bước giả lập. Chọn theo số vi phạm, hòa thì lấy tổng thiếu khe nhỏ hơn. Khoảng cách polygon khi chồng lấn bằng 0 nên tổng thiếu khe không phải độ xuyên. So với trung bình đều trên 5 vị trí 20, 35, 50, 65, 80% chiều rộng.

| Cách chọn | Số vi phạm trung bình | Tổng thiếu khe trung bình (mm) |
|---|---:|---:|
| Giữa | 5,656 | 3,066 |
| Đều trên 5 vị trí | 5,757 | 3,160 |
| Ít vi phạm nhất trong 5 | 3,950 | 2,278 |

127/180 block ít vi phạm hơn giữa. Riêng rot8 là 13/18. Không block nào hết vi phạm. Lợi thế trên chính chỉ số dùng để chọn là điều dự kiến. Ảnh cuối khác trạng thái explore, hình học nội bộ dùng xấp xỉ riêng. Ít cặp hơn vẫn có thể khó gỡ hơn.

**Phép bác bỏ**. Từ các snapshot khả thi thực trong explore, cùng W và seed, so giữa, ngẫu nhiên một trong năm, và chọn ít vi phạm. Chỉ chạy separator cho vị trí đã chọn. Chia đều chi phí tính điểm vào ngân sách từng nhánh tương ứng. Đo tỷ lệ về W mới trong hạn, thời gian gồm cả lần timeout, và chiều rộng hợp lệ cuối. Nếu chỉ giảm số va chạm mà không cải thiện thời gian tới nghiệm hoặc tỷ lệ thành công, dừng. Nếu qua thì so width cuối và kit trên full plan. Không đổi D32 giữa lượt.

## 4. Tách năm nhánh D32

Chạy `python3 experiments/analysis/m2_factorial.py .claude/worktrees/v3-d32/results/bench/v3_d32/main` khi có dữ liệu. Chỉ ghép đủ A–E cùng file, seed, k, T, worker. Tính trong từng cặp rồi lấy trung bình mỗi file, bootstrap theo file. Báo cáo bổ sung, giữ nguyên tiêu chí chính đã đăng ký. Mới kiểm tra script bằng dữ liệu giả.

Đặt a,b,c,d,e = 100 ln(width) từng nhánh. Hiệu ứng nới ở mức swap mặc định là a−b, đổi ba cặp ở mức không nới là a−c, tương tác b+c−a−d. Tổng ba số đúng bằng a−d. So thêm e−d để biết kick hơn restart. Dương là cải thiện. Đây là tương phản giữa chính sách thực thi. D32 B vẫn swap mặc định một cặp, B/C/D xóa pool lúc kích hoạt trong khi A giữ pool. Nếu muốn kết luận nhân quả riêng cho nới và swap phải thêm đối chứng swap thường có reset pool và cùng quy tắc kích hoạt. E có thể restart nhiều lần. Không coi E là tái khởi động đúng một lần.

**Hai kiểm tra trước khi diễn giải** theo commit D32 dfb618b và D31 8e1c35a.

- D32 ghi regained sau khi đổi current_width sang bước tiếp chưa qua separate. Cần kiểm target trên chiều rộng vừa đạt loss=0 trước khi ép tiếp. Cờ còn ảnh hưởng lúc cho phép kick tiếp theo. Không dùng success hiện tại để kết luận đã hồi phục.
- D31 run.sh chưa truyền --orient như D32 (0.7:0,0.3:free). Khớp lịch nếu muốn suy kết quả lặp cụm sang D32. Giữ cùng binary trong từng so sánh, đảo thứ tự nhánh giữa các seed. Dùng kết quả cuối đã kiểm hợp lệ, ghi tỷ lệ kích hoạt kể cả khi không có kick.
