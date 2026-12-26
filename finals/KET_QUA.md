# Kết quả và chỗ còn yếu

Cập nhật: 26/12/2026, 15:25. Chi tiết từng thực nghiệm nằm trong issue tương ứng.

## 1. Tóm tắt

- **Gộp 11 đơn theo công thức mục 7 của đề: 88,45%** (bản tốt nhất của từng đơn trong nhiều lần chạy). Lúc 14:40 là 88,0%.
- **Bấm một lần:** khoảng 88,1% trên 10 đơn nhiều cỡ (trung bình 3 seed, 140 giây, Modal 8 nhân, thiết lập số cực mới). Trước khi đổi số cực: 87,6%.
- **Đơn cao nhất: dev3, 95,0%.** Có 5 đơn trên 90%.
- Hai cải tiến mới: rút ngắn cuối (#51) và số cực (#72, +0,47 điểm).

## 2. Từng đơn

Xoay tự do, không giới hạn, mọi kết quả đều qua bộ kiểm tra độc lập. "Mac 3 phút" là một lượt duy nhất, chạy trước khi đổi số cực, máy có việc nhỏ khác chạy cùng. "Số cực mới" là trung bình 3 seed, 140 giây, Modal.

| Đơn | Mac 3 phút | Số cực mới | Tốt nhất | Tốt nhất đạt ở đâu |
|---|---|---|---|---|
| dev3-105-pcs | 94,98 | chưa đo | **94,98** | Mac, 180 s |
| Z80252 | 90,30 | 90,69 | **90,94** | Modal, 140 s |
| 282626 | 90,69 | 90,52 | **90,93** | Modal, 140 s, số cực cũ |
| 44720 | 89,96 | 90,09 | **90,38** | Modal, 140 s |
| IN51 | 89,94 | 90,02 | **90,26** | Modal, 140 s |
| PPJ-QJM-002-100CT | 87,84 | 88,51 | **88,92** | Modal, 140 s |
| 54304 | 87,93 | 88,48 | **88,60** | Modal, 140 s |
| 232161 | 86,39 | 86,90 | **87,51** | Mac, 900 s |
| 228 | 86,67 | 86,11 | **86,67** | Mac, 180 s |
| V3207-BLUE | 84,52 | 85,23 | **85,42** | Modal, 140 s |
| 9968 | 84,56 | 84,62 | **84,99** | Colab, 1800 s, số cực cũ |
| **Gộp** | **87,86** (11 đơn) | **88,06** (10 đơn) | **88,45** (11 đơn) | |

### Vải mất ở đâu (mổ xẻ 10 đơn, sơ đồ 4 bộ cỡ giữa, 3 sơ đồ tốt nhất trong 8 seed)

- **Phần lớn là hở rộng, không phải khe hẹp.** Ở 5 đơn yếu nhất, chỗ hở rộng từ 20 mm trở lên chiếm khoảng 78 đến 83% vải thừa. Vì vậy chỉ nén thêm thì không đủ.
- **Thân trước xếp tệ hơn thân sau.** So với cách lặp lại tốt nhất tìm được của chính mảnh đó, vải hở quanh thân trước gấp 2,1 đến 3,5 lần, còn thân sau 1,3 đến 1,6 lần (đơn 9968, 228, PPJ, 232161). Mốc này giả định vải rộng vô hạn nên không đạt tới được, chỉ dùng để so giữa các mảnh.
- Ép mảnh lớn vào lưới đẹp đã thua ở vòng trước (V3-D3, D6, D8, D18), vì mép và hai đầu làm mất lợi thế.

## 3. Yếu ở đâu, nên sửa gì

1. **Rập lõm** (nách, cổ, đáy quần). Tương quan giữa độ lõm và hiệu suất là -0,81 trên 10 đơn. Hướng: cách phá và xếp lại nhắm vào chỗ hở quanh mảnh lớn (#64), giải chính xác cửa sổ nhỏ.
2. **Sơ đồ nhiều lớp nhưng chưa nén kỹ.** Vải phí nhân với số lớp, nên cần dồn công vào chúng. Thấy rõ ở 9968, 232161, IN51. Nếu mọi sơ đồ của 9968 đạt bằng sơ đồ tốt nhất của chính nó thì thêm khoảng 1,2 điểm; 232161 khoảng 1,3 điểm. Đây là mốc lạc quan, vì vẫn phải cắt đúng số lượng từng cỡ. Một cách dồn công đơn giản đã thử (#44) và chưa thấy lợi.
3. **Thời gian chạy ngắn.** Từ 240 lên 960 giây trên Colab: 228 +0,98, 232161 +1,42, 44720 +0,85 điểm (mỗi đơn 1 lượt). Đề chỉ xét thời gian khi hai nhóm chênh không quá 1 cm vải.
4. **Chế độ một chiều.** Mất 0,5 đến 8,4 điểm so với tự do, nặng nhất ở 228. Hầu hết thực nghiệm mới chỉ chạy ở chế độ tự do.

## 4. Thực nghiệm

| Hướng | Issue | Kết quả | Trạng thái |
|---|---|---|---|
| Sửa lỗi dừng sớm khi ít tỷ lệ cỡ, tới 16 bộ cho rập ít chi tiết | #70 | dev3: 62,3% lên 95,0% | **Đã vào main** |
| Rút ngắn cuối bằng quy hoạch tuyến tính | #51 | Bớt 0,35 đến 0,56% vải, 8/8 lượt có lợi | **Đã vào main** |
| Nén dài từ giữa giờ (lc50) | #44 | +0,12 điểm (sai số chuẩn 0,10; 16 cặp) | Chưa đủ chắc |
| Engine tính 4 làn | #54 | Nhanh hơn 31% trên Mac, nhưng cả đơn trên x86: -0,02 [-0,20; +0,15] | Không merge |
| Giảm số cực của engine | #72 | Cả đơn +0,47 điểm [0,34; 0,59], thắng 26/30 cặp | **Đã vào main** |
| Phá rồi xếp lại | #64 | Chưa có số | Đang chạy |
| Học tăng cường chọn bước phá | #68 | Chưa có số | Đang chạy |
| Bầy Săn (parallel tempering) | #71 | Sơ đồ dài hơn cách tốt nhất 1,1%, thua 4/4 bộ | Loại |
| Giải chính xác từng vùng hở | #77 | Chưa có số | Đang chạy |
| Nở dần: co chi tiết nhỏ rồi phồng lại | #81 | Chưa có số | Đang chạy |
| Chuỗi găng | #78 | Chưa có số | Đang chạy |
| Dồn nhiều nhân cho sơ đồ nặng | #79 | Chưa có số | Đang chạy |
| Giới hạn thuật toán hay dữ liệu | #80 | Chưa có số | Đang chạy |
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
