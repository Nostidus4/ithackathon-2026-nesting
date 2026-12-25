# V5-P4: pocket matching / pre-nesting (H4) — Gate 0: KILL

## Thiết lập
- Code: `experiments/v5_p4_pocket/{pocket.py,gate0.py,gate0_sens.py}`; số liệu: `results/bench/v5_p4_pocket/gate0.json`, `gate0_sens.json`.
- 98 sets: 16 control + 82 lấy đều `set_000000, 000012, ...` (step 12).
- Host = type "large" theo đúng định nghĩa của kas (`orient::s3_map`: quantity x area / kit area >= 0.05, LARGE_SHARE) và có pocket > 50 mm2. Biến thể "all" thêm host có diện tích mỗi bản sao >= 3% kit (kết quả giống hệt).
- Pocket = convex_hull(B) - B.buffer(1.0). Guest = type có diện tích mỗi bản sao < 3% kit area, tôn trọng demand (q_B x số guest <= quantity/kit của guest).
- Đặt guest: 24 góc, raster 1 mm + fftconvolve (margin 0.35 mm), rồi kiểm tra exact shapely: distance(guest, B) >= 1.0, guest nằm trong hull.buffer(2 mm), guest-guest >= 1.0. Greedy: host theo pocket area giảm dần, guest theo area giảm dần.

## Kết quả Gate 0 (98 sets)
- Absorbed small area / kit area: median 0.20%, mean 0.37%, max 2.05% (set_000450); control-16 median 0.21%. Chỉ 3/98 sets >= 1.5%.
- Pocket / kit area: median 10.3%, nhưng pocket là các nêm hẹp: inradius thường 4-12 mm (một số vùng cong lõm 16-21 mm), trong khi guest nhỏ nhất thường có inradius >= 8-10 mm và diện tích 1000-7000 mm2. Small pieces ~12% kit area (median) nhưng gần như không có mảnh nào lọt vào pocket.
- Độ nhạy (estimate về độ chặt của tiêu chí, nhưng đã phá giả định "composite không to hơn hull"): cho phép nhô ra khỏi hull 10 mm -> median 0.82%; 30 mm -> median 2.3%. Cả hai đều đã làm phình footprint composite nên không còn là hypothesis H4.
- Verdict theo ngưỡng: median 0.20% < 1.5% -> **KILL**, không chạy Gate 1 (không tạo instance `v5p4_*`, không có gì để xóa).

## Chưa làm / không chắc
- Chỉ guest < 3% kit; chưa thử guest lớn hơn (ví dụ mảnh trung bình) hay host non-large; chưa thử đặt lại cả cặp 2 mảnh lớn lồng nhau (đã có V3-D8).
- Greedy có thể bỏ lỡ vài cách xếp tốt hơn, nhưng sai số cỡ này khó nâng từ 0.2% lên 1.5% vì giới hạn là hình học (inradius pocket < inradius guest).
