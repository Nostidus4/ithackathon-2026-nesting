

| ĐOÀN TRƯỜNG ĐẠI HỌC QUỐC TẾ BAN CHẤP HÀNH ĐOÀN KHOA CÔNG NGHỆ THÔNG TIN \*\*\*  | ĐOÀN TNCS HỒ CHÍ MINH   *TP. Hồ Chí Minh, ngày 26 tháng 12 năm 2026* |
| :---: | ----- |

**ĐỀ THI CHÍNH THỨC**  
**VÒNG CHUNG KẾT CUỘC THI “IT HACKATHON 2026”**

*(Ban hành kèm theo Kế hoạch 08-KH/ĐTN-CNTT ngày 30/11/2026 Ban Thường vụ Đoàn Khoa Công nghệ Thông tin)*

**Lưu ý:** 

* Thời gian làm bài là 24 giờ, tính từ lúc Ban Tổ chức công bố bắt đầu.  
* Mỗi nhóm nộp đường dẫn web app chạy được để Ban Giám khảo dùng thử, ghi rõ họ tên và mã số sinh viên của từng thành viên.  
* Ban Giám khảo trực tiếp dùng thử phần mềm; nhóm tự trình bày giải pháp.

**Đề bài: THIẾT KẾ PHẦN MỀM GIÁC SƠ ĐỒ VÀ LẬP KẾ HOẠCH CẮT (CUTTING PLAN)**

Xưởng may cần cắt các mã hàng gồm X sản phẩm cùng một màu, chia theo 4 size là: S, M, L và XL với số lượng cụ thể từng size.

Nhóm xây dựng một web app giác sơ đồ và lập kế hoạch cắt, sao cho cắt đúng số lượng từng cỡ và hiệu suất sử dụng vải cao nhất (vải thừa ít nhất).

**1\. Yêu cầu**

**1.1. Giải thích thuật ngữ**

* **Bộ:** toàn bộ chi tiết rập cần để may một sản phẩm của một cỡ.  
* **Khổ vải:** chiều rộng của cây vải, đo từ biên này sang biên kia. Ví dụ khổ 1500 mm là vải rộng 1,5 m. Khổ vải cố định, còn chiều dài vải dùng nhiều hay ít tùy cách xếp.  
* **Sơ đồ:** cách xếp một số bộ, của một hoặc nhiều cỡ, lên tấm vải.  
* **Số lớp:** số lớp vải chồng lên nhau và được cắt cùng lúc theo một sơ đồ. Sơ đồ có 2 bộ cỡ S, trải 30 lớp, cho ra 60 sản phẩm cỡ S.  
* **Bàn trải:** một lần trải vải để cắt. Một sơ đồ có thể dùng cho nhiều bàn trải.  
* **Chiều dài bàn cắt:** chiều dài lớn nhất mà một sơ đồ được phép chiếm.  
* **Hiệu suất sử dụng vải:** phần trăm diện tích vải nằm trong các chi tiết rập.

**1.2. Yêu cầu chính: Lập kế hoạch cắt và giác sơ đồ tự động**

Từ đơn hàng và bộ rập, phần mềm tự lập kế hoạch cắt, giác các sơ đồ và đưa ra kết quả cuối cùng. Phần mềm thực hiện các bước sau:

1. **Phối cỡ:** đề xuất tỷ lệ các cỡ trên từng sơ đồ.  
2. **Tính kế hoạch:** tính số sơ đồ, số lớp và số bàn trải.  
3. **Giác sơ đồ:** tự động xếp các chi tiết của từng sơ đồ sao cho tốn ít vải nhất.  
4. **Đúng đơn hàng:** số sản phẩm của từng cỡ đúng bằng số đặt hàng, không thừa, không thiếu.  
5. **Chọn phương án:** đề xuất tối thiểu 03 phương án khả thi và chọn phương án có hiệu suất sử dụng vải cao nhất.  
6. **Báo cáo:** hiển thị hình vẽ từng sơ đồ và bảng chỉ tiêu; xuất được kết quả sơ đồ và báo cáo Cutting Plan.

Người dùng được thiết lập và sử dụng các chức năng sau:

