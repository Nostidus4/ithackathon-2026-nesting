# Cơ sở toán của bước lập kế hoạch cắt

Câu hỏi xuất phát (#F49): hai sơ đồ đứng riêng tiết kiệm 0 m², đi cùng nhau tiết kiệm 3,322 m². Có cần tìm kiếm theo từng cặp tỷ lệ cỡ không? Trả lời ngắn: **không cần duyệt cặp**. Chấm sơ đồ bằng giá đối ngẫu thì luôn nhìn thấy ít nhất một nửa của cặp, và một lần giải LP cho ra cả nhóm sơ đồ cần giác, nhiều nhất bằng số cỡ.

Kiểm bằng số: `python experiments/theory_check.py`.

## 1. Ký hiệu

- `m` là số cỡ, `q ∈ Z^m` là đơn hàng. Mỗi sơ đồ có tỷ lệ cỡ `n ∈ Z^m, n ≥ 0`, chiều dài `L_n`, số lớp `x_n`.
- `C` là kho sơ đồ đã giác. Tổng chiều dài vải ít nhất với kho `C`:
  - số lớp nguyên: `F(C) = min { Σ L_n x_n : Σ n x_n = q, x_n ∈ Z, x_n ≥ 0 }`
  - bỏ điều kiện nguyên: `Z(C)`, cùng bài toán với `x_n ≥ 0`.
- Đối ngẫu: `Z(C) = max { y·q : y·n ≤ L_n với mọi n ∈ C }`. `y_i` là giá trị (mét vải) của một bộ cỡ `i`.
- **Lợi suất** của sơ đồ `n`: `r_n = y*·n − L_n`, với `y*` là nghiệm đối ngẫu tối ưu của kho `C`. Ký hiệu `r⁺ = max(r, 0)`.
- **Mức lợi** của nhóm sơ đồ mới `S`: `G(S) = F(C) − F(C ∪ S)`, và `G_LP(S) = Z(C) − Z(C ∪ S)`.
- **Khe nguyên**: `Δ(C) = F(C) − Z(C) ≥ 0`. Số lớp nhiều nhất của sơ đồ `n`: `u_n = min { ⌊q_i / n_i⌋ : n_i > 0 }`.

## 2. Các mệnh đề

### Mệnh đề 1 (cận trên của mức lợi)
`G(S) ≤ Δ(C) + Σ_{n ∈ S} r_n⁺ u_n`.

*Chứng minh.* Lấy `x` nguyên, khả thi cho kho `C ∪ S`. Với `n ∈ C` có `L_n ≥ y*·n`; với `n ∈ S` có `L_n = y*·n − r_n ≥ y*·n − r_n⁺`. Cộng lại: `Σ L_n x_n ≥ y*·Σ n x_n − Σ_S r_n⁺ x_n = y*·q − Σ_S r_n⁺ x_n`. Vì `n x_n ≤ q` nên `x_n ≤ u_n`, và `y*·q = Z(C)`. Vậy `F(C ∪ S) ≥ Z(C) − Σ_S r_n⁺ u_n`. Lấy `F(C)` trừ hai vế. ∎

**Hệ quả (không có cặp tàng hình).** Nếu cặp `A, B` cho lợi `G({A,B}) > Δ(C)` thì `r_A > 0` hoặc `r_B > 0`. Mọi cặp mang lợi lớn hơn khe nguyên đều có ít nhất một sơ đồ lộ ra khi chấm bằng giá đối ngẫu.

### Mệnh đề 2 (có A rồi thì B tự lộ ra)
Nếu `G_LP({A,B}) > G_LP({A})` thì với **mọi** nghiệm đối ngẫu tối ưu `y'` của kho `C ∪ {A}`: `y'·B − L_B > 0`.

*Chứng minh.* Giả sử có nghiệm tối ưu `y'` với `y'·B ≤ L_B`. Khi đó `y'` khả thi cho đối ngẫu của `C ∪ {A,B}`, nên `Z(C ∪ {A,B}) ≥ y'·q = Z(C ∪ {A})`. Thêm cột không làm `Z` tăng, nên hai giá trị bằng nhau, trái giả thiết. ∎

### Mệnh đề 3 (nhiều nhất m sơ đồ mới)
Tồn tại nhóm `S' ⊆ S` với `|S'| ≤ m` sao cho `G_LP(S') = G_LP(S)`.

*Chứng minh.* LP của `C ∪ S` có `m` ràng buộc đẳng thức nên có nghiệm tối ưu cơ sở với nhiều nhất `m` cột dương. Lấy `S'` là các cột mới trong đó. ∎

Đây là lý do số liệu hồi cứu bão hoà ở 3 tỷ lệ mới (98,6%): đơn có 4 cỡ thì về mặt LP không bao giờ cần quá 4.

### Mệnh đề 4 (khe nguyên nhỏ dần khi đơn lớn)
Nếu mỗi cỡ `i` có sơ đồ một bộ dài `ℓ_i` trong kho thì `Δ(C) ≤ Σ_{n ∈ B} Σ_i n_i ℓ_i`, với `B` là cơ sở tối ưu, `|B| ≤ m`. Cận này không phụ thuộc `q`, nên khe tính theo phần trăm giảm như `1/q`.

*Chứng minh.* Lấy nghiệm cơ sở `x`, làm tròn xuống. Phần thiếu `q − Σ n ⌊x_n⌋ = Σ_B n (x_n − ⌊x_n⌋)` là vectơ nguyên, không âm và không vượt `Σ_B n`. Bù bằng sơ đồ một bộ, tốn nhiều nhất `Σ_B Σ_i n_i ℓ_i`; phần đã làm tròn xuống tốn không quá `Z(C)`. ∎

### Mệnh đề 5 (được phép bỏ sơ đồ nào)
Với kho `C ∪ {n}`: nếu `−r_n ≥ Δ(C)` thì thêm `n` không giúp kế hoạch tốt lên.

*Chứng minh.* Kế hoạch dùng `x_n ≥ 1` tốn ít nhất `y*·q − r_n x_n ≥ Z(C) + Δ(C) = F(C)`. ∎

Chiều ngược lại mới quan trọng: sơ đồ có `−r_n < Δ(C)` mà chưa vào kế hoạch thì **chưa được vứt**. Kết luận tính theo kho hiện tại; khi có cột mới thì giá `y*` đổi, nên cần giữ dư ra một khoảng.

### Mệnh đề 6 (bỏ qua một tỷ lệ trước khi giác)
`L_n ≥ L_min(n) = max( A_n / W, chi tiết dài nhất của n )`, với `A_n` là diện tích chi tiết. Nếu `y*·n ≤ L_min(n)` thì dù giác giỏi đến đâu, `n` cũng không làm `Z` giảm. Nếu lượt giác đã đạt `L_min(n)` thì dừng được ngay.

*Chứng minh.* Diện tích và chiều dài chi tiết cho cận dưới. Từ đó `r_n = y*·n − L_n ≤ 0`, rồi dùng Mệnh đề 1 cho LP (`Δ = 0`). ∎

### Mệnh đề 7 (vì sao phải lấy mẫu, không chỉ dùng dự đoán trung bình)
`F` là hàm lõm của vectơ chiều dài `L`. Với `L` ngẫu nhiên: `E[F(L)] ≤ F(E[L])`.

*Chứng minh.* `F` là min của các hàm tuyến tính theo `L`, nên lõm; bất đẳng thức là Jensen. ∎

Tức là lập kế hoạch bằng chiều dài trung bình luôn đánh giá thấp phần tiết kiệm có thể có. Chênh lệch đó là giá trị của việc thử thêm, và lấy mẫu Thompson khai thác đúng phần này.

## 3. Kiểm trên dữ liệu thật

Kho cũ: commit `dc7662f`. Sơ đồ mới: commit `65f99e5`. 10 đơn 4 cỡ.

- **Mệnh đề 1:** 120 nhóm từ 1 đến 4 sơ đồ mới, 0 lần vi phạm.
- **Mệnh đề 3:** ở mọi đơn, nghiệm LP dùng nhiều nhất 3 sơ đồ mới. Chỉ thêm đúng nhóm đó, kế hoạch số nguyên đạt **94,2%** tổng mức lợi (27,54 trên 29,23 m²), không phải duyệt cặp nào.
- **Mệnh đề 4:** khe nguyên của kho cũ từ 0,00 đến 0,61 m² mỗi đơn, trong khi mức lợi của sơ đồ mới lên tới 12,09 m².

**Cặp của 44720**, `A = (0,0,2,3)`, `B = (2,0,6,2)`:

| | Chỉ A | Chỉ B | Cả hai |
|---|---|---|---|
| Lợi, số lớp nguyên (`G`) | 0 m² | 0 m² | 3,322 m² |
| Lợi, bài LP (`G_LP`) | **3,090 m²** | **2,521 m²** | 4,068 m² |
| Lợi suất `r` theo kho cũ | **+0,183 m/lớp** | **+0,186 m/lớp** | |

Hai sơ đồ này **không hề vô dụng khi đứng riêng**. Số 0 xuất hiện vì kho cũ chỉ lưu 5 tỷ lệ, quá ít để ghép thành số lớp nguyên đúng đơn. Trong bài LP, hai sơ đồ còn hơi thay thế nhau (4,068 nhỏ hơn 3,090 + 2,521), không phải bổ trợ. Sau khi có A, lợi suất của B tăng lên +0,278, đúng như Mệnh đề 2.

## 4. Đề xuất sau khi sửa

| Đề xuất ban đầu | Sửa thành | Căn cứ |
|---|---|---|
| Duyệt 15 đến 45 cặp, tính `S(A,B)` bằng MILP | Giải **một** LP trên kho và các tỷ lệ dự đoán, nhận **cả nhóm** cột mới của nghiệm (nhiều nhất `m`) | MĐ 3 |
| Chấm sơ đồ bằng mức lợi MILP khi đứng riêng | Chấm bằng lợi suất `r_n` | MĐ 1, 2 |
| (chưa có) | **Không vứt** sơ đồ có `r_n > −δ`, `δ` lớn hơn khe nguyên một chút; giữ một kho chung qua các lần chạy | MĐ 5 |
| Dừng sớm khi chạm cận hình học | Thêm phép lọc trước khi giác: bỏ `n` nếu `y*·n ≤ L_min(n)` | MĐ 6 |

**Giữ cam kết chạy cả nhóm có lợi bao nhiêu?** Giả sử sau khi có A, mỗi lượt chọn trúng B với xác suất `w`, các lượt độc lập. Xác suất vẫn bỏ sót B sau `J` lượt là `(1 − w)^J`. Với `w = 0,1`: `J = 40` (8 luồng, 10 phút) còn 1,5%; `J = 280` (64 luồng) gần bằng 0. Mô hình này dự đoán lợi ích **nhỏ**, và càng nhiều luồng càng nhỏ. `w` thật chưa đo.

## 5. Điều toán chưa nói được

- Các mệnh đề coi `L_n` là đã biết. Phần khó nhất vẫn là giác cho `L_n` ngắn, và toán ở đây không nói gì về việc đó.
- Mệnh đề 2 và 3 đúng cho LP. Với số lớp nguyên, sai khác bị chặn bởi khe nguyên.
- 94,2% là phân tích hồi cứu trên sơ đồ đã tìm ra, không phải mức tăng khi chạy thật.
