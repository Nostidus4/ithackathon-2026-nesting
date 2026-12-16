# Tóm tắt chi phí vận hành và hiệu quả kinh tế KAS-AI (cho proposal)

Nguồn đầy đủ: docs/business/KAS-AI_chi_phi_van_hanh.docx/.pdf; script experiments/business/cost_model.py. Mọi đơn giá, sản lượng, giá máy, công suất, nhân công là **giả định minh họa**, không phải thống kê ngành.

## Đoạn văn ngắn (dán vào proposal)
KAS chạy hoàn toàn trên CPU của một máy 8 nhân thông thường (một file ~1,5 MB, RAM đỉnh ~108 MB, không GPU, không mạng, không phí bản quyền: sparrow MIT, jagua-rs MPL-2.0). Một máy xử lý tuần tự 36 marker/giờ (864/ngày) ở ngân sách 100 s, hoặc 360 marker/giờ ở 10 s với chất lượng thấp hơn khoảng 1,5% số kit/tấm (n/UB 0,8361 so với 0,8490). Với giả định minh họa về phần cứng (25 triệu đ, khấu hao 48 tháng), điện (30 đến 65 W; biểu giá điện sản xuất <6 kV 1.987 đ/kWh theo QĐ 1279/QĐ-BCT) và nhân sự (10 giờ/tháng), chi phí vận hành ước tính cỡ 2,5 triệu đ/tháng, tương đương ~26 đ/marker (tính riêng máy và điện, 100 s, chạy liên tục). Mức tiết kiệm vải đo được 2,9% đến 7,7% trên mỗi kit tương ứng, theo công thức V x s x P, 43,5 triệu đ/tháng (50.000 m, 30.000 đ/m, 2,9%) đến 220 triệu đ/tháng (100.000 m, 40.000 đ/m, 5,5%), nên thời gian hoàn vốn (đầu tư ban đầu giả định 55 triệu đ) cỡ vài ngày đến ~6 tuần; ngay cả khi chỉ hiện thực hóa 20% mức tiết kiệm cơ sở thì hoàn vốn ~38 ngày. Điểm hòa vốn khoảng 550 đến 2.900 m vải/tháng. Dự báo vải/kit mất ~1 ms/đơn, sai số 1,89% (hoặc 1,37% sau 2 s chạy kas, eval-200). Các con số trên cần kiểm chứng bằng pilot 2 đến 4 tuần với dữ liệu thật; chưa so với CAD thương mại.

## Bảng
| Chỉ số | Giá trị | Tính chất |
|---|---|---|
| Thông lượng 100 s / 60 s / 30 s / 10 s | 36 / 60 / 120 / 360 marker/giờ | Đo (tuần tự, 1 máy 8 nhân) |
| n/UB tương ứng (mini_30) | 0,8490 / 0,8490 / 0,8434 / 0,8361 | Đo |
| Chi phí vận hành | ~2,52 triệu đ/tháng (máy 0,52 + điện ≤0,15 + nhân sự 0,6 + triển khai quy đổi 1,25) | Giả định minh họa |
| Điện theo biểu giá | 1.987 đ/kWh (sản xuất <6 kV), 3.152 (kinh doanh <6 kV), chưa VAT, từ 10/5/2025 | Nguồn: QĐ 1279/QĐ-BCT (moit.gov.vn; luatvietnam.vn; hethongphapluat.com; truy cập 16/12/2026) |
| Đám mây tùy chọn | Azure Standard_F8s_v2 (8 vCPU) Linux SEA 0,392 USD/giờ; ~69 USD/tháng nếu 176 giờ | Nguồn: Azure Retail Prices API, 16/12/2026; hiệu năng chưa đo với KAS |
| Tiết kiệm/tháng | 43,5 / 110 / 220 / 1.100 triệu đ (kịch bản 50k m-30k đ-2,9% / 50k-40k-5,5% / 100k-40k-5,5% / 500k-40k-5,5%) | V x s x P, đầu vào giả định |
| Hoàn vốn | ~39 / ~15 / ~8 / ~1,5 ngày (cùng thứ tự); stress 20% hiện thực hóa: ~38 ngày (cơ sở), ~7 tháng (thận trọng) | Tính |
| Hòa vốn | ~550 đến ~2.900 m vải/tháng tùy s và P | Tính |
| Sai số dự báo vải/kit | 1,89% (chỉ đặc trưng) / 1,37% (+2 s kas) | Đo, eval-200 |
| Mua vải conformal (α=5%) | thiếu 5,3%, dư +1,1% (so với quy tắc n-1: 0% thiếu, dư +8,9%) | Đo, CV lồng 400 bộ |

## TODO (số chưa final, không có trong báo cáo kinh doanh)
- TODO: kết quả fresh150 của bộ dự báo (mô hình hai giai đoạn t=5 s đóng băng: CV exact-n 79,1%, MAPE vải 1,31%) chờ kas chạy xong và chạy eval_fresh.py một lần; thay các số dự báo ở trên nếu proposal dùng số fresh150. Báo cáo kinh doanh chỉ dùng số eval-200 (mục 3 và 8 của research/exp_AI_forecast.md), do research/exp_AI_forecast.md đang được mở rộng.
- TODO: phần ước lượng hai giai đoạn t=5 s (79,1% CV) chưa dùng trong báo cáo kinh doanh; có thể bổ sung sau khi fresh150 xong.

## Cảnh báo bắt buộc khi trích dẫn
Truyền thống = cài đặt do nhóm tự viết, không phải CAD thương mại; mẫu 30 bộ rập, một seed; s nhân cho toàn bộ lượng vải là lạc quan.
