# 27 — KAS chọn thuật toán theo từng bộ vải và từng khối

**Đề xuất nghiên cứu · 23/12/2026**

**Quyết định đầu tiên nên kiểm chứng** là liệu dùng cùng ngân sách cho hai cách xếp khác nhau có tốt hơn chạy hai seed của cách mạnh nhất hay không. KAS đã có thư viện khối và quy hoạch động (DP), nên có thể thử ngay bằng cách ghép lại các khối đã lưu. Nếu các phương pháp thắng trên những file khác nhau một cách ổn định, ta mới có cơ sở để huấn luyện bộ chọn.

Mục tiêu là tăng **util trung bình trên toàn tấm** và giữ nghiệm hợp lệ trong thời gian cho phép. Mốc 0,90 là mục tiêu nghiên cứu. Chưa có kết quả cho thấy danh mục đề xuất đạt mốc này.

## 1. Vì sao một chiến lược khó phù hợp với mọi bộ vải?

Hai file có điểm gần nhau nhưng cần cách xử lý khác nhau. Trong [phân tích V3-INT](26_weak_sets.md), file 227 đạt 79,22%, còn 297 mm cuối tấm. Phương án thêm bộ sau nén chỉ dài quá 27,88 mm. File 596 đạt 80,05%, đã dùng gần hết 6000 mm và còn 6,41% diện tích tấm ở các lỗ rộng. Phương án thêm bộ lúc bắt đầu phase B dài quá 302,26 mm. Hai số dư được đo ở các bước khác nhau, cần đo lại khi ra quyết định.

![So sánh phần đuôi, lỗ rộng và khe hẹp trong các layout 227, 596 và 295](../results/dataset_analysis/weak_layouts.png)

Với 227, nên thử nén phương án 14 bộ và khôi phục tìm kiếm nếu không nạp được phương án. Với 596, nên thử thay vị trí cả nhóm mảnh quanh lỗ lớn. Với 295, vốn đã đạt 90,87%, cần bảo toàn nghiệm tốt nhất trong mọi lần thử.

Trên dev-50, 9 trong 10 file yếu nhất của M9 tăng một bộ khi chuyển sang V3-INT. Nhóm này đóng góp 70,4% mức tăng trung bình. M9 chạy 100 giây, 8 luồng và V3-INT chạy 300 giây, 5 luồng. Đây là so sánh mô tả. Theo [cận diện tích có xét khe hở](26_weak_sets.md), nếu chỉ cải thiện 20 file thấp nhất của V3-INT và giữ nguyên 30 file còn lại thì trung bình tối đa ước tính khoảng 0,896. Cần cải thiện cả nhóm giữa.

## 2. Ba quyết định của bộ chọn

| Thời điểm | Quyết định | Tín hiệu dùng được |
|---|---|---|
| Khi nhận input | Chọn cấu hình khởi đầu và kích thước khối k | Diện tích bộ, số bản sao, độ lõm, tỷ lệ diện tích của ba loại lớn nhất, chiều dài trục chính so với 1500 mm |
| Khi đã có vài khối | Chọn khối nào giữ lại, job nào được chạy tiếp | Chiều rộng trên mỗi bộ, tốc độ cải thiện, khả năng ghép mép, số lần khối xuất hiện trong phương án n+1 |
| Khi gần hết giờ | Nén phương án n+1, thay nhóm mảnh hoặc tiếp tục tìm khối | Số mm còn dư, lỗ rộng, thời gian từ lần tiến bộ gần nhất, chi phí còn lại |

Mỗi job tạo khối có thể dùng cùng engine Sparrow với cấu hình khác nhau. Các bước sửa nghiệm toàn tấm nhận đầu vào là layout đã ghép. Cần đánh giá hai loại công việc ở đúng giai đoạn của chúng.

