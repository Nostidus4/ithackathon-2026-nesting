# ĐỀ THI CHÍNH THỨC - VÒNG LOẠI CUỘC THI "IT HACKATHON 2026"

**Ban hành:** Kế hoạch 08-KH/ĐTN-CNTT ngày 30/11/2026, Ban Thường vụ Đoàn Khoa Công nghệ Thông tin  
**Ngày ban hành:** 02/12/2026

---

## LƯU Ý

- Dựa theo chất lượng sản phẩm Vòng loại, Ban Giám khảo sẽ chọn sản phẩm tham dự Vòng Chung kết.
- Sản phẩm Vòng Chung kết **BẮT BUỘC** là sản phẩm kế thừa từ Vòng loại và phát triển thêm.
- Phần yêu cầu "phát triển thêm" sẽ được công bố trước khi bắt đầu Vòng Chung kết.

---

## ĐỀ BÀI

### Mô Tả Bài Toán

Bài toán mô phỏng khâu **lập sơ đồ cắt vải (marker making)** trong ngành may.

**Dữ liệu đầu vào:**
- Một tấm vải hình chữ nhật có chiều dài **L** và chiều rộng **W** (đơn vị: milimét, giá trị nguyên)
- Một "bộ" sản phẩm gồm nhiều loại mảnh rập, loại nào có số lượng cố định trong một bộ
- Mỗi mảnh là một **đa giác đơn** (các cạnh không tự cắt nhau, có thể lõm, không có lỗ) hoặc một **hình tròn**

**Yêu cầu:**
Xếp được nhiều **bộ hoàn chỉnh nhất** lên một tấm vải với **diện tích vải thừa là nhỏ nhất**.

---

## CÔNG THỨC ĐÁNH GIÁ

Gọi:
- **n** = số bộ xếp được của 1 bộ rập trên tấm vải
- **A_bộ** = tổng diện tích các mảnh của một bộ (mm²)

**Diện tích vải thừa (Waste Area):**
```
WA = L × W − n × A_bộ (mm²)
```

Vì A_bộ cố định nên **WA nhỏ nhất khi n lớn nhất**, tức là không thể xếp thêm được bộ nào nữa.

**Quy ước:** Hai giá trị WA chênh nhau dưới **0,01 mm²** được coi là bằng nhau.

---

## XẾP HẠNG

- **Tiêu chí chính:** Lời giải có **WA nhỏ nhất** thắng
- **Tie-breaker:** Nếu WA bằng nhau, lời giải chạy **nhanh hơn** thắng
- **Cách đo thời gian chạy:** Sẽ được công bố sau
- **Xếp hạng chung:** Được tính theo mục "Công bố và chấm điểm" ở cuối đề

---

## QUY ĐỊNH ĐẶT MẢNHMảnh được phép:
- **Xoay** một góc bất kỳ từ **0° đến dưới 360°** (tức từ 0 đến dưới 2π rad)
- **Dịch chuyển** đến vị trí bất kỳ
- **KHÔNG được lật** (không được phép phép đối xứng gương)

**Lưu ý:** Các mảnh đối xứng như thân áo trái và thân áo phải là **hai loại mảnh khác nhau**, mỗi loại xuất hiện trong dữ liệu như một loại mảnh riêng.

---

## RÀNG BUỘC VỀ VỊ TRÍ

1. **Nằm trong tấm vải:** Mảnh phải nằm **trọn trong tấm vải**; chạm mép vải được phép
   
2. **Khoảng cách giữa các mảnh (Khe cắt):** Hai mảnh bất kỳ phải cách nhau **ít nhất g = 1 mm** (khe dao cắt)
   - Khe này **không áp dụng** giữa mảnh và mép vải
   - Khoảng cách Euclid nhỏ nhất phải ≥ 1 mm với mọi cặp mảnh
   - Hai mảnh giao nhau, chạm nhau hoặc nằm trong nhau có khoảng cách 0 → vi phạm
   - Khoảng cách đúng 1 mm → vẫn hợp lệ
   
3. **Mảnh lõm:** Một mảnh được phép nằm trong chỗ lõm của mảnh khác (ví dụ trong hõm của chữ L, chữ T hoặc hình sao lõm), miễn là khoảng cách giữa hai hình vẫn ≥ 1 mm

4. **Bộ hoàn chỉnh:** Không được xếp bộ dở dang; mỗi bộ trong lời giải phải có **đủ mọi loại mảnh** với **đúng số lượng**

---

## NỘP LỜI GIẢI

**Thí sinh nộp tọa độ sau cùng:**
- Với mỗi mảnh đã đặt, ghi **vị trí cuối cùng của từng đỉnh** trên tấm vải
- Hình tròn: nộp **vị trí cuối cùng của tâm**
- **Không cần ghi góc xoay**

