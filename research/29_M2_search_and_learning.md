# M2 — Học từ lần tìm kiếm thất bại

## Quyết định

Thử trong exploration của block trước M3. Ưu tiên một phép thử nới tạm chiều dài và đổi vị trí có đối chứng. Sau đó mới xét học chọn động tác nếu dữ liệu cho thấy cùng một trạng thái có cả động tác thắng và thua. Chưa có mức tăng util nào từ các đề xuất này. Phần đã chạy là phát lại log và một mô hình logistic nhỏ.

## Bằng chứng trong repo

- [D28](exp_V3_D28_blocking_duals.md) đo gỡ mảnh ở layout 227 có 13 kit. [D30](exp_V3_D30_discrete_neighbourhood.md) thử trên 14 kit. Trên chính plan 14 kit, gỡ 276, 277, 279 rút 27,99 mm so với tổng riêng 8,35 mm. Cả hai cách đặt lại đều không sinh được vị trí cho nhóm này. Không có layout mới trong 20 lượt gỡ và đặt lại. Mức rút sau khi gỡ là nhãn kém cho quyết định đổi cấu trúc. Đây cũng chưa phải chứng minh vô nghiệm liên tục.
- D30 chỉ chạy đầy đủ hai nhánh nhóm lớn trên 227 và một phần 021. Đối chứng dịch cứng nửa phải vi phạm khe. Báo cáo chưa tái lập được lần đóng 227 ở biên 0,0007 mm. Phải so cùng file plan, binary, lịch biên, số luồng và validator, lưu hash. Dừng bản CP-SAT hiện tại.
- [D29](exp_V3_D29_double_lattice_seams.md) ở 596 có lợi thế thân 360 mm nhưng dư phí 372 mm, mốc so sánh 15 kit là ngoại suy. Tránh ghép hai nửa cứng. [D23](../.claude/worktrees/v3-d23/research/exp_V3_D23_structure_moves.md) đã thử phá nhóm và sửa ở bề rộng bị ép. [D17](../.claude/worktrees/v3-d17/research/exp_V3_D17_search_mods.md) có tín hiệu rot8, còn hướng lấy mẫu theo tiếp xúc và lỗ trống không vượt đối chứng. Giữ rot8 và lịch D22 như nhau giữa các nhánh.
- [Code M2](../kas/crates/sparrow/src/optimizer/explore.rs) giữ các nghiệm còn va chạm ở cùng chiều rộng, xếp theo loss, lấy mẫu thiên về loss thấp rồi gọi disrupt_solution. Pool được xóa khi giảm được chiều rộng. [Sparrow](https://arxiv.org/pdf/2509.13329) đã dùng GLS để chuyển va chạm giữa hàng xóm. Chỉ thêm trọng số cho cặp đang va chạm dễ trùng cơ chế sẵn có.

## Phát lại log và thử ML

Chạy từ gốc repo bằng `OPENBLAS_NUM_THREADS=1 .venv/bin/python experiments/analysis/m2_replay.py`. Cần hai thư mục log cục bộ trong worktree D17 và D9, cùng file official. Không ghi tọa độ. Chọn dòng cuối nếu trùng set và seed trong một cấu hình.

D17 có 6 set × 10 cấu hình đủ dữ liệu × 3 seed, k=2, 60 giây, 2 worker. Với từng cặp seed cùng cấu hình và set, xem hai trace đến t, giữ một seed đến 60−t. Đối chứng là kỳ vọng một seed ngẫu nhiên chạy 60 giây. Điểm là trung bình của 100 × (1 − 2w_chọn(60−t)/(w_a(60)+w_b(60))). Dùng chiều rộng Sparrow trong trace cho lợi ích và width xuất cuối cho nhãn thắng. Đây là mô phỏng cắt trace, không đổi lịch explore/compress hay đo chi phí tạm dừng.

Mô hình logistic theo cặp dùng hiệu log chiều rộng ở ¼, ½, ¾, cuối cửa sổ, log số cải thiện và thời gian từ lần cải thiện cuối. Chuẩn hoá RMS trên tập train, L2=10 trên tổng loss, không intercept. Giữ trọn một set để kiểm tra và xoay qua 6 set.

| t (s) | Đúng nếu chọn hẹp hơn | Tiết kiệm chiều rộng | Đúng với logistic | Tiết kiệm với logistic |
|---|---:|---:|---:|---:|
| 10 | 62,78% | +0,083% | 58,89% | +0,043% |
| 20 | 67,22% | −0,082% | 65,56% | −0,127% |
| 30 | 76,67% | −0,586% | 74,44% | −0,599% |

Kết luận trùng [Exp S](exp_S_race.md). Dự báo muộn chính xác hơn nhưng tiêu hết ngân sách. Không đầu tư chọn seed ở mức này.

**Kiểm tra giả thuyết học cấu trúc từ nghiệm tốt.** Đếm cặp polygon cách nhau ≤3 mm theo cặp loại, dùng Jaccard đa tập. Điểm bằng độ giống trung bình với 3 nghiệm hẹp nhất trừ độ giống với 3 nghiệm rộng nhất. D17 dùng seed thứ ba ở 9 cấu hình khác trên cùng file làm tham chiếu. D9 dùng các lượt k=2, 120 s, seed 0/1 làm tham chiếu, so 2 với 3 trong cùng cấu hình. Hai bộ có trùng 278 và 720. Hòa tính nửa điểm.

| Dữ liệu | Số cặp | Đúng với độ giống | Đúng nếu chỉ đếm số cặp gần |
|---|---:|---:|---:|
| D17 | 180 | 58,33% | 64,44% |
| D9 | 18 | 72,22% | 72,22% |

Đây là ảnh cuối, chưa dùng được để dự đoán bước tiếp theo. Nhiều tiếp xúc có thể là hệ quả của nén. Các cặp dùng lại seed, chỉ có 6 file mỗi bộ. Riêng 596 D9 chỉ đúng 1/3 với cả hai cách. Không dùng số tiếp xúc làm hàm thưởng, chưa có cơ sở ưu tiên mạng đồ thị.

## Hướng 1 — Nới tạm trong exploration rồi quay về cùng mục tiêu

[Dunnock, mục 4.5](https://arxiv.org/pdf/2612.29492#page=6) giải nhiều tấm kim loại. Ở bước cắt nhỏ nhất, mỗi lần thất bại thứ tư, tác giả nới tấm cuối 8% và đổi ba cặp. Bài báo không tách riêng tác dụng này ở strip một tấm xoay tự do. Lấy cơ chế để kiểm chứng, không chuyển con số cải thiện sang repo.

1. Ghi số lần thất bại liên tiếp và số eval ở từng chiều rộng mục tiêu W. Nếu hiếm có 4 lần liên tiếp, thử offline từ snapshot bị kẹt trước khi đầu tư tích hợp. Chọn snapshot cuối hợp lệ trước lần ép, giữ riêng nghiệm tốt nhất.
2. So các nhánh từ cùng snapshot, cùng ngân sách eval. A là quy trình thường. B chỉ nới. C chỉ đổi ba cặp. D nới và đổi ba cặp. B/C/D cùng quay về snapshot. Để tách riêng ảnh hưởng quay lui, thêm nhánh quay lui rồi chạy như A khi ngân sách cho phép. Chọn trước mức nới 2% của chiều rộng block và giới hạn 10% ngân sách M2 cho phép thử. Đây là tham số đề xuất.
3. Chỉ dời tường phải ra ngoài, giữ nguyên tọa độ và kiểm hình học. Không dịch cứng nửa layout. Ở B/D cho phép các mảnh dùng miền mới qua lấy mẫu vị trí, ghi số mảnh vượt biên cũ. Nếu không mảnh nào dùng phần nới, ghi rõ phép thử chưa kích hoạt. C/D đổi cặp có xét góc hợp lệ và dùng separator sửa va chạm tạm thời. Ép lại theo lịch giống nhau tới W. Không chấm thắng ở tấm nới. Giữ mọi mảnh và đủ số lượng trong suốt vòng lặp. Chỉ xuất nghiệm đã qua kiểm tra.
4. Đo xác suất về W hợp lệ, số eval đến lần thành công, chiều rộng tốt nhất khi hết giờ và mức thay đổi hàng xóm sau khi về W. So D với A, B, C. Không dùng hiệu ứng riêng của B hay C để nhận công cho tổ hợp. Đo cả tỷ lệ checkpoint có cơ hội kích hoạt.
5. Sàng lọc trên 227, 621, 596, 232 và bốn file mức giữa được cố định trước, k=2, 3 seed, đảo thứ tự. Tái kiểm bằng cùng thời gian thực và số worker. Mốc đề xuất để mở rộng là trung vị chiều rộng giảm ≥0,5% so với A theo set, thắng ít nhất 6/8 set, và vượt nhánh đơn tốt nhất. Sau đó mới chạy k=3 và full plan 300 s, so số kit qua validator với baseline mạnh cùng ngân sách. 8 set chỉ là vòng sàng lọc.

## Hướng 2 — Tận dụng những lần thất bại ở cùng W

[MAP-Elites](https://arxiv.org/abs/1504.04909) giữ nghiệm tốt theo các đặc trưng khác nhau. [EB-GLS](https://arxiv.org/abs/1709.07576) ưu tiên bảo tồn đặc trưng nghiệm tốt trên TSP. Với repo, thử ý đầu trước vì phép so Jaccard trên chưa vượt đếm tiếp xúc.

Tại mỗi W, ghi các cặp đang va chạm sau separate, thành phần liên thông lớn nhất và vị trí tâm cụm theo trục x. Đo xác suất hai lần rollback liên tiếp dẫn về cùng cụm. So với xáo thứ tự trong cùng W. Nếu không có hiện tượng quay lại cụm cũ, dừng. Nếu có, chia pool theo vị trí cụm và số mảnh kẹt, giữ loss thấp nhất mỗi ô. 80% lấy như cũ, 20% lấy ô ít được thử. Giữ nguyên disrupt và separator. Đối chứng lấy ngẫu nhiên 20% từ pool gốc với cùng trần bộ nhớ. Đánh giá bằng lần đạt W và chiều rộng cuối. Tỷ lệ 80/20 là đề xuất. Nếu hai bản sao cùng loại đổi ID, dùng vị trí và loại để đối chiếu cụm.

## Hướng 3 — ML chọn thao tác trong M2

[Learning to Delegate](https://papers.nips.cc/paper_files/paper/2021/file/dc9fa5f217a1e57b8a6adeb065560b38-Paper.pdf) học chọn bài toán con trong routing. [NeuRewriter](https://arxiv.org/abs/1810.00337) tách chọn vùng và chọn phép biến đổi. [CL-LNS](https://arxiv.org/abs/2302.01578) học từ cặp mẫu tốt và xấu do heuristic tạo cho ILP. Các bài này cho cách tạo nhãn, chưa chứng minh hiệu quả trên bộ kit.

- Một mẫu gồm mã set, k, hash trạng thái trước động tác, W, seed, thời gian còn lại, loss, số cặp va chạm, kích thước cụm, số lần quay lại, hành động, số eval, thời gian, trạng thái kết thúc và chiều rộng hợp lệ tốt nhất sau cùng ngân sách. Chỉ lấy đặc trưng trước hành động.
- Từ một snapshot, chạy đối chứng và động tác mới với cùng giới hạn. Đặt thưởng bằng phần chiều rộng hợp lệ cải thiện so với incumbent, giữ incumbent khi không cải thiện. Ghi riêng hết giờ, không có ứng viên, vi phạm hình học và lỗi nạp. D30 toàn ca không thành công không tạo được thứ tự thắng thua cho nhãn này.
- Đo trước lợi thế nếu luôn chọn đúng hành động sau khi biết kết quả so với một hành động cố định tốt nhất. Lặp seed độc lập để kiểm tra khả năng tái lập. Nếu gần 0 thì dừng ML. Nếu có dư địa, thử hồi quy logistic theo cặp hoặc cây nông, tách theo file và họ hình, so với ngẫu nhiên và quy tắc cố định. Tính cả thời gian suy luận. Tránh học từ những lát đã chọn vì có G lớn rồi đánh giá lại trên chính lát đó.

## Những hướng chưa ưu tiên

[GFPack++](https://arxiv.org/abs/2406.07579) học trường hướng dịch chuyển và hỗ trợ xoay liên tục, đáng cân nhắc làm bộ đề xuất tư thế nếu đã có nhiều cặp trạng thái trước và sau sửa thành công. [Polygons Transformer](https://arxiv.org/abs/2606.10611) báo cáo nhỉnh hơn Sparrow ở 4 polygon nhưng còn khoảng cách khi mở rộng. Chưa có cơ sở chuyển kết quả đó sang 322 mảnh của 227. Không đề xuất huấn luyện diffusion hay RL toàn tấm ở giai đoạn này.

## Bổ sung P0 — So hai seed của cùng cấu hình

Chạy `OPENBLAS_NUM_THREADS=1 .venv/bin/python experiments/analysis/m2_seed_distance.py`. D17 dùng 10 cấu hình đủ 3 seed. D9 dùng 17 thư mục đủ 2 seed mỗi set tại 120 s, gồm cả các cấu hình khác lịch explore. Chỉ ghép cặp trong cùng thư mục và cùng file. d = 1 − Jaccard đa tập cặp loại cách nhau ≤3 mm. Chênh lệch tương đối bằng 200 |w₁−w₂|/(w₁+w₂) tính theo %. Cột cuối là Spearman giữa d và chênh lệch.

| Log | Cặp | Trung vị d | Trung vị chênh | Cặp lệch ≤0,5% | ρ |
|---|---:|---:|---:|---:|---:|
| D17 | 180 | 0,608 | 0,911% | 55 | 0,092 |
| D9 | 102 | 0,612 | 0,619% | 41 | −0,038 |

Khi tách đôi theo d trong từng set, nửa khác hơn có trung vị chênh 0,829% so với 0,957% ở D17 và 0,520% so với 0,627% ở D9 (bỏ cặp giữa ở từng set D9). Độ khác của tiếp xúc không dự báo rõ độ chênh chiều rộng. Đây là dữ liệu cuối, không nhận dạng được rào cản trên đường đi, không chứng minh cảnh quan phẳng và không đo được tỷ lệ quay lại cụm. Đa tập mất thông tin vị trí, góc và danh tính từng bản sao. Mỗi bộ chỉ 6 file, cặp có phụ thuộc.

**Cập nhật thí nghiệm**. Thêm E khởi tạo seed độc lập khi lần đầu chạm điều kiện kích hoạt, giữ incumbent, tính cả khởi tạo vào cùng thời gian còn lại. Các nhánh giữ cùng lịch M3. So D với cả E và A, báo riêng tỷ lệ kích hoạt và kết quả toàn bộ gồm cả các lượt không kích hoạt. Chốt trước cụm là thành phần liên thông có tổng loss lớn nhất, định danh mảnh ổn định qua rollback. Tại cùng W, tính tỷ lệ hai thất bại liên tiếp có Jaccard tập mảnh trong cụm ≥0,7. Ghi mẫu số và so với hoán vị trong cùng W. Nếu dưới 30% hoặc không cao hơn khi hoán vị thì hoãn MAP-Elites. Khi mẫu ít, ghi thiếu dữ liệu. Chỉ log từ các cặp va chạm sẵn có, tắt theo mặc định, không dùng RNG của solver.
