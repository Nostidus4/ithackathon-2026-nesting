# Kết quả và chỗ còn yếu

Cập nhật: 27/12/2026, 00:10. Chi tiết từng thực nghiệm nằm trong issue tương ứng.

## 1. Tóm tắt

- **Gộp 11 đơn theo công thức mục 7 của đề: 89,77%, trung bình cộng 90,27%** (bản tốt nhất của từng đơn). Lúc 15:25 là 88,45%.
- **Đơn cao nhất: dev3, 95,15%.** Có 6 đơn trên 90%. Giải thích thuật toán chi tiết: `docs/GIAI_THICH_THUAT_TOAN.pdf`.
- **Bấm một lần, 10 phút:** trung bình 88,74%, gộp 88,68% trên 10 đơn nhiều cỡ (Modal 8 luồng, seed 7, mỗi đơn 1 lượt, đều dưới 600 giây, 10/10 hợp lệ). Đây là con số gần nhất với một đơn mới; bảng kỷ lục là kết quả tìm nhiều giờ cho đúng các đơn này.
- **Cách đạt kỷ lục mới:** gom sơ đồ của nhiều lần chạy, đúc thêm sơ đồ nhỏ, ghép tiếp, rồi dồn 4 nhân nén từng sơ đồ được chọn. Mất khoảng 26 phút mỗi đơn 4 cỡ trên 8 nhân (tính từ thời gian đặt cho từng bước); dev3 chỉ có 1 cỡ, đo thật 19 phút 25 giây trên Mac. Chưa so với cách cũ chạy cùng ngần ấy thời gian, nên chưa biết bao nhiêu phần tăng là nhờ chạy lâu hơn.

Chạy lại và kiểm tra (trong thư mục `finals/`):

```
python experiments/record.py run 9968      # chạy cả dây chuyền cho một đơn, chỉ ghi đè khi tốt hơn
python experiments/record.py turn 9968     # từ sơ đồ tự do đã có, xoay lại cho chế độ mỗi bộ một chiều (cần có results/records/9968)
python experiments/refine.py run OUT.jsonl 60 1    # nén tiếp từ mọi kỷ lục trong 60 phút, seed 1; sau đó: refine.py merge OUT.jsonl
python experiments/record.py check         # kiểm tra lại mọi sơ đồ đã lưu trong results/records và results/records_per_set
```

## 2. Từng đơn

Xoay tự do, không giới hạn. Sơ đồ của cả 11 đơn lưu ở `results/records/`, đã kiểm tra lại từ file đã lưu. Cột cuối là chế độ mỗi bộ một chiều (0° hoặc 180°), 10 đơn nhiều cỡ, lưu ở `results/records_per_set/` (số lấy từ `record.py check`).

| Đơn | Lúc 15:25 | Tốt nhất | Tăng | Mỗi bộ một chiều (`per_set`) |
|---|---|---|---|---|
| dev3-105-pcs | 94,98 | **95,15** | +0,17 | chưa có |
| Z80252 | 90,94 | **92,08** | +1,14 | 91,08 |
| IN51 | 90,26 | **91,47** | +1,21 | 90,39 |
| 282626 | 90,93 | **91,60** | +0,67 | 90,57 |
| 44720 | 90,38 | **91,71** | +1,33 | 90,39 |
| 54304 | 88,60 | **90,44** | +1,84 | 88,78 |
| PPJ-QJM-002-100CT | 88,92 | **89,58** | +0,66 | 88,51 |
| 232161 | 87,51 | **89,26** | +1,75 | 87,55 |
| 228 | 86,67 | **87,63** | +0,96 | 85,31 |
| V3207-BLUE | 85,42 | **87,81** | +2,39 | 85,08 |
| 9968 | 84,99 | **86,28** | +1,29 | 84,69 |
| **Gộp 11 đơn** | **88,45** | **89,77** | **+1,32** | 88,17 (10 đơn, không có dev3) |
| **Trung bình 11 đơn** | | **90,27** | | 88,23 (10 đơn) |