**Checker chỉ cần thấy:**
- Các đỉnh nộp chính là đa giác đầu vào sau một **phép xoay và một phép dời**

---

## CHƯƠNG TRÌNH CHẤM (CHECKER)

### Chức năng
Checker kiểm tra mọi ràng buộc và trả về:
1. Lời giải có hợp lệ không
2. n (số bộ)
3. WA (mm²)
4. Tỉ lệ sử dụng vải = n × A_bộ ÷ (L × W), từ 0 đến 1
5. Danh sách lỗi

**Lưu ý quan trọng:**
- Bắt buộc phải đủ **tất cả các đỉnh** của 1 mảnh; thiếu 1 đỉnh → coi như bộ đó **không tính**
- Số bộ cuối cùng được ghi nhận là **số bộ sau khi đã trừ các bộ bị vi phạm**
- Danh sách mảnh rỗng vẫn hợp lệ, cho n = 0 và WA = L × W (kết quả tối ưu khi không có bộ nào xếp vừa tấm vải)

---

## QUY ƯỚC HÌNH HỌC VÀ CÁCH CHECKER KIỂM TRA

### Hệ Tọa Độ
- **Trục x:** Hướng sang phải theo chiều dài L
- **Trục y:** Hướng lên theo chiều rộng W
- **Gốc (0, 0):** Ở góc dưới-trái của tấm vải
- **Góc quay dương:** Ngược chiều kim đồng hồ

### Bản Sao Cứng (Xoay và Dời, Không Lật)
Với một mảnh có các đỉnh đầu vào **P₁ ... Pₘ**, các đỉnh **Q₁ ... Qₘ** mà thí sinh nộp phải:
- Có **cùng số lượng** và **cùng thứ tự**
- Tồn tại một góc **θ** và một vectơ dời **T** sao cho:
  ```
  Qᵢ = T + Rot(θ) · Pᵢ
  
  Rot(θ) = [[cos θ, −sin θ],
             [sin θ, cos θ]]
  ```

**Xoay quanh điểm nào cũng được**, vì xoay quanh một điểm bất kỳ rồi dời cho cùng loại kết quả.

**Cách tính:** Nếu xoay quanh trọng tâm góc θ rồi đặt trọng tâm tại C:
```
Qᵢ = C + Rot(θ) · (Pᵢ − G)
```
(với G là trọng tâm của đa giác đầu vào, dùng công thức dây giày)

**Lưu ý:** Phép đối xứng gương (lật) hoặc đổi kích thước không có dạng này và bị **từ chối**

### Cách Checker Kiểm Tra
1. Với mỗi mảnh nộp, checker tìm **phép xoay cộng phép dời khớp nhất** từ đa giác đầu vào sang các đỉnh nộp (dùng trung bình các đỉnh và phép quay số phức)
2. Yêu cầu mọi đỉnh nộp **lệch bản khớp không quá ε = 0,000001 mm**
3. Mọi kiểm tra tiếp theo (nằm trong vải, khe cắt) đều làm trên bản khớp, là một bản **xoay chính xác** của đa giác đầu vào
4. **Vì vậy** sai số làm tròn khi in số **không bao giờ bị tính là biến dạng hình**

### Hình Tròn
- Hình tròn bán kính **r** chỉ cần nộp **tâm**
- Mảnh được đặt với tâm tại điểm đã nộp

### Nằm Trong Vải
- Toàn bộ hình của mảnh nằm trong hình chữ nhật đóng **[0, L] × [0, W]**
- Chạm mép được phép

### Khe Cắt
- Khoảng cách **Euclid nhỏ nhất** giữa hai mảnh phải **≥ g = 1 mm**, với mọi cặp mảnh, kể cả hai mảnh cùng một bộ
- Hai mảnh giao nhau, chạm nhau hoặc nằm trong nhau có khoảng cách 0 → vi phạm
- Khoảng cách đúng 1 mm → vẫn hợp lệ

### Bộ
- Các mảnh có cùng giá trị **set_id** thuộc cùng một bộ
- Mỗi bộ phải có **đủ mọi loại mảnh** với **đúng quantity**
- **n** = số giá trị set_id khác nhau

### Độ Chính Xác (Tolerance)
Checker tính bằng **số thực double (IEEE 754)** và chấp nhận sai số **ε = 0,000001 mm**:
- Khoảng cách giữa hai mảnh phải **≥ g − ε**
- Mảnh phải nằm trong **[−ε, L + ε] × [−ε, W + ε]**
- Mỗi đỉnh nộp phải **lệch bản khớp không quá ε**

**Khuyến cáo:** Thí sinh nên in tọa độ với **ít nhất 9 chữ số thập phân** và chừa biên an toàn lớn hơn ε. Checker **không dùng ảnh**.