* **Giới hạn:** tự nhập số lớp tối đa, chiều dài bàn cắt và số bộ tối đa trên một sơ đồ, thay cho giá trị phần mềm đề xuất.  
* **Chiều hướng giác:** chọn một trong ba chế độ ở mục 4\.  
* **Góc xoay:** ở chế độ “Tự do”, người dùng đặt 0° hoặc 180° riêng cho từng chi tiết. Ở hai chế độ còn lại, góc xoay theo quy định của chế độ đó (xem mục 5).  
* **Chỉnh tay:** di chuyển, khóa vị trí chi tiết, rồi để phần mềm tự giác lại phần còn lại.  
* **Kiểm tra đủ bộ:** báo ngay khi một bộ còn thiếu chi tiết.

**1.3. Yêu cầu phụ: Giác sơ đồ khi đã biết tỷ lệ cỡ**

Đây là một chức năng của phần mềm, hỗ trợ cả hai cách chọn số bộ:

* **Người dùng nhập sẵn:** người dùng tự nhập số bộ của từng cỡ trên một sơ đồ.  
* **Phần mềm gợi ý:** phần mềm tự đề xuất số bộ của từng cỡ trên một sơ đồ.

Từ số bộ đó, phần mềm giác sơ đồ và hiển thị chiều dài, hiệu suất. Nhóm làm được đến bước này sẽ được tính điểm.

**2\. Ví dụ một phương án cắt**

Xưởng may cần cắt mã hàng PPJ001 gồm 925 sản phẩm cùng một màu, chia theo 4 cỡ (size):

| Cỡ | S | M | L | XL | Tổng |
| :---: | :---: | :---: | :---: | :---: | :---: |
| **Số lượng** | 200 | 275 | 250 | 200 | 925 |

Bảng dưới đây chỉ là ví dụ minh họa cách đọc một kế hoạch cắt. Phương án này chưa chắc tối ưu và không dùng làm mốc so sánh. Các cột S, M, L, XL là số bộ của từng cỡ trên một sơ đồ.

| Sơ đồ | S | M | L | XL | Số lớp | Dài sơ đồ (m) | Hiệu suất (%) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 1 | 2 | 2 | 2 | 2 | 80 |  |  |
| 2 | 1 | 1 | 1 | 1 | 40 |  |  |
| 3 | 0 | 1 | 1 | 0 | 50 |  |  |
| 4 | 0 | 1 | 0 | 0 | 25 |  |  |

Ví dụ với cỡ S: sơ đồ 1 cho 2 × 80 \= 160 sản phẩm, sơ đồ 2 cho 1 × 40 \= 40 sản phẩm, tổng cộng đúng 200 sản phẩm.

**3\. Dữ liệu và thông số**

**3.1. Dữ liệu và thông số đầu vào**

* **Đề cho:** số lượng đặt hàng từng cỡ, khổ vải và bộ chi tiết rập của từng cỡ, kèm tọa độ các đỉnh của từng chi tiết.  
* **Thí sinh phải tìm:** tỷ lệ cỡ trên từng sơ đồ, số sơ đồ, số lớp, số bàn trải, vị trí các chi tiết và chiều dài vải.

Ban Tổ chức cung cấp 10 bộ dữ liệu để các nhóm xây dựng và huấn luyện phần mềm. Khi chấm, Ban Giám khảo đưa vào dữ liệu đầu vào mới, có thể kèm chiều dài bàn cắt.

Phần mềm phải chạy được với bộ rập và đơn hàng khác có cùng cấu trúc. Kết quả phải được tính từ dữ liệu đầu vào, không được cài sẵn.

Mỗi bộ dữ liệu là một file JSON gồm các thông số sau:

* **W (khổ vải):** chiều rộng của tấm vải, tính bằng mm, ví dụ 1500\. Giá trị này cố định, người dùng không được điều chỉnh.  
* **order (số lượng đơn hàng):** số sản phẩm phải cắt của từng cỡ, là số nguyên. Cỡ nào không có trong order thì không phải cắt.  
* **pieces (bộ rập):** danh sách chi tiết rập của tất cả các cỡ. Mỗi mục trong danh sách là một chi tiết của một cỡ.

Mỗi chi tiết trong pieces gồm:

* **id (tên chi tiết):** tên để nhận biết chi tiết, ví dụ R1. Cùng một chi tiết ở các cỡ khác nhau có cùng id.  
* **size (cỡ):** cỡ của chi tiết: S, M, L hoặc XL.  
* **quantity (số lượng):** số lần chi tiết này xuất hiện trong một bộ. Ví dụ quantity \= 2 nghĩa là mỗi sản phẩm cần 2 chi tiết này.  
* **vertices (các đỉnh):** tọa độ \[x, y\] của các đỉnh, tính bằng mm, ghi lần lượt theo đường viền chi tiết. Đỉnh cuối nối với đỉnh đầu. Đây là hình của chi tiết ở góc 0°.

