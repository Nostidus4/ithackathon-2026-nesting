# exp_V5 — Hiệu suất marker công nghiệp may mặc: 0.84 là thấp hay bình thường? (chỉ đọc tài liệu/web, 2026-12-24)

Phạm vi: chỉ web và đọc tài liệu, không chạy solver. Truy vấn web chỉ dùng thuật ngữ kỹ thuật chung, không có dữ liệu repo.
Nhãn: VERIFIED = tôi đã đọc nguồn (PDF/trang) trong phiên này; UNVERIFIED = chỉ snippet/thứ cấp; [VEN] = vendor tự nói; [IND] = độc lập (bài báo peer-review); [OWN] = suy luận của tôi.
Không lặp lại: D4 (văn liệu cho 0.90), R7 (cơ chế marker, bảng ESICUP, AutoNester-T, HaUI 2026), R1. Chỉ ghi phần MỚI hoặc kiểm lại ở đây; số của R7 chỉ trích dẫn.

## 0. Kết luận ngắn

1. **Không tìm được nguồn độc lập nào cho thấy marker công nghiệp thường vượt 88-90 %.** Số có kiểm chứng: nhà máy 86.72 % (đơn 5 size, khổ 165 cm), tối ưu thực nghiệm tốt nhất trong 120 tổ hợp là 92.73 % (VERIFIED, mục 1). Các bài khác: 71-84 % trên 4 kiểu may (VERIFIED, mục 1). Dải "80-88 % vải dệt thoi, 85-92 % dệt kim" chỉ là bài LinkedIn không nguồn (UNVERIFIED, bỏ qua).
2. **Số mean 0.84 của ta là util = kits x kit_area / diện tích tấm 6000x1500, tức đã tính cả phần đầu/cuối tấm cứng và làm tròn số nguyên kit (R7 mục 0.4)**, trong khi marker công nghiệp báo "hiệu suất = diện tích mảnh / diện tích marker" trên marker dài, đầu cuối không ép tròn. Hai đại lượng không so thẳng được; 0.84 của ta nằm trong dải 0.82-0.88 của số nhà máy đo được, nên **bình thường, hơi thấp so với "tốt nhất"**, không phải bất thường.
3. **Không có nguồn nào đo định lượng free rotation so với 0/180** (mục 2). Với mảnh may, nguồn chỉ cho thấy ngành dùng dung sai nghiêng nhỏ (R7: ~3 độ).
4. Cơ chế công nghiệp duy nhất có số liệu là trộn size/đổi khổ marker (+6 điểm trong một bài), và cả hai đều bị luật của ta loại (cùng một kit, một khổ). Phần còn lại là chất lượng solver; vendor chỉ tự nhận +1-4 % so với phần mềm cũ hoặc thợ tay.

## 1. Số liệu hiệu suất marker, có nguồn