---

## GIỚI HẠN

| Thông số | Giá trị |
|----------|--------|
| Chiều dài vải (L) | 6000 mm |
| Chiều rộng vải (W) | 1500 mm |
| Tối đa loại mảnh trong 1 bộ | 30 loại |
| Tối đa tổng mảnh trong 1 bộ | 40 mảnh |
| Số đỉnh đa giác | 3–256 đỉnh |
| Thời gian chạy tối đa | 2 phút cho mỗi bộ |
| Khe cắt (cố định) | g = 1 mm |

---

## DỮ LIỆU ĐẦU VÀO

### Định Dạng JSON

**Đầu vào là file JSON gồm:**
- **L** (mm): chiều dài vải (số nguyên)
- **W** (mm): chiều rộng vải (số nguyên)
- **pieces**: danh sách loại mảnh

**Khe g = 1 mm cố định** cho mọi bộ test nên không ghi trong file.

### Thông Tin Từng Loại Mảnh

Mỗi loại mảnh có:
- **id**: tên loại mảnh
- **quantity**: số lượng của loại mảnh này trong một bộ
- **vertices**: các đỉnh đa giác **[x, y]** theo thứ tự **ngược chiều kim đồng hồ** (mm, số thực, tối đa 6 chữ số thập phân)
  - **HOẶC**
- **radius**: bán kính hình tròn (số nguyên không nhỏ hơn 1) thay cho vertices

**Lưu ý:** Tọa độ trong file là tọa độ **riêng** của từng mảnh, **không** cho biết mảnh sẽ nằm ở đâu trên tấm vải.

---

## DỮ LIỆU ĐẦU RA

### Định Dạng JSON

Đầu ra là **danh sách các mảnh đã đặt**.

Mỗi mảnh gồm:
- **set_id**: số thứ tự của bộ (tương ứng với số lượng của bộ đó, là số nguyên)
- **piece_id**: tên loại mảnh
- **vertices**: vị trí cuối cùng của từng đỉnh trên tấm vải, **[[x, y], ...]** (mm, số thực), cùng thứ tự với các đỉnh đầu vào
  - Chỉ dùng cho đa giác
- **center**: **[x, y]**, vị trí cuối cùng của tâm (mm, số thực)
  - Chỉ dùng cho hình tròn

---

## VÍ DỤ ĐỊNH DẠNG

### Ví Dụ Đầu Vào

Một bộ gồm 2 chữ nhật R1 và 1 hình tròn C1:

```json
{
  "L": 6000,
  "W": 1500,
  "pieces": [
    {
      "id": "R1",
      "quantity": 2,
      "vertices": [[0,0], [60,0], [60,80], [0,80]]
    },
    {
      "id": "C1",
      "quantity": 1,
      "radius": 50
    }
  ]
}
```

### Ví Dụ Đầu Ra (n = 1)

R1 thứ nhất giữ nguyên chỗ cũ. R1 thứ hai xoay 90° quanh trọng tâm (30, 40) rồi đặt trọng tâm tại (140, 30):
- Đỉnh (0, 0) có vectơ (−30, −40) tính từ trọng tâm → xoay 90° → (40, −30) → cộng (140, 30) → (180, 0)
- Ba đỉnh còn lại → (180, 60), (100, 60), (100, 0)
- Hình tròn có tâm tại (260, 50)

```json
{
  "placements": [
    {
      "set_id": 1,
      "piece_id": "R1",
      "vertices": [[0,0], [60,0], [60,80], [0,80]]
    },
    {
      "set_id": 1,
      "piece_id": "R1",
      "vertices": [[180,0], [180,60], [100,60], [100,0]]
    },
    {
      "set_id": 1,
      "piece_id": "C1",
      "center": [260, 50]
    }
  ]
}
```

### Ví Dụ Đầu Ra (n = 2)

Toàn bộ mảnh set 2 dời qua phải 400 mm:

```json
{
  "placements": [
    {
      "set_id": 1,
      "piece_id": "R1",
      "vertices": [[0,0], [60,0], [60,80], [0,80]]
    },
    {
      "set_id": 1,
      "piece_id": "R1",
      "vertices": [[180,0], [180,60], [100,60], [100,0]]
    },
    {
      "set_id": 1,
      "piece_id": "C1",
      "center": [260, 50]
    },
    {
      "set_id": 2,
      "piece_id": "R1",
      "vertices": [[400,0], [460,0], [460,80], [400,80]]
    },
    {
      "set_id": 2,
      "piece_id": "R1",
      "vertices": [[580,0], [580,60], [500,60], [500,0]]
    },
    {
      "set_id": 2,
      "piece_id": "C1",
      "center": [660, 50]
    }
  ]
}
```

---

## CAM KẾT VỀ DỮ LIỆU ĐẦU VÀO