Từng bước góp bao nhiêu (trung bình, một lượt mỗi đơn): sơ đồ nhỏ +0,14; ghép tiếp khoảng +0,2; chặng cuối dồn 4 nhân khoảng +0,5; rút ngắn cuối khoảng +0,1 điểm.

### Vải mất ở đâu (mổ xẻ 10 đơn, sơ đồ 4 bộ cỡ giữa, 3 sơ đồ tốt nhất trong 8 seed)

- **Phần lớn là hở rộng, không phải khe hẹp.** Ở 5 đơn yếu nhất, chỗ hở rộng từ 20 mm trở lên chiếm khoảng 78 đến 83% vải thừa. Vì vậy chỉ nén thêm thì không đủ.
- **Thân trước xếp tệ hơn thân sau.** So với cách lặp lại tốt nhất tìm được của chính mảnh đó, vải hở quanh thân trước gấp 2,1 đến 3,5 lần, còn thân sau 1,3 đến 1,6 lần (đơn 9968, 228, PPJ, 232161). Mốc này giả định vải rộng vô hạn nên không đạt tới được, chỉ dùng để so giữa các mảnh.
- Ép mảnh lớn vào lưới đẹp đã thua ở vòng trước (V3-D3, D6, D8, D18), vì mép và hai đầu làm mất lợi thế.

## 3. Yếu ở đâu, nên sửa gì