Các thông số sau không có trong file JSON mà được nhập trên phần mềm:

* **Số lớp tối đa trên một bàn trải:** số lớp vải nhiều nhất được chồng lên nhau trong một lần trải.  
* **Số bộ tối đa trên một sơ đồ:** tổng số bộ của tất cả các cỡ nhiều nhất được xếp trên một sơ đồ.  
* **Chiều dài bàn cắt:** chiều dài lớn nhất của một sơ đồ, tính bằng mm.  
* **Chiều hướng giác:** một trong ba chế độ: tất cả 1 chiều, mỗi bộ 1 chiều hoặc tự do.

Cách phần mềm xử lý số lớp tối đa, số bộ tối đa và chiều dài bàn cắt:

* **Mặc định:** phần mềm luôn tự tìm và đề xuất giá trị tối ưu cho số lớp tối đa trên một bàn trải, số bộ tối đa trên một sơ đồ và chiều dài bàn cắt.  
* **Chức năng bắt buộc:** phần mềm phải cho người dùng (kể cả Ban Giám khảo khi chấm) tự nhập từng giá trị trên. Giá trị nào được nhập thì phần mềm phải tuân theo, các giá trị còn lại vẫn tự đề xuất.

Giá trị tối ưu là giá trị cho hiệu suất sử dụng vải cao nhất mà phần mềm tìm được. Phần mềm phải hiển thị các giá trị đã đề xuất.

**3.2. Dữ liệu và thông số đầu ra**

Với mỗi bộ dữ liệu, phần mềm phải cho ra:

* **Kế hoạch cắt:** danh sách các sơ đồ. Mỗi sơ đồ ghi rõ số bộ của từng cỡ, số bàn trải và số lớp của từng bàn trải.  
* **Hình vẽ sơ đồ:** hình của từng sơ đồ, thể hiện vị trí và chiều của mọi chi tiết trên tấm vải.  
* **Giá trị đề xuất:** số lớp tối đa trên một bàn trải, số bộ tối đa trên một sơ đồ và chiều dài bàn cắt mà phần mềm đã chọn.  
* **Bảng chỉ tiêu:** 8 chỉ tiêu trong bảng bên dưới.  
* **File kết quả:** một file JSON xuất từ phần mềm, để Ban Giám khảo kiểm tra.

Các chỉ tiêu phải hiển thị:

| STT | Chỉ tiêu | Đơn vị | Cách tính |
| :---: | ----- | :---: | ----- |
| 1 | Số lượng sơ đồ | Sơ đồ | Số sơ đồ khác nhau trong phương án |
| 2 | Số bàn trải | Bàn | Số lần trải vải |
| 3 | Chiều dài từng sơ đồ | m | Phần chiều dài vải mà sơ đồ chiếm |
| 4 | Hiệu suất giác sơ đồ | % | Diện tích chi tiết ÷ (chiều dài sơ đồ × khổ vải) × 100 |
| 5 | Tổng lượng vải sử dụng | m | Cộng (chiều dài sơ đồ × số lớp) của mọi sơ đồ |
| 6 | Định mức bình quân và định mức từng cỡ | m/sản phẩm | Bình quân: tổng lượng vải ÷ tổng sản phẩm. Từng cỡ: chia lượng vải của mỗi sơ đồ theo diện tích chi tiết của từng cỡ |
| 7 | Lượng vải thừa | m | Phần vải ngoài các chi tiết, tính trên mọi lớp, quy ra mét dài |
| 8 | Thời gian xử lý | Phút | Từ lúc bấm tính đến khi có kết quả |

File kết quả gồm hai danh sách. Danh sách markers ghi các sơ đồ, mỗi sơ đồ gồm:

* **marker\_id (số thứ tự sơ đồ):** mỗi sơ đồ có một số riêng.  
* **spreads (các bàn trải):** số lớp của từng bàn trải dùng sơ đồ đó. Ví dụ \[30\] là một bàn 30 lớp, \[80, 20\] là hai bàn 80 lớp và 20 lớp.

Danh sách placements ghi các chi tiết đã đặt. Mỗi chi tiết là một mục riêng, gồm:

