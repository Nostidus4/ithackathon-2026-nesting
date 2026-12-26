# Kết quả và chỗ còn yếu

Cập nhật: 26/12/2026, 14:40. Chi tiết từng thực nghiệm nằm trong issue tương ứng.

## 1. Tóm tắt

- **Gộp 11 đơn theo công thức mục 7 của đề: 88,0%** (lấy bản tốt nhất của từng đơn trong nhiều lần chạy). Một lần chạy 140 giây thường ra khoảng 87,6% trên 10 đơn nhiều cỡ.
- **Đơn cao nhất: dev3, 95,0%.** Đơn cao nhì: 282626, 90,74%.
- **Còn yếu nhất: 9968, V3207, 228, 232161.**
- Muốn tăng điểm chắc nhất lúc này: **chạy lâu hơn** và **rút ngắn cuối** (#51).

## 2. Từng đơn

Chế độ xoay tự do, không giới hạn, mọi kết quả đều qua bộ kiểm tra độc lập. "Thường" là trung bình các lượt 140 giây trên máy 8 nhân (Modal): 22 lượt cho 4 đơn 228, Z80252, 44720, 232161, và 4 lượt cho 6 đơn còn lại; có lẫn vài biến thể thuật toán, chênh nhau rất ít. "Phí" là số mét vải thừa ở bản tốt nhất.

| Đơn | Thường | Tốt nhất | Phí (m) | Yếu ở đâu |
|---|---|---|---|---|
| 9968 | 84,2 | 84,63 | 118,6 | Rập rất lõm (10,9%), khổ vải chỉ 1390 mm. Các sơ đồ không đều: 40 lớp đạt 85,8% nhưng 23 lớp chỉ 83,2% |
| V3207-BLUE | 84,6 | 84,91 | 106,7 | Rập lõm nhất (12,2%). Mọi sơ đồ đều quanh 85%, nên khó do hình dạng, không do chọn sai tỷ lệ cỡ |
| 228 | 85,6 | 86,50 | 93,6 | Thân sau (BK, BK-DX) để hở nhiều. Kết quả thay đổi nhiều giữa các lần chạy, hưởng lợi rõ khi chạy lâu |
| 232161 | 86,4 | 87,08 | 88,9 | Có sơ đồ đạt 88,4% nhưng sơ đồ nhiều lớp nhất (146 lớp) chỉ 86,5% |
| PPJ-QJM-002-100CT | 87,7 | 87,88 | 82,5 | Ít chi tiết (14), có chi tiết rất dài. Sơ đồ 2 bộ chỉ 83,7% |
| 54304 | 88,1 | 88,43 | 78,2 | Rập ít lõm nhưng ít chi tiết nhỏ để lấp khe. Thấp hơn mức hình dạng gợi ý khoảng 1,5 điểm |
| IN51 | 89,6 | 90,01 | 67,0 | Một sơ đồ 27 lớp chỉ 88,2%, các sơ đồ khác trên 90% |
| 44720 | 89,6 | 90,17 | 65,7 | Đồng đều, tốt so với hình dạng. Cần bàn dài (sơ đồ 8 đến 12,5 m) |
| Z80252 | 90,0 | 90,41 | 63,9 | Đồng đều |
| 282626 | 90,4 | 90,74 | 61,4 | Đồng đều, tốt so với hình dạng |
| dev3-105-pcs | 94,7 đến 95,0 | 95,0 | 2,0 | Vừa sửa lỗi dừng sớm (trước đó 62,3%) |

## 3. Yếu ở đâu, nên sửa gì

1. **Rập lõm** (nách, cổ, đáy quần). Tương quan giữa độ lõm và hiệu suất là -0,81 trên 10 đơn. Hướng: cách phá và xếp lại nhắm vào chỗ hở quanh mảnh lớn (#64), giải chính xác cửa sổ nhỏ.
2. **Sơ đồ nhiều lớp nhưng chưa nén kỹ.** Vải phí nhân với số lớp, nên cần dồn công vào chúng. Thấy rõ ở 9968, 232161, IN51. Nếu mọi sơ đồ của 9968 đạt bằng sơ đồ tốt nhất của chính nó thì thêm khoảng 1,2 điểm; 232161 khoảng 1,3 điểm. Đây là mốc lạc quan, vì vẫn phải cắt đúng số lượng từng cỡ. Một cách dồn công đơn giản đã thử (#44) và chưa thấy lợi.
3. **Thời gian chạy ngắn.** Từ 240 lên 960 giây trên Colab: 228 +0,98, 232161 +1,42, 44720 +0,85 điểm (mỗi đơn 1 lượt). Đề chỉ xét thời gian khi hai nhóm chênh không quá 1 cm vải.
4. **Chế độ một chiều.** Mất 0,5 đến 8,4 điểm so với tự do, nặng nhất ở 228. Hầu hết thực nghiệm mới chỉ chạy ở chế độ tự do.

## 4. Thực nghiệm

| Hướng | Issue | Kết quả | Trạng thái |
|---|---|---|---|
| Sửa lỗi dừng sớm khi ít tỷ lệ cỡ, tới 16 bộ cho rập ít chi tiết | #70 | dev3: 62,3% lên 95,0% | **Đã vào main** |
| Rút ngắn cuối bằng quy hoạch tuyến tính | #51 | Bớt 0,35 đến 0,56% vải, 8/8 lượt có lợi | **Đang đưa vào main** |
| Nén dài từ giữa giờ (lc50) | #44 | +0,12 điểm (sai số chuẩn 0,10; 16 cặp) | Chưa đủ chắc |
| Engine tính 4 làn | #54 | Nhanh hơn 31% trên Mac, nhưng cả đơn trên x86: -0,02 [-0,20; +0,15] | Không merge |
| Giảm số cực của engine | #72 | Đang đo | Đang chạy |
| Phá rồi xếp lại | #64 | Chưa có số | Đang chạy |
| Học tăng cường chọn bước phá | #68 | Chưa có số | Đang chạy |
| Bầy Săn (parallel tempering) | #71 | Trên bài toán giả thua luyện kim độc lập; sơ đồ thật chưa có số | Đang chạy |
| Lai hai sơ đồ | #55 | Dài hơn 0,87% | Loại |
| Thông số engine cho 0°/180° | #45 | Không giữ được lợi khi đổi seed | Loại |
| Mô hình học trước | #47 | Seed 0 +0,20, seed 1 -0,43 | Loại |

**Độ nhiễu (#49):** cùng thuật toán, chỉ đổi seed, 4 đơn gộp lệch khoảng 0,19 điểm. Chênh 0,1 đến 0,2 điểm sau 1 đến 2 lượt chưa nói lên điều gì. Nên so ghép cặp trên cả 10 đơn, ít nhất 2 seed.

## 5. Có tới 95% cả bộ được không

Ước lượng, không phải chứng minh: mốc lý tưởng của 228 là 94,2% khi mảnh lớn xếp theo lưới tốt nhất tìm được, mảnh nhỏ khít 100% và vải rộng vô hạn. Mục tiêu thực tế cho 4 đơn phát triển là khoảng 89%. Mật độ tốt nhất đã công bố trên các bộ rập may chuẩn quốc tế là 92,6% (Trousers, bài báo sparrow).

## 6. Bạn có thể làm gì

1. Đo lại 10 đơn trên main mới, 300 giây, 2 seed, bằng `experiments/run_matrix.py` (PR #67).
2. Đo cùng bộ đó ở 900 giây, để biết chạy lâu cho thêm bao nhiêu.
3. Đo hai chế độ `per_set` và `one_way`.
4. Nhìn sơ đồ của 9968 và V3207 trong app, ghi lại chỗ hở lớn và cách bạn sẽ dời chi tiết.
5. Hướng mới: tạo issue, nhánh, ghi kết quả vào issue, rồi mở PR có `Closes #N`.