1. **Rập lõm** (nách, cổ, đáy quần). Tương quan giữa độ lõm và hiệu suất là -0,81 trên 10 đơn. Phá và xếp lại cục bộ (#64) đã thua; hướng còn mở là chuỗi găng (#78) và xếp mảnh nhỏ sau (#80).
2. **Sơ đồ nhiều lớp nhưng chưa nén kỹ.** Vải phí nhân với số lớp, nên cần dồn công vào chúng. Thấy rõ ở 9968, 232161, IN51. Nếu mọi sơ đồ của 9968 đạt bằng sơ đồ tốt nhất của chính nó thì thêm khoảng 1,2 điểm; 232161 khoảng 1,3 điểm. Đây là mốc lạc quan, vì vẫn phải cắt đúng số lượng từng cỡ. Dồn 4 nhân ở chặng cuối (#79) có lợi rõ.
3. **Thời gian chạy ngắn.** Từ 240 lên 960 giây trên Colab: 228 +0,98, 232161 +1,42, 44720 +0,85 điểm (mỗi đơn 1 lượt). Đề chỉ xét thời gian khi hai nhóm chênh không quá 1 cm vải.
4. **Chế độ một chiều.** Mất 0,5 đến 8,4 điểm so với tự do, nặng nhất ở 228. Hầu hết thực nghiệm mới chỉ chạy ở chế độ tự do. Cách xoay sơ đồ tự do (F33) kéo `per_set` lên, nhưng **chỉ khi đã có sơ đồ tự do chạy khoảng 26 phút**: trong cùng tổng thời gian nó bằng planner `per_set` thường (+0,00), vì sơ đồ tự do chạy 126 giây mới chỉ ngang mức `per_set` tự đạt sau 300 giây, chưa có gì để mượn. Kết luận: dùng cho dây chuyền sơ đồ dài, không dùng cho bấm một lần.

## 4. Thực nghiệm

| Hướng | Issue | Kết quả | Trạng thái |
|---|---|---|---|
| Sửa lỗi dừng sớm khi ít tỷ lệ cỡ, tới 16 bộ cho rập ít chi tiết | #70 | dev3: 62,3% lên 95,0% | **Đã vào main** |
| Rút ngắn cuối bằng quy hoạch tuyến tính | #51 | Bớt 0,35 đến 0,56% vải, 8/8 lượt có lợi | **Đã vào main** |
| Nén dài từ giữa giờ (lc50) | #44 | +0,12 điểm (sai số chuẩn 0,10; 16 cặp) | Chưa đủ chắc |
| Engine tính 4 làn | #54 | Nhanh hơn 31% trên Mac, nhưng cả đơn trên x86: -0,02 [-0,20; +0,15] | Không merge |
| Engine nhanh hơn: thoát sớm, PGO, LTO | #89 | Thoát sớm: +8% tốc độ, độ dài -0,04% [-0,34; +0,27]; PGO chậm hơn 21% | Không merge |
| Giảm số cực của engine | #72 | Cả đơn +0,47 điểm [0,34; 0,59], thắng 26/30 cặp | **Đã vào main** |
| Phá rồi xếp lại | #64 | Kém nén liên tục 0,79% | Loại |
| Học tăng cường chọn bước phá | #68 | Kém nén liên tục 1,4% | Loại |
| Bầy Săn (parallel tempering) | #71 | Sơ đồ dài hơn cách tốt nhất 1,1%, thua 4/4 bộ | Loại |
| Giải chính xác từng vùng hở | #77 | Kém nén liên tục 0,46 đến 1,40% trên 12 sơ đồ; 95% cửa sổ 5-9 chi tiết đã tối ưu | Loại |
| Nở dần: co chi tiết nhỏ rồi phồng lại | #81 | Cả đơn +0,06 điểm [-0,06; +0,17], thắng 17/30 | Không merge |
| Chuỗi găng | #78 | Hơn chọn ngẫu nhiên 0,21% [0,10; 0,33], ngang engine (+0,03% [-0,13; +0,20]) | Đang đo lại với code nhanh hơn |
| Chặng cuối dồn 4 nhân mỗi sơ đồ | #79 | Cùng tổng thời gian: +0,18 điểm [0,05; 0,30], thắng 15/20 cặp | **Có lợi**, có trong `record.py`, chưa vào app |
| Giới hạn thuật toán hay dữ liệu | #80 | Bài có đáp án: engine vẫn dài hơn đáp án 2,95% [0,7; 5,2], nên một phần là do thuật toán | Đang chạy |
| Góp Gạo: gom sơ đồ của 4 lần chạy | #90 | +0,18 điểm so với giữ lần tốt nhất [0,09; 0,27], 10/10 đơn | **Có lợi**, có trong `record.py` |
| Viên Gạch Vàng: 40 seed ngắn cho sơ đồ 3 bộ một cỡ | #92 | Thêm vào rổ chung: +0,14 điểm (232161 +0,41; 54304 +0,37; PPJ và 44720 bằng 0) | Có trong `record.py`, chưa so cùng thời gian |
| Lai nở dần và chuỗi găng | #84 | Ngang chạy tiếp bình thường | Loại |
| Đua loại sớm | #86 | Tính lại trên số liệu cũ: +0,10% | Tạm dừng |
| Lai hai sơ đồ | #55 | Dài hơn 0,87% | Loại |
| Thông số engine cho 0°/180° | #45 | Không giữ được lợi khi đổi seed | Loại |
| Mô hình học trước | #47 | Seed 0 +0,20, seed 1 -0,43 | Loại |
| Xoay sơ đồ tự do rồi tìm tiếp cho chế độ mỗi bộ một chiều | F33 | Từ sơ đồ tự do đã có: +1,01 điểm [0,73; 1,28] so với planner `per_set` thường 140 giây, thắng 19/20 (10 đơn x 2 seed), gộp 86,75 lên 87,78. **Cùng thời gian thì không có lợi**: Modal 8 nhân, 300 giây, 42% chạy tự do, 13% xoay, còn lại `per_set`, so với `per_set` thường 300 giây: +0,00 [-0,45; +0,65], thắng 3/10, gộp 87,38 so với 87,35 | Có trong `record.py turn`; chỉ có ích khi đã có sơ đồ tự do tốt (khoảng 26 phút mỗi đơn), không dùng cho một lần bấm |
| Hé khe 0,05 mm rồi nén tiếp từ kỷ lục | #109 | Kỷ lục không nén tiếp được vì chi tiết chạm nhau, engine nới ra 4%. Sau khi hé khe: vòng 1 ngắn hơn ở 20/20 sơ đồ, gộp 89,26 lên 89,37; vòng 2 lên 89,40, gần cạn. Tìm lại từ đầu 11 phút x 8 nhân: 3/20 máy vượt kỷ lục | `experiments/refine.py` |
| Thay cỡ, giữ khung: đổi vài bộ của sơ đồ tốt sang cỡ khác rồi nén lại | #115 | Từng sơ đồ, 240 giây: +1,83 điểm so với xếp từ đầu [1,58; 2,07], 10/10 đơn. Săn kỷ lục 35 phút x 8 nhân mỗi đơn: 7/10 đơn vượt kỷ lục, trung bình 89,93 lên 90,07; thêm hai vòng (vòng sau có nhân bản khối) lên 90,18 | `experiments/swap.py` |
| Beam cả sơ đồ: nhiều khung ngắn, loại dần | #118 | Từng sơ đồ ngắn hơn 0,26% [0,07; 0,46], nhưng cả đơn 10 phút hòa: −0,02 điểm [−0,34; +0,31]. Tắt | nhánh `finals/f42-beam` |
| Học mảnh nào nằm cạnh mảnh nào | #119 | Không đoán được chiều dài trên phần giữ kín, 6 đơn. Dừng | nhánh `finals/f44-contact` |
| Mượn khung mảnh lớn giữa các đơn giống nhau | #121 | Từng sơ đồ +0,44 điểm [0,16; 0,68], 58/80, 5 đơn quần. Cả đơn chưa đo; cần hỏi BTC trước khi đưa vào app | nhánh `finals/f46-library` |
| Ghép răng cưa: hai chi tiết lõm lồng nhau thành một khối trước khi giác | #110 | Bấm một lần, 140 giây: +0,51 điểm trên 3 đơn có cặp như vậy, 15/18; ở 600 giây chưa rõ (+0,20, 3/6). Đã bật trong planner | `server/pairs.py` |
| Xếp chi tiết dài theo hàng làm điểm xuất phát | #112 | Không hơn cách cũ khi đối chứng cùng thiết lập (-0,05% [-0,44; +0,35]) | nhánh `finals/f39-rows` |
| Siết rồi thả: xoay về `per_set`, rồi thả lại cho tự do | F33 | Kém nén liên tục thường trong 4 cặp đầu, nên dừng sớm. Bằng chứng yếu | Loại |

**Độ nhiễu (#49):** cùng thuật toán, chỉ đổi seed, 4 đơn gộp lệch khoảng 0,19 điểm. Chênh 0,1 đến 0,2 điểm sau 1 đến 2 lượt chưa nói lên điều gì. Nên so ghép cặp trên cả 10 đơn, ít nhất 2 seed.

## 5. Có tới 95% cả bộ được không

Ước lượng, không phải chứng minh: mốc lý tưởng của 228 là 94,2% khi mảnh lớn xếp theo lưới tốt nhất tìm được, mảnh nhỏ khít 100% và vải rộng vô hạn. Mục tiêu thực tế cho 4 đơn phát triển là khoảng 89%. Mật độ tốt nhất đã công bố trên các bộ rập may chuẩn quốc tế là 92,6% (Trousers, bài báo sparrow).

## 6. Bạn có thể làm gì

1. Chạy `experiments/record.py run <đơn>` trên máy của bạn với `--runs 8` hoặc `--seeds 80`, ưu tiên 9968, V3207, 228. Script chỉ lưu khi tốt hơn; nếu có kỷ lục mới thì commit file trong `results/records/`.
2. So công bằng: planner cũ chạy 26 phút với cả dây chuyền 26 phút, cùng máy.
3. Đo hai chế độ `per_set` và `one_way`.
4. Nhìn sơ đồ của 9968 và V3207 trong app, ghi lại chỗ hở lớn và cách bạn sẽ dời chi tiết.
5. Hướng mới: tạo issue, nhánh, ghi kết quả vào issue, rồi mở PR có `Closes #N`.