* **marker\_id:** sơ đồ chứa chi tiết đó.  
* **set\_id (số thứ tự bộ):** các chi tiết của cùng một bộ có cùng set\_id. Trong một sơ đồ, hai bộ khác nhau có set\_id khác nhau.  
* **size (cỡ) và piece\_id (tên chi tiết):** trùng với size và id của chi tiết trong dữ liệu đầu vào.  
* **vertices (các đỉnh):** tọa độ \[x, y\] của các đỉnh sau khi xoay và đặt lên tấm vải, tính bằng mm, đúng thứ tự đỉnh trong dữ liệu đầu vào.

**3.3. Ví dụ định dạng**

Hai ví dụ sau chỉ minh họa cách ghi dữ liệu, không phải cách xếp tối ưu.

**Ví dụ 1: một sơ đồ**

Đầu vào: đơn hàng 60 sản phẩm cỡ S và 30 sản phẩm cỡ M, mỗi bộ có một chi tiết R1.

{"W": 1500, "order": {"S": 60, "M": 30}, "pieces": \[  
  {"id": "R1", "size": "S", "quantity": 1, "vertices": \[\[0,0\],\[60,0\],\[60,80\],\[0,80\]\]},  
  {"id": "R1", "size": "M", "quantity": 1, "vertices": \[\[0,0\],\[64,0\],\[64,84\],\[0,84\]\]}\]}

Đầu ra: sơ đồ 1 gồm 2 bộ cỡ S và 1 bộ cỡ M, trong đó bộ thứ hai xoay 180°. Sơ đồ dài 184 mm, trải 30 lớp là đủ đơn hàng.

{"markers": \[{"marker\_id": 1, "spreads": \[30\]}\], "placements": \[  
  {"marker\_id": 1, "set\_id": 1, "size": "S", "piece\_id": "R1", "vertices": \[\[0,0\],\[60,0\],\[60,80\],\[0,80\]\]},  
  {"marker\_id": 1, "set\_id": 2, "size": "S", "piece\_id": "R1", "vertices": \[\[120,80\],\[60,80\],\[60,0\],\[120,0\]\]},  
  {"marker\_id": 1, "set\_id": 3, "size": "M", "piece\_id": "R1", "vertices": \[\[120,0\],\[184,0\],\[184,84\],\[120,84\]\]}\]}

**Ví dụ 2: kế hoạch cắt PPJ001 ở mục 2**

Đây là bốn sơ đồ của bảng ở mục 2, ghi theo định dạng đầu ra. Để dễ đọc, giả sử mỗi bộ chỉ có một chi tiết R1 hình chữ nhật. Kích thước R1 của từng cỡ và tọa độ là số giả định.

Đầu vào:

{"W": 1500, "order": {"S": 200, "M": 275, "L": 250, "XL": 200}, "pieces": \[  
  {"id": "R1", "size": "S", "quantity": 1, "vertices": \[\[0,0\],\[60,0\],\[60,80\],\[0,80\]\]},  
  {"id": "R1", "size": "M", "quantity": 1, "vertices": \[\[0,0\],\[64,0\],\[64,84\],\[0,84\]\]},  
  {"id": "R1", "size": "L", "quantity": 1, "vertices": \[\[0,0\],\[68,0\],\[68,88\],\[0,88\]\]},  
  {"id": "R1", "size": "XL", "quantity": 1, "vertices": \[\[0,0\],\[72,0\],\[72,92\],\[0,92\]\]}\]}

Đầu ra: trong mỗi sơ đồ, các bộ được xếp chồng theo khổ vải, bắt đầu từ x \= 0\. Bốn sơ đồ trải lần lượt 80, 40, 50 và 25 lớp nên cắt đủ 925 sản phẩm.