| Số | Điều kiện | Nguồn | Nhãn |
|---|---|---|---|
| Nhà máy 86.72 % (đơn S,M,L,XL,XXL tỉ lệ 1:3:4:3:1, khổ 165 cm, dài 731 cm, Gemini Pattern Designer X17). Tối ưu khổ 164-166 cm + tách tỉ lệ thành 2-3 size/marker: 92.73 % tốt nhất; 10 phân đoạn, mỗi đoạn trung bình 87.99-92.26 %; ô lẻ thấp nhất 85.94 % | một kiểu may, một đơn, chọn tốt nhất trong 120 tổ hợp (selection bias), có đổi khổ cả cm; không nêu tilt, khe, loại mảnh | Nilanto et al., Tekstilna industrija 72(3), 2024, https://scindeks-clanci.ceon.rs/data/pdf/0040-2389/2024/0040-23892403040M.pdf | VERIFIED, IND |
| Hiệu suất marker gốc của 4 kiểu may thật: váy chuông A 82.66-83.51 %, đầm B 71.37-71.98 %, áo blouse C 82.70-83.14 %, blazer D 78.91-79.51 % (theo cặp size 36/50..42/44, marker 2 áo) | marker tạo bằng phần mềm công nghiệp, không nêu rõ tilt; đây là baseline của bài về "thiết kế linh hoạt" | Vilumsone-Nemes, Pešić, Csanák, Fibres & Textiles in Eastern Europe 31(3), 2023, DOI 10.2478/ftee-2023-0029, https://reference-global.com/download/article/10.2478/ftee-2023-0029.pdf (Bảng 2, 4) | VERIFIED, IND |
| Chỉnh nhẹ kích thước kiểu may (rộng -8 cm, dài -3 cm) chỉ nâng 0.1-2.4 điểm hiệu suất (giảm tiêu hao vải 1-7 %); cùng bài ghi "pre-consumer waste 15-25 % vải tuỳ hiệu suất marker" | cùng bài | cùng bài | VERIFIED, IND |
| Marker 1 áo sơ mi 80.39 %, 2 áo 87.14 %, 3-5 áo 87.1-87.9 % (Lectra Modaris, khổ 1.5 m) | R7 mục 3 | https://jst-haui.vn/media/32/uffile-upload-no-title32482.pdf | VERIFIED (R7), IND |
| Hiệu suất tăng tuyến tính theo khổ vải (sig < 0.05), 36 khổ, quần và áo sơ mi vừa người, Gerber; không lấy được phần trăm | Tayyab et al., AUTEX Res. J. 20(4), 2020, 484-496 | snippet/abstract: https://doaj.org/article/f1c3afa4a3a44eb8ab2302679ee9fb1b | UNVERIFIED (không đọc được toàn văn) |
| Quần: thợ tay 76-82 %, CAD 81-85 %, "AI" 89-93 % | một trang vendor | D4 (iFactory), https://ifactoryapp.com/industries/textile-manufacturing/ai-nesting-software-pattern-layout-fabric-savings | UNVERIFIED, [VEN] |
| iFactory blog (snippet tìm kiếm): thợ tay 78-85 %, AI nesting 88-94 %, hơn CAD chuẩn 3-8 % | marketing | cùng trang trên | UNVERIFIED, [VEN] |
| Lectra: "giảm lãng phí vải tới 1 %" (khách hàng Pradhan Mercantile, kèm giảm một nửa thời gian làm marker); lãng phí phòng cắt thường 10-20 % | testimonial, không có điều kiện đo | https://apparelresources.com/technology-news/manufacturing-tech/lectra-unveils-diaminofashion-v6r2/ (và Lectra library "material waste in fashion manufacturing") | UNVERIFIED (snippet), [VEN] |
| Lectra: bản mới tiết kiệm 3-4 % vải so với bản cũ | so với phiên bản trước, không so với thợ tay | snippet tìm kiếm (không có URL gốc cụ thể) | UNVERIFIED, [VEN] |
| Tukatech SMARTmark: tới 3 % so với thợ tay; ~1 % so với marker tự động khác (testimonial) | https://tukatech.com/smartmark/ | UNVERIFIED (snippet), [VEN] |
| Optitex: "tăng hiệu suất tới 2.5 % so với Nest++" | không nêu điều kiện | https://optitex.com/products/marker/ | UNVERIFIED (snippet), [VEN] |
| Gerber AccuNest Multi-Core "1-2 % tốt hơn" | R7 | R2 | UNVERIFIED, [VEN] |
| AutoNester-T: quần 89.1 %, T-shirt 89.0 %, short 88.4 %, váy 94.3 % trong 0.5-1 phút | R7 | https://scai.fraunhofer.de/en/products/software-autonester-t.html | VERIFIED trang (R7), [VEN] |