| Ứng viên | Vai trò | Bằng chứng và giới hạn |
|---|---|---|
| Free rotation + rot8 | Tìm khối khi cần xoay linh hoạt | [D17](25_seed_structure.md) có lợi ở cấp khối. Đối chiếu thêm với free không bật rot8 |
| S3 cố định | Căn trục mảnh lớn, giữ mảnh nhỏ xoay tự do | [D16](25_seed_structure.md) hẹp hơn mặc định ở giây thứ 10 trên 32/32 cặp thuộc 8 file. Lợi thế giảm dần về cuối |
| S3 rồi mở góc | Dùng cấu trúc sớm làm điểm bắt đầu để nén tự do | 42 giây S3 + 18 giây free có tỷ số rộng trung vị 0,996 so với S3 cố định, khoảng tin cậy chứa 1. Cần xác nhận lợi ích |
| Thay nhóm mảnh trong khối | Đổi hàng xóm quanh lỗ rộng khi nén đã chững | Giả thuyết. So với khởi động lại S3 cùng thời lượng. Lỗ lọt đĩa 40 mm chưa chắc chứa được mảnh cần thêm |
| Squeeze, LP, SLP, recompress | Cứu phương án n+1 gần vừa tấm | Có log nghiệm thành công trong V3-INT. Cần tắt từng thành phần để đo đóng góp riêng |

Trong nhánh D22, rot8 chỉ đề xuất góc cho mảnh được xoay liên tục. Khi S3 đang khóa góc mảnh lớn, hiệu ứng rot8 chủ yếu nằm ở các mảnh còn tự do. Không cộng các tỷ lệ cải thiện từ những thí nghiệm độc lập.

## 3. Đo xem bộ chọn có đáng làm hay không

Gọi Aᵢ là diện tích một bộ trong file i, S = 6000 × 1500 và nᵢₛᵣ là số bộ hợp lệ của solver s với seed r. Lượt không có nghiệm hợp lệ được tính 0. Mỗi file có trọng số ngang nhau.

```text
u(i,s,r) = n(i,s,r) × Aᵢ / S
U(i,s)   = trung bình u(i,s,r) qua các seed
SBS      = max_s mean_i U(i,s)
VBS      = mean_i max_s U(i,s)
Dư địa   = VBS − SBS
```

**SBS** là kết quả của một solver cố định tốt nhất trên tập đang phân tích. **VBS** là kết quả giả định biết trước solver tốt nhất cho từng file. Lấy trung bình qua seed trước khi chọn để giảm việc chọn trúng lượt may mắn. Với ít seed, VBS vẫn có thể lạc quan. Khi đánh giá triển khai, chốt solver đối chứng trên tập phát triển và đo trên tập chưa dùng để chọn.

### Mốc đối chiếu C1

[C1](exp_C1_ai_select.md) đã thử chọn giữa M9 new và base. Tính lại từ [log dev-200](../results/bench/dev200/s0/summary.jsonl) và [diện tích bộ](../results/dataset_analysis/sets.csv), bỏ dòng ALLDONE, ghép theo set và dùng rust_validate.n của seed 0:

| Cấu hình | Mean util toàn tấm |
|---|---:|
| base | 0,820106 |
| new | 0,820313 |
| Chọn kết quả tốt hơn trên mỗi file | 0,822421 |

Chỉ 20/200 file khác số bộ. Khoảng cách tới oracle là **0,002109 util**, tương đương 0,211 điểm phần trăm. C1 còn ghi nhận biến động giữa các seed đủ lớn để làm nhiễu nhãn. Vì vậy phải so mọi danh mục với phương án chạy lại cùng solver bằng seed khác.

### Giá trị của một ứng viên chuyên biệt

Với danh mục P, đặt Mᵢ = max trên các solver trong P của U(i,s). Đóng góp tiềm năng của ứng viên mới b là:

```text
ΔVBS(b | P) = mean_i max(0, U(i,b) − Mᵢ)
```

