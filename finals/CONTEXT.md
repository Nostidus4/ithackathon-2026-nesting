# Bối cảnh cuộc thi, đọc file này trước (cho người và cho AI agent)
Cập nhật: 26/12/2026, khoảng 11:00. Nguồn gốc: `DE_THI.md` (đề nguyên văn). Khi file này khác đề thì **đề đúng**.

## 1. Cuộc thi
- Chung kết IT Hackathon 2026, 24 giờ, bắt đầu khoảng 9:00 ngày 26/12. Nộp: đường dẫn web app chạy được, họ tên và MSSV từng thành viên (`web/public/team.json`).
- Đề: từ đơn hàng (số lượng S/M/L/XL), khổ vải W và bộ rập, tự lập **kế hoạch cắt**: chọn các sơ đồ (mỗi sơ đồ có mấy bộ mỗi cỡ), số lớp, số bàn trải, và xếp chi tiết sao cho **đúng số lượng, tốn ít vải nhất**.
- Đề này **khác vòng loại**. Bỏ các giả định cũ: tấm 6000×1500, khe hở 1 mm, xoay tự do, tối đa số bộ.

## 2. Điều kiện hợp lệ (sai một điều là cả bộ dữ liệu không đạt)
- Chi tiết chỉ ở 0° hoặc 180°, không lật; chạm nhau được, không chồng nhau; sai số 0,01 mm; giữ nguyên thứ tự đỉnh.
- Mỗi bộ đủ mọi chi tiết; số sản phẩm từng cỡ **đúng bằng** đơn hàng.
- Ba chế độ: tất cả 1 chiều / mỗi bộ 1 chiều / tự do (người dùng cố định được góc từng chi tiết).
- Người dùng nhập số lớp tối đa, số bộ tối đa, chiều dài bàn cắt thì phải tuân theo; để trống thì phần mềm tự đề xuất. **Sơ đồ phải nằm gọn trên bàn cắt, không gấp vải.**
- Chiều dài sơ đồ đo từ x = 0 đến điểm xa nhất.

## 3. Xếp hạng và chấm điểm
1. Ít bộ dữ liệu không đạt hơn. 2. Hiệu suất chung cao hơn = tổng diện tích chi tiết / tổng diện tích vải, cộng trên mọi bộ dữ liệu. 3. Nếu tổng vải chênh ≤ 1 cm thì xét thời gian xử lý.

Giám khảo dùng dữ liệu **mới**, không được cài sẵn kết quả. Điểm: sáng tạo 10, kỹ thuật & AI 15, khả thi 15, hiệu suất & sản phẩm 15, **thuyết trình + demo + phản biện 40**, AI có trách nhiệm 5. Luồng demo 5 phút: `DEMO.md`.

## 4. Kiến trúc
| Phần | Vai trò |
|---|---|
| `engine/` (Rust) | Xếp chi tiết của một sơ đồ cho ngắn nhất. Fork của sparrow (MIT), chạy CPU, mỗi tiến trình một nhân. Có 0/180, warm start, chi tiết khóa |
| `server/planner.py` | Phối cỡ, ghép sơ đồ, chọn số lớp |
| `server/validate.py` | Kiểm tra độc lập, viết từ đề, không dùng chung code với thuật toán |
| `server/app.py`, `jobs.py` | API (hợp đồng: `API.md`) |
| `server/assistant.py` | Trợ lý tiếng Việt (Gemini, có chế độ cơ bản không cần key) |
| `web/` | Web app React duy nhất |

**Thuật toán.** Mỗi sơ đồ là một "cột" (số bộ từng cỡ, chiều dài L). Chọn số lớp y nguyên để Σ n·y = đơn hàng và Σ L·y nhỏ nhất. Cột tốt không biết trước, nên: (1) hồi quy Bayes học online đoán hiệu suất của tỷ lệ cỡ chưa giác; (2) Thompson sampling qua LP chọn tỷ lệ cần giác tiếp; (3) ghép hai sơ đồ tốt theo biên dạng mép rồi nén tiếp; (4) quy hoạch nguyên chốt số lớp.

## 5. Kết quả đã đo
Mac M1 Pro 8 nhân, chế độ tự do, không giới hạn bàn, 120 giây mỗi bộ, **một lần chạy** (chưa đo nhiễu); mọi kết quả qua validator.

| Bộ | Mặc định (≤ 3 bộ rồi ghép) | Giác thẳng tới 4 bộ |
|---|---|---|
| 228 | 85,48% | 84,65% |
| Z80252 | 89,81% | 89,86% |
| 44720 | 89,35% | 89,46% |
| 232161 | 86,00% | 86,10% |
| **Gộp** | **87,62%** | 87,47% |

