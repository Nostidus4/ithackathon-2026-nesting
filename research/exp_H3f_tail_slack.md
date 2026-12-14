# H3f: tấn công slack cuối vải (granularity) để đạt n+1

Code: `experiments/h3f/` (lib.py, offline.py, off_rot.py, targets.py, trun.py, wrun.py, achieved.py, final.py). Kết quả: `results/bench/h3f/` (offline.json, off_rot.json, targets.json, tblocks.jsonl, achieved.txt, final_{rot,rotwarm,rotfresh}.jsonl + layouts). mini_30, so cặp với H3e (n/UB 0.8471, 600 kit).
CPU: S1 ceiling còn chạy suốt thí nghiệm nên chỉ dùng 2 workers/lần (uptime load ~6-8 trong lúc chạy, ghi trong tblocks.jsonl). Chưa dùng 8 core thật; seed song song được emulate offline (như H3e).

## Kết quả chính
| Cấu hình | n/UB | tổng n | +1 / -1 vs H3e | invalid exact / oracle raw / final |
|---|---|---|---|---|
| H3e | 0.8471 | 600 | - | 0/0/0 |
| rot180 (cùng compute H3e) | 0.8479 | 601 | 1 / 0 | 0 / 1 (repair OK) / 0 |
| rot180 + warm-compress 30 s (target) | 0.8503 | 602 | 2 / 0 | 0 / 1 (repair OK) / 0 |
| rot180 + warm + seed mới T80 (ceiling, ~2x compute) | 0.8529 | 604 | 4 / 0 | 0 / 1 (repair OK) / 0 |

Kiểm lại độc lập các layout cuối bằng `validate(method="exact")` + `oracle_check_many`: 0 invalid.

## Ý tưởng 1: thư viện DP giàu hơn - KHÔNG hiệu quả
Thêm mọi seed (k=1: 4 seed T80; k=2: 2 seed), T10/T20/T40, và block k=3,4 từ H3 p3 như các lựa chọn riêng: n không đổi (600/600, offline.json). Lý do: nhiễu độ rộng giữa seed chỉ cv ~0.6%, best-of-4 so với best-of-2 chỉ ~-0.21%. Block k=3/4 của p3 (T20) kém hơn k=1/2 T80 nên không bao giờ được chọn. H3a có +1 trên set_000925 là do may mắn seed, không tái hiện được. Ngoài ra DP offset theo cặp cho đúng bằng assemble thực (kiểm tra 12 instance, sai lệch 0 mm).

## Phát hiện phụ có ích: xoay 180 độ block
Xoay cả block 180 độ quanh (cx, W/2) là hợp lệ (free rotation, không mirror, không ra khỏi dải). Thêm bản xoay vào thư viện cho DP chọn xen kẽ A / A-quay: set_000070 35 -> 36, các instance khác giảm excess vài mm (925: 6010 -> 6006). Không tốn compute (compose <= 3.8 s).

## Ý tưởng 2: target-width cho block
excess = (độ dài DP của n+1 kit) - 6000, mỗi block chiếm trội cần co `need%` = excess / (số block trội) / width.
Phân bố need% trên 30 instance: median 2.5%; <=0.5%: 4; <=1%: 8; <=1.5%: 10; <=3%: 19; max 7.5%. Nhiễu seed chỉ ~0.6% (best-of-4 ~0.2%), nên chỉ ~8-10 instance (need% <= ~1.4%) có cơ hội. Thử trên 10 instance đó (achieved.txt):
- warm-start compress-only 30 s (`-e 0 -c 30`, từ block tốt nhất): hầu hết chỉ co 0.01-0.08% (block đã hội tụ), trừ set_000903 co 0.64% (block k=2 lớn 1003 mm, compress bị giới hạn thời gian) -> đủ để n 11 -> 12.
- seed mới T80 (2 seed/instance, 2 workers, 80 s): đạt need% ở set_000925 (-1.09% vs cần 0.16%) và set_000693 (-0.76% vs cần 0.43%), nhiều seed khác kém hơn block cũ (+0.1..+2.4%). 925: 17 -> 18, 693: 33 -> 34.
- Reached: 3/10 qua seed mới + 1 qua warm (903) ; 070 giải bằng rot180.
Tỉ lệ "đạt": need% <= 0.5% -> 3/4 qua seed mới/rot; 0.5-1% -> 1/4; >1% -> 0/2.

## Ý tưởng 3: block chiều cao một phần
Không chạy. Phân tích: nếu chỉ co block đuôi (k=1) thì cần median 53% shrink (chỉ 2/30 <= 3%); slack đuôi 100-500 mm nhỏ hơn bề rộng 1 kit nên không nhét thêm kit. Bỏ.

## Schedule thực tế (8 core, <= 110 s)
- rot180: giống H3e (4 job x 2 workers x 80 s) + compose <= 4 s: ~85 s. Thực tế khả thi. (S=1 cho n bằng S=2 trong H3e, nên 4 core còn lại có thể dùng cho bước dưới.)
- + warm compress: sau pha 1, tính excess; instance có need% <= ~1.5% chạy warm compress 4 job x 2 workers x ~28 s trên block trội. Tổng 80 + 28 + compose 4 = ~112 s: hơi vượt; cần pha 1 ~T70 (chưa đo tác động T70 lên chất lượng block, T40->T80 mất ~0.4% độ rộng) -> chưa chứng minh trọn vẹn. Số liệu warm đo ở 30 s, 2 workers.
- seed mới T80: cần thêm pha 80 s, tổng ~165 s: KHÔNG thực tế, chỉ là ceiling (+2 instance nhờ seed).
Lưu ý: mẫu 30 set, mỗi +1 là nhiễu seed; thí nghiệm seed mới chỉ chạy trên 10 instance near-miss được chọn từ excess, kết quả ceiling bị lạc quan (best-of nhiều seed).