Theo loại sản phẩm / khổ vải: chỉ có (a) thứ tự độ khó từ bài FTEE 2023: váy ~83 % > blouse ~83 % > blazer ~79 % > đầm ~71.5 % (VERIFIED, nhưng chỉ 4 kiểu, marker 2 áo); (b) hiệu suất tăng theo khổ (Tayyab 2020, UNVERIFIED về số). Tôi không tìm được bảng "quần jeans vs knit vs sơ mi" có nguồn tin cậy. Mọi bảng phổ biến trên mạng (LinkedIn, slide, blog) không có nguồn gốc đo.

Vendor self-claims khác không có số tuyệt đối nào kiểm chứng độc lập; tất cả đều là mức cải thiện tương đối (1-4 %) so với phần mềm cũ hay thợ tay, không phải mức hiệu suất tuyệt đối.

## 2. Ảnh hưởng free rotation so với 0/180

- Không có số định lượng ở bất kỳ nguồn nào tôi tìm được, ngoài R7 (Abeysooriya 2018: 16/18 so sánh free thắng 4 góc, nhưng bin packing). Truy vấn bổ sung tìm "free rotation vs discrete" trên strip packing chỉ trả về arXiv 2509.13329 (sparrow: nói liên tục "hiếm được xét") và arXiv 2503.21009 (branch-and-bound xoay rời rạc, không đọc phần số liệu): UNVERIFIED về số.
- Gerber US 5,508,936 chỉ nói định tính rằng cho phép lệch hướng thì cải thiện sử dụng vải (snippet, UNVERIFIED). Optitex nói "tilt support"-kiểu tính năng, AutoNester-T liệt kê "tilt support" nhưng không có số.
- [OWN] Với mảnh quần áo, phần lớn hình dạng gần chữ nhật/thon nên 0/180 đã gần tối ưu; lợi ích free rotation đến từ ghép cặp so le (interlocking) và lấp khe hở với xoay nhỏ vài độ đến hàng chục độ. Ta đã có free rotation và solver hỗ trợ nó, nên đây không phải chỗ ta thiếu so với ngành (ngành dùng ít tự do hơn ta).

## 3. Ảnh hưởng "lặp cùng một kit" so với marker trộn

- Dữ liệu duy nhất có số: HaUI 2026 (R7): 1 áo 80.4 % → 2 áo 87.1 % → bão hoà ~87.5 %; trộn nhiều size thêm < 0.3 điểm. Nilanto 2024 (VERIFIED, bảng ở mục 1): tách 5 size thành marker 2-3 size và đổi khổ ± 1 cm cho +0 đến +6 điểm, với chênh giữa các tổ hợp tới 7 điểm (85.94 % → 92.73 %), nghĩa là **tổ hợp size chọn đúng quyết định nhiều hơn engine**. Cả hai đều không nói tới marker "lặp một kit nhiều lần".
- Đọc hiểu cho ta [OWN]: marker công nghiệp hiệu suất cao thường nhờ các size lệch nhau ghép khít vào nhau (mảnh nhỏ size này lấp chỗ trống mảnh lớn size kia) và khổ vải được chọn theo lô. Với luật của ta (cùng kit lặp, tấm 6000x1500 cố định) hai đòn bẩy này không dùng được; ta ở đúng chế độ "marker cùng size" mà nguồn cho là thấp hơn trộn, nhưng khoảng cách ở N=2-5 áo chỉ vài điểm và đã bão hoà ở N lớn, nên với 8-35 kit không còn gì để lấy từ việc trộn.
- Không tìm được nguồn đo "single-size marker lặp N kit" so với "ratio marker" ở cùng N lớn. Câu trả lời trung thực: không có số trực tiếp.

## 4. Hàm ý cho ta