{"markers": \[{"marker\_id": 1, "spreads": \[80\]}, {"marker\_id": 2, "spreads": \[40\]}, {"marker\_id": 3, "spreads": \[50\]}, {"marker\_id": 4, "spreads": \[25\]}\],  
 "placements": \[  
  {"marker\_id": 1, "set\_id": 1, "size": "S", "piece\_id": "R1", "vertices": \[\[0,0\],\[60,0\],\[60,80\],\[0,80\]\]},  
  {"marker\_id": 1, "set\_id": 2, "size": "S", "piece\_id": "R1", "vertices": \[\[0,80\],\[60,80\],\[60,160\],\[0,160\]\]},  
  {"marker\_id": 1, "set\_id": 3, "size": "M", "piece\_id": "R1", "vertices": \[\[0,160\],\[64,160\],\[64,244\],\[0,244\]\]},  
  {"marker\_id": 1, "set\_id": 4, "size": "M", "piece\_id": "R1", "vertices": \[\[0,244\],\[64,244\],\[64,328\],\[0,328\]\]},  
  {"marker\_id": 1, "set\_id": 5, "size": "L", "piece\_id": "R1", "vertices": \[\[0,328\],\[68,328\],\[68,416\],\[0,416\]\]},  
  {"marker\_id": 1, "set\_id": 6, "size": "L", "piece\_id": "R1", "vertices": \[\[0,416\],\[68,416\],\[68,504\],\[0,504\]\]},  
  {"marker\_id": 1, "set\_id": 7, "size": "XL", "piece\_id": "R1", "vertices": \[\[0,504\],\[72,504\],\[72,596\],\[0,596\]\]},  
  {"marker\_id": 1, "set\_id": 8, "size": "XL", "piece\_id": "R1", "vertices": \[\[0,596\],\[72,596\],\[72,688\],\[0,688\]\]},  
  {"marker\_id": 2, "set\_id": 1, "size": "S", "piece\_id": "R1", "vertices": \[\[0,0\],\[60,0\],\[60,80\],\[0,80\]\]},  
  {"marker\_id": 2, "set\_id": 2, "size": "M", "piece\_id": "R1", "vertices": \[\[0,80\],\[64,80\],\[64,164\],\[0,164\]\]},  
  {"marker\_id": 2, "set\_id": 3, "size": "L", "piece\_id": "R1", "vertices": \[\[0,164\],\[68,164\],\[68,252\],\[0,252\]\]},  
  {"marker\_id": 2, "set\_id": 4, "size": "XL", "piece\_id": "R1", "vertices": \[\[0,252\],\[72,252\],\[72,344\],\[0,344\]\]},  
  {"marker\_id": 3, "set\_id": 1, "size": "M", "piece\_id": "R1", "vertices": \[\[0,0\],\[64,0\],\[64,84\],\[0,84\]\]},  
  {"marker\_id": 3, "set\_id": 2, "size": "L", "piece\_id": "R1", "vertices": \[\[0,84\],\[68,84\],\[68,172\],\[0,172\]\]},  
  {"marker\_id": 4, "set\_id": 1, "size": "M", "piece\_id": "R1", "vertices": \[\[0,0\],\[64,0\],\[64,84\],\[0,84\]\]}\]}

**4\. Chiều hướng giác sơ đồ**

Người dùng chọn một trong ba chế độ:

* **Tất cả 1 chiều:** mọi chi tiết của mọi bộ cùng một hướng, giữ nguyên như trong file rập.  
* **Mỗi bộ 1 chiều:** các chi tiết trong cùng một bộ cùng một hướng. Mỗi bộ được giữ nguyên hoặc xoay 180°, nên các bộ có thể khác hướng nhau.  
* **Tự do (xoay 180°):** từng chi tiết được giữ nguyên hoặc xoay 180°, kể cả các chi tiết trong cùng một bộ.

**5\. Cách tính góc xoay**

Góc 0° là chiều của chi tiết đúng như trong file rập. Chi tiết chỉ được giữ nguyên (0°) hoặc xoay 180° tùy theo chế độ đã chọn, không được lật. Mỗi đỉnh P(x, y) của rập được đặt lên vải tại Q(x′, y′) theo công thức:

Q \= T \+ Rot(θ) · P,   Rot(θ) \= \[\[cos θ, −sin θ\], \[sin θ, cos θ\]\]

trong đó θ là góc xoay, T(tx, ty) là vectơ dời chi tiết đến vị trí trên vải. Thứ tự các đỉnh giữ nguyên như trong file rập.

* **θ \= 0°:** x′ \= tx \+ x;  y′ \= ty \+ y.  
* **θ \= 180°:** cos θ \= −1, sin θ \= 0, nên x′ \= tx − x;  y′ \= ty − y.

Xoay quanh điểm nào cũng được, vì sau khi xoay chi tiết còn được dời đến vị trí đặt.

Ví dụ: chi tiết chữ nhật có 4 đỉnh (0, 0), (60, 0), (60, 80), (0, 80). Xoay 180° quanh tâm (30, 40), tức T \= (60, 80), đỉnh góc dưới bên trái (0, 0\) chuyển thành (60, 80\) ở góc trên bên phải; ba đỉnh còn lại lần lượt là (0, 80), (0, 0), (60, 0). Trong Ví dụ 1 ở mục 3.3, bộ thứ hai dùng θ \= 180° và T \= (120, 80).

**6\. Điều kiện hợp lệ**

