# Third-party Libraries & Code
| Tên | Phiên bản | License | Dùng ở đâu | Ghi chú |
|---|---|---|---|---|
| numpy | 2.5.5 | BSD-3 | phân tích dataset | |
| shapely | 2.2.0 | BSD-3 | phân tích dataset | |
| matplotlib | 3.11.2 | PSF-based | biểu đồ | |
| pandas | 3.1.2 | BSD-3 | phân tích dataset | |
| scipy | 1.18.1 | BSD-3 | cài nhưng chưa dùng | |
| Checker demo BTC (worker JS) | – | không ghi license | chỉ chạy local làm oracle, không phân phối lại | Cần hỏi BTC về quyền dùng |
| sparrow (Gardeyn et al.) | git HEAD | MIT | external/ — chỉ làm mốc tham chiếu | build bằng Rust |
| jagua-rs | (dependency) | MPL-2.0 | dependency của sparrow | |
| pyclipper | 1.4.0 | MIT | harness/baselines | |
| pytest, psutil | 9.2.0 / 7.2.2 | MIT / BSD-3 | test, đo RSS | |
| PackingSolver (F. Fontan) | HEAD 22/12/2026 | MIT | external/packingsolver — chỉ benchmark V3-D5, không phân phối | build cmake; sửa 2 hằng số số luồng cục bộ; kéo theo boost, HiGHS, json... lúc build |
| Dunnock | – | Apache-2.0 | không dùng (chưa cài) | chỉ tham khảo trong khảo sát V3-D5 |