Điều đã học được:
- Trong cùng thời gian, sơ đồ nhỏ (2–4 bộ) thường tốt ngang hoặc hơn sơ đồ 12 bộ.
- Ghép hai sơ đồ tốt rồi nén tăng thêm 0,4–1,6 điểm so với chỉ dùng LP (thử trên 4 bộ).
- Chia lẻ số lớp gây mất vải ở đơn nhỏ: bộ `dev3` (105 cái, một cỡ) tăng từ 90,92% lên 92,85%, khi bước chọn việc tính cả số lớp nguyên **và** thời gian tăng từ 60 lên 180 giây (chưa tách riêng hai yếu tố).
- GPU không giúp gì vì engine chạy CPU. Muốn mạnh hơn thì cần nhiều nhân CPU; mức lợi chưa đo.

Chưa đo: 6 bộ còn lại (282626, 54304, 9968, IN51, PPJ-QJM-002-100CT, V3207-BLUE), chế độ 1 chiều / mỗi bộ 1 chiều, bàn cắt ngắn.

## 6. Việc đang làm (xem GitHub issues để có trạng thái mới nhất)
| Issue | Nội dung | Branch |
|---|---|---|
| #43 | Baseline (đã merge) | `finals/f0-baseline` |
| #44 | Phân bổ thời gian tìm kiếm | `finals/f1-schedule` |
| #45 | Engine cho sơ đồ nhỏ | `finals/f2-engine` |
| #46 | Bàn cắt ngắn, 3 chế độ, chốt số lớp | `finals/f3-limits` |
| #47 | Mô hình dự đoán huấn luyện trước (dữ liệu sinh trên Kaggle CPU) | `finals/f4-prior` |
| #49 | Mốc đầy đủ và độ nhiễu | `finals/f5-noise` |
| #51 | Bước rút ngắn cuối | `finals/f7-polish` |
| #52 | Nối chuỗi sơ đồ, lặp lại mối nối | `finals/f8-chain` |
| #48 | Backend hoàn chỉnh | `finals/be-backend` |
| main | UI/UX, nối server thật, trợ lý tiếng Việt | commit thẳng |

**Chưa ai nhận, mời các bạn:** #50, thêm thời gian / thêm nhân CPU thì hiệu suất tăng bao nhiêu (hợp với bạn có máy mạnh; F1 chỉ đo phần thời gian). Có ý tưởng khác thì mở issue mới.

Để không giẫm chân nhau: muốn nhận một phần ở trên thì comment vào issue trước; ý tưởng mới thì mở issue mới.

## 7. Quy trình nhóm
- **Thực nghiệm / thuật toán:** tạo issue → tạo branch → có kết quả, comment vào issue (kể cả kết quả âm) → mở PR có dòng `Closes #<số issue>` → merge vào main thì issue tự đóng. Kết quả âm: đóng PR không merge, ghi kết luận rồi đóng issue. Việc còn dở thì mở PR dạng draft.
- **UI/UX:** commit thẳng vào main.
- GO khi hiệu suất chung tăng ≥ 0,2 điểm phần trăm trên bộ phát triển (228, Z80252, 44720, 232161) và không giảm trên 6 bộ kiểm chứng, cùng thời gian, cùng máy. Không chỉnh tham số theo tên bộ dữ liệu.
- Chỉ ghi số đã thật sự chạy. Hai máy khác nhau thì không so số trực tiếp với nhau.

### Các bước cập nhật thuật toán
1. Comment "em nhận" vào issue, rồi: `git switch main && git pull && git switch -c finals/<ten-nhanh>`.
2. Build engine: `cd finals/engine && cargo build --release` (cần Rust, cài qua rustup). Máy phải là macOS, Linux hoặc WSL; Windows thuần chưa chạy được.
3. Chạy mốc **trước khi sửa**, trên chính máy mình: `SEED=0 python experiments/bench.py 120 free 228,Z80252,44720,232161`. Trong lúc đo không chạy việc nặng khác.
4. Sửa, chạy lại y hệt lệnh và seed đó, so sánh. Có lợi thì chạy tiếp 6 bộ kiểm chứng. Mọi dòng phải có `valid True`.
5. Push branch, comment bảng trước/sau vào issue (máy, số nhân, thời gian, seed), rồi mở PR vào `main`, trong mô tả có `Closes #<số issue>`. Kết quả âm cũng ghi.
6. Tham số thử nhanh không cần sửa code: `PLANNER_CFG='{"kf":4}'` (xem `CFG` trong `planner.py`); số nhân: `SOLVER_PROCS=8`.

## 8. Chạy thử
Xem `README.md` để build engine và web. Thư viện Python: `pip install -r requirements.txt`.

    cd finals && python -m uvicorn server.app:app --port 8700      # http://localhost:8700
    python experiments/bench.py 120 free 228,Z80252                # đo hiệu suất
    python -m server.validate data/228.json ket_qua.json --mode free --max-length 8000

Key LLM: copy `.env.example` thành `.env` và tự điền. **Không commit `.env`, không dán key vào chat hay issue.** Không có key thì trợ lý chạy ở chế độ cơ bản.

Kết quả mới nhất, chỗ yếu của từng đơn và việc cần làm: `KET_QUA.md`.