- Mọi đa giác là **đa giác đơn**, diện tích lớn hơn 0, không có lỗ, các đỉnh liệt kê **ngược chiều kim đồng hồ**
- Hai đỉnh liên tiếp **không trùng nhau**; các đỉnh có thể thẳng hàng
- Bán kính hình tròn là **số nguyên không nhỏ hơn 1**
- **L, W và bán kính** đều là **số nguyên** (mm). **Tọa độ đỉnh** là **số thực** với tối đa 6 chữ số thập phân
- Một loại mảnh là **ảnh gương** của loại khác → là một loại riêng. Thí sinh **không bao giờ phải lật mảnh**

---

## SỬ DỤNG DỮ LIỆU

### ĐƯỢC PHÉP

- Chuyển file JSON đầu vào sang bất kỳ định dạng hoặc biểu diễn nội bộ nào (SVG, ảnh bitmap, lưới ô, đa giác xấp xỉ, thư viện hình học như Shapely)
- Dùng bất kỳ công thức hình học nào, tính từ các điểm đỉnh hoặc đo trên ảnh, để tìm lời giải

### BẮT BUỘC

- **Đầu ra là JSON** các điểm đặt với tọa độ đỉnh sau cùng như ví dụ trên
- **Không nộp SVG hay ảnh**

### KẾT QUẢ CHÍNH THỨC

- **Chỉ do checker xác định**, bằng hình học **vector chính xác** trên đỉnh và bán kính trong file JSON gốc
- Checker **không đọc SVG hay ảnh** và **không chấp nhận** kết quả đo trên ảnh

### LƯU Ý

**Ảnh bitmap:**
- Có sai số ở biên
- Với độ phân giải 1 mm mỗi điểm ảnh, sai số có thể lớn hơn chính khe 1 mm
- Chỉ một vi phạm khe là lời giải bị tính **n = 0**
- **Nên kiểm tra lại bằng hình học vector trước khi nộp**

**SVG vs Hệ Tọa Độ:**
- Trục y của SVG hướng **xuống**, trục y của đề hướng **lên**

**Hình Tròn Xấp Xỉ:**
- Hình tròn xấp xỉ bằng đa giác sẽ **lệch** so với hình tròn thật mà checker dùng

### KHÔNG ĐƯỢC PHÉP

- Nhận diện bộ test (theo tên file, mã băm, kích thước) để **trả bố cục dựng sẵn**
- **Truy cập mạng** khi chạy
- Lời giải phải **tính bố cục từ dữ liệu đầu vào**

---

## DỮ LIỆU HUẤN LUYỆN

**Thư mục có 1000 file đầu vào**, từ **set_000000.json** đến **set_000999.json**, theo đúng định dạng đầu vào ở trên.

**Các mảnh** là đường viền **rập quần thật** (xem **README.md** trong thư mục).

**Trong các file này:**
- Mỗi file có **6 đến 16 loại mảnh** và **8 đến 40 mảnh** mỗi bộ
- Mỗi đa giác có **4 đến 96 đỉnh**
- Các file đầu vào khác dùng **khác đường viền** hoặc **khác khoảng giá trị**

---

## CÔNG BỐ VÀ CHẤM ĐIỂM

### Công Bố
- Checker và công cụ vẽ SVG hiển thị cách đặt mảnh được **công bố trên trang web** của cuộc thi

### Cách Chấm Điểm
- Sẽ sử dụng **bộ test riêng** để chấm điểm sau khi vào **vòng chung kết**
- Mỗi bộ test được **xếp hạng theo WA nhỏ nhất**, tức **n lớn nhất**

### Xử Lý Lỗi
- Bộ test **không hợp lệ** hoặc **vượt quá 2 phút** có **WA = L × W** và vẫn cộng vào tổng

### Tie-Breaking
- Hai tổng WA chênh nhau dưới **0,01 mm²** được coi là **bằng nhau** và xếp theo **thời gian chạy**

---

## TÀI NGUYÊN CÔNG KHAI

- **Link demo:** https://it-hackathon-2026.vercel.app/
- **Link dataset:** https://github.com/miqua2308/ITHackathon.git

---

## GLOASSARY / NOTES

- **Marker making:** Khâu lập sơ đồ cắt vải, một bước quan trọng trong quy trình sản xuất may mặc để tối ưu hóa việc sử dụng vải
- **Nesting:** Bài toán xếp các hình dạng bất quy tắc vào không gian hạn chế
- **Waste Area (WA):** Vải thừa không sử dụng
- **set_id:** Định danh của bộ (mỗi bộ hoàn chỉnh cần có đủ các loại mảnh)
- **polygon:** Đa giác
- **convex/concave:** Lồi/lõm (trong bài toán này cho phép cả hai)