- 0.84 mean: **bình thường**, thấp hơn các marker nhà máy tốt (86-88 %) khoảng 2-4 điểm, nhưng ta bị phạt thêm bởi: khe 1 mm, tấm hữu hạn 6 m với biên cứng (marker dài thì phần cuối không đáng kể), làm tròn số nguyên kit (R7: ~5 điểm ở k=8, ~1 điểm ở k=35) và chỉ dùng một kit/tấm. Nếu tính "hiệu suất liên tục" bỏ làm tròn thì số của ta tiến gần 0.86-0.88, ngang marker công nghiệp tốt.
- 0.89 của đội khác: không nguồn công nghiệp nào cho thấy điều đó là mức thường gặp cho marker nhiều size; mức này chỉ gặp ở marker "chọn tổ hợp tốt nhất" (92.73 % Nilanto) hoặc vendor tự nhận. Với luật của ta, 0.89 đòi hỏi hoặc thêm một kit trên nhiều instance (đòn bẩy làm tròn) hoặc đo khác (ví dụ tính trên diện tích dùng thay vì cả tấm). Chưa kiểm chứng được cách tính của họ.

### Cơ chế công nghiệp và áp dụng được không (tiêu chí: phải có khả năng thu hẹp một block >= 3-5 %)

| Cơ chế | Có số liệu? | Hợp luật của ta? | Qua ngưỡng 3-5 %? |
|---|---|---|---|
| Trộn size trong marker (size lệch ghép vào nhau) | +0 đến +6 điểm (Nilanto, chọn tốt nhất) | Không (chỉ cùng kit) | Không áp dụng được |
| Đổi khổ vải theo lô marker | cùng bài, ±1 cm khổ, một phần của +6 | Không (tấm cố định) | Không áp dụng được |
| Tăng số áo/marker (1→2→5) | 80.4 → 87.1 → 87.9 (HaUI) | Đã bão hoà ở 8-35 kit | Không (đã ngoài knee) |
| Dùng marker cũ tương tự làm nghiệm khởi tạo + nén LP (Gerber US 5,703,781) | không có số | Có (warm start từ block đã có) | Chưa rõ; ta đã thử warm-start (H1), chưa thấy +3 % |
| Cây phân cấp: mảnh lớn trước, mảnh nhỏ lấp sau với "clearance" (EP 1 069 521, EP 0 880 910) | không có số | Có | Chưa rõ, cùng ý tưởng với block/hierarchy ta đã có (D23) |
| Tilt nhỏ ~3 độ (Milenkovic) | không có số | Có, ta đã free rotation | Không thêm gì (ta tự do hơn) |
| Chạy lâu hơn / nhiều chiến lược song song (AccuNest MC, Optitex, AutoNester-T) | vendor +1-2.5 % | Có | Không (dưới 3 %) |
| Chọn tổ hợp (kit-block, bề rộng band) tốt nhất bằng thử nhiều, bỏ chọn xấu | 85.9 → 92.7 trong 120 tổ hợp | Có ở dạng "chọn k và chia khối" của ta | Có thể (biên độ ~7 điểm giữa tổ hợp), nhưng là selection bias; ta đã có seed racing đo ≤ 0.2 % |
| Làm tròn/"thêm một kit" (nâng k) | [OWN] 1-5 điểm | Có, là đòn bẩy lớn nhất theo mục tiêu | Có, nhưng không phải cơ chế công nghiệp |

Kết luận cho quy tắc 3-5 %: trong phạm vi tài liệu công nghiệp tìm được, **không có cơ chế nào vừa hợp luật vừa có bằng chứng đạt 3-5 %**; cái duy nhất có biên độ lớn (trộn size/đổi khổ) bị luật của ta loại. Đòn bẩy thực tế còn lại nằm ở số nguyên kit (R7) chứ không phải mật độ.

## 5. Giới hạn trung thực

- Không đọc được toàn văn Tayyab 2019/2020 (Sciendo trả 202 rỗng, DOAJ 403), nên không có số quần/áo sơ mi theo khổ. Các trang vendor chỉ đọc qua snippet tìm kiếm.
- Các số 86.72/92.73 % và 4 kiểu may đã đọc từ PDF thật, nhưng đều là một đơn, một nhà máy/trường, và hiệu suất tính trên marker dài chứ không phải tấm cố định.
- Không có nguồn nào cho ta cách đối chiếu trực tiếp "util = kits x kit_area / diện tích tấm" với hiệu suất marker.