Một solver thua trên đa số file vẫn đáng giữ nếu thường xuyên thắng ở nhóm mà các solver hiện có đều yếu. Công thức trên chưa trừ chi phí chạy b. Chỉ đưa vào mặc định nếu lợi ích còn tồn tại khi lấy thời gian từ các job khác. Đo cả số file mất bộ và tổng diện tích bộ bị mất.

## 4. Ghép khối từ nhiều solver bằng DP hiện có

Mỗi khối b chứa kᵦ bộ hoàn chỉnh, có chiều rộng wᵦ và hình dạng biên riêng. Lưu nguồn solver, k, seed, thời điểm tìm thấy, layout và biến thể xoay 180°. Giữ cả khối rộng hơn một chút nếu nó ghép tốt hơn với hàng xóm.

Trong [kas-compose](../kas/crates/kas-compose/src/lib.rs), gọi d(a,b) là khoảng dịch gốc khối b khi đặt sau a. Đặt D(q,b) là tọa độ gốc trái nhỏ nhất của khối cuối b trong chuỗi q bộ, theo mô hình ghép từng cặp.

```text
D(kᵦ,b) = 0
D(q,b)  = min_a [D(q − kᵦ,a) + d(a,b)]   khi q > kᵦ
L(q)    = min_b [D(q,b) + wᵦ]
```

Trạng thái không đạt được có giá trị vô cực. Dùng Lib::add_with_rot và Lib::min_extent để sinh chuỗi ứng viên. Sau đó dùng assemble_until để ghép với toàn bộ phần đã đặt, kiểm hình học, số lượng và khe 1 mm trước khi nhận nghiệm. Không dùng chiều dài dự báo của DP làm điểm cuối.

Trong [sched.rs](../kas/crates/kas/src/sched.rs), các slot hiện chủ yếu phân biệt bằng (k, seed). Khi thử nhiều chiến lược, cần thêm mã chiến lược để hai job cùng k và seed không ghi đè nhau. Tách thư viện khối khỏi danh sách job đang chạy để dừng job vẫn giữ được nghiệm. Giới hạn số khối theo chi phí ghép đo được.

**Hai phép đo riêng.** Ghép mọi khối đã lưu từ các lượt độc lập cho biết tiềm năng kết hợp khi bỏ qua chi phí tạo thư viện. Ghép các khối thật sự tìm được trước deadline của một lượt cho biết hiệu quả triển khai. Phép ghép đầu có thể vượt VBS chọn nguyên solver vì được phép dùng khối từ nhiều nguồn.

## 5. Chính sách đầu tiên để kiểm thử

1. Tạo và lưu nghiệm dự phòng hợp lệ. Khởi chạy S3 và free ở các slot có sẵn. Khi chỉ có một slot, chia thời gian tuần tự và tính cả thời gian chuyển trạng thái.
2. Sau mỗi lần cập nhật thư viện, thử ghép, lưu nghiệm hợp lệ tốt nhất và dựng phương án n+1. Nếu chưa có phương án, tiếp tục tạo loại khối còn thiếu.
3. Đo E = chiều dài thật của phương án n+1 trừ 6000 mm. Nếu E dương và khối b lặp m lần, thử nhắm giảm E/m mm mỗi bản sao. Đây là xấp xỉ khi các mép ghép giữ nguyên. Luôn tính lại sau khi thay khối.
4. Thử nén cuối nếu E nhỏ. Nếu E lớn và nhiều lỗ rộng, thử thay nhóm mảnh. Nếu chủ yếu là khe hẹp, thử mở góc có chọn lọc. Nếu bước sửa không nạp được layout, dùng thời gian còn lại cho job đã có. Các ngưỡng phải hiệu chỉnh từ log.
5. Dừng đủ sớm để kiểm tra và ghi output. Chỉ thay nghiệm đã lưu khi nghiệm mới hợp lệ và tốt hơn theo tiêu chí chấm.

Có thể xếp ưu tiên cho hành động a trong cùng một file bằng giá trị kỳ vọng trên mỗi giây:

```text
score(a | xᵢ) = Aᵢ/S × E[Δn | a,xᵢ] / E[thời gian | a,xᵢ]
```

Trong một file, Aᵢ/S là hằng số. Chọn hành động dựa trên khả năng thêm bộ và chi phí. Không chuyển thời gian giữa các file nếu ngân sách áp riêng từng instance. Lúc chưa đủ dữ liệu để ước lượng xác suất, dùng quy tắc ở trên và ghi log. Đặc trưng tại giây t chỉ được dùng thông tin đã có trước hoặc ở giây t.

## 6. Kế hoạch thực nghiệm và điều kiện quyết định

| Bước | Phép thử | Quyết định |
|---|---|---|
| P0. Phát lại log | Lập ma trận file × solver × seed × ngân sách. Chỉ ghép so sánh khi cùng điều kiện. Đo SBS, VBS, ΔVBS và mức tăng do đổi seed | Nếu hai solver thắng trên cùng file hoặc kết quả đảo liên tục giữa các seed, ưu tiên tạo chiến lược khác biệt |
| P1. Ghép thư viện | So hai seed S3, hai seed free, S3 + free, S3 + mở góc. Cùng tổng thời gian và số luồng. Chạy DP và validator trên từng thư viện | Giữ tổ hợp tạo thêm bộ ổn định, kể cả khi trung vị chiều rộng gần hòa |
| P2. Chọn động | So lịch cố định mạnh nhất với quy tắc ở mục 5. Đo cả chi phí phân tích, chuyển job và kiểm tra | Chỉ giữ chọn động nếu cải thiện util so với lịch cố định cùng ngân sách |
| P3. Học từ dữ liệu | Nếu còn dư địa, dự đoán lợi ích mỗi hành động bằng cây nhỏ hoặc hồi quy trước khi thử mô hình phức tạp | So với quy tắc P2 trên file chưa dùng khi huấn luyện, nhóm mọi seed cùng file vào một fold |

**Tập chẩn đoán.** Dùng 847, 021, 621, 227 cho bài toán sát ngưỡng. Dùng 232, 438, 441, 596 cho lỗ lớn. Dùng 422, 513 cho khe hẹp và 295 làm kiểm tra hồi quy. Các file này đã được xem kết quả, chỉ dùng phát triển. Giữ riêng một tập chưa xem để xác nhận.

**Ngân sách.** Tách bảng thử 300 giây, 5 luồng của V3-INT khỏi bảng 100 giây, 8 luồng của M9. Chạy xen kẽ A/B, ghép theo file và seed, tăng số seed với ứng viên sát nhau. Ghi thời gian thực và số luồng thực dùng. So với cùng cấu hình chạy nhiều seed dưới cùng tổng ngân sách.

**Báo cáo.** Mean util toàn tấm, chênh lệch ghép cặp và khoảng tin cậy bootstrap theo file, thắng/hòa/thua theo số bộ, số file +2 bộ, tỷ lệ invalid, wall tối đa. Theo dõi riêng nhóm yếu xác định từ baseline cố định. Báo thêm tỷ lệ đạt 0,90 và 0,92 theo [phân tích mục tiêu](24_util90.md).

**Việc nên làm trước khi viết model.** Dùng các khối D16 còn lưu để so SS với ST trên cùng 8 file, trong đó S là S3 và T là S3 rồi mở góc. [Phân tích width](25_seed_structure.md) cho tỷ số trung vị 0,98437 và 0,98415 so với hai seed free. Câu hỏi còn mở là khác biệt ở biên ghép có giúp DP tạo thêm bộ hợp lệ hay không. Nếu chưa có khối k=1 cho phần dư, bổ sung cùng một thư viện k=1 cho cả hai nhánh và ghi rõ chi phí.