* Hệ tọa độ: trục x chạy dọc cây vải, trục y chạy ngang khổ, gốc ở góc dưới bên trái, đơn vị mm.  
* Vị trí: chi tiết phải nằm trọn trong tấm vải, được chạm biên nhau nhưng không được chồng lên nhau và không được lật.  
* Hình dạng: chi tiết phải giữ nguyên hình dạng và kích thước như trong file rập, đủ số đỉnh và đúng thứ tự đỉnh.  
* Chiều hướng: mỗi chi tiết chỉ được ở góc 0° hoặc 180° và phải đúng với chế độ đã chọn ở mục 4\.  
* Giới hạn: nếu có nhập số lớp tối đa, số bộ tối đa hoặc chiều dài bàn cắt thì mọi sơ đồ và bàn trải không được vượt quá giá trị đó.  
* Chiều dài sơ đồ: đo từ x \= 0 đến điểm xa nhất của các chi tiết theo trục x.  
* Độ chính xác: sai số chấp nhận là 0,01 mm, áp dụng cho tọa độ đỉnh, phần chồng lên nhau giữa các chi tiết và biên vải.  
* Đủ bộ: mỗi bộ trên sơ đồ phải có đủ mọi chi tiết, đúng số lượng của cỡ đó.  
* Đúng đơn hàng: số sản phẩm cắt được của từng cỡ phải đúng bằng số lượng đặt hàng, không thừa và không thiếu.  
* Kết quả không hợp lệ: bộ dữ liệu nào có kết quả vi phạm một trong các điều kiện trên thì bộ dữ liệu đó tính là không đạt và không được đưa vào phần tính hiệu suất. Nhóm có ít bộ dữ liệu không đạt hơn được xếp trên, sau đó mới xét hiệu suất.

**7\. Xếp hạng**

* **Điều kiện chấm:** Ban Giám khảo dùng cùng dữ liệu, cùng chế độ chiều hướng cho mọi nhóm. Nếu Ban Giám khảo nhập giới hạn nào thì giới hạn đó cũng giống nhau cho mọi nhóm.  
* **Tiêu chí chính:** hiệu suất sử dụng vải toàn đơn hàng \= tổng diện tích chi tiết trên mọi lớp ÷ (tổng lượng vải sử dụng × khổ vải) × 100\. Hiệu suất cao hơn xếp trên.  
* **Nhiều bộ dữ liệu:** cộng diện tích chi tiết và cộng diện tích vải sử dụng của tất cả các bộ dữ liệu, rồi tính một hiệu suất chung theo công thức trên.  
* **Khi bằng nhau:** nếu tổng lượng vải của hai nhóm chênh nhau không quá 1 cm thì coi là bằng nhau; khi đó nhóm có tổng thời gian xử lý ngắn hơn xếp trên.

Link dataset: [https\://github.com/miqua2308/dataset-FinalHackathon.git](https://github.com/miqua2308/dataset-FinalHackathon.git)

**8\. Tiêu chí chấm điểm**

| Tiêu chí | Nội dung đánh giá | Điểm |
| ----- | ----- | :---: |
| 1\. Tính sáng tạo | Ý tưởng mới, cách tiếp cận khác biệt, mức độ giải quyết đúng bài toán | 10 |
| 2\. Kỹ thuật & AI | Chất lượng mã nguồn, kiến trúc, mức độ ứng dụng AI phù hợp, độ khó kỹ thuật, phần việc tự làm trong 24+ giờ | 15 |
| 3\. Tính khả thi & giá trị ứng dụng | Khả năng triển khai thực tế, mô hình vận hành, khả năng mở rộng, giá trị cho người dùng/doanh nghiệp | 15 |
| 4\. Hiệu suất và sản phẩm | Đánh giá tốc độ xử lý, thời gian phản hồi, khả năng tối ưu hóa tài nguyên và độ chính xác của kết quả đạt được. Mức độ hoàn thiện, trải nghiệm người dùng, sản phẩm chạy chính xác | 15 |
| 5\. Thuyết trình,demo & phản biện | Trình bày rõ ràng, thuyết phục; trả lời câu hỏi; phân công trong đội | 40 |
| 6\. AI có trách nhiệm & tuân thủ | Bảo vệ dữ liệu cá nhân, minh bạch AI (gắn nhãn, thông báo), an toàn, không thiên lệch; tuân thủ giấy phép bên thứ ba | 5 |
| **Tổng** |  | **100** |

**— HẾT —**