# Thuyết minh IT Hackathon 2026 — bản nháp v1 (regenerable)

Văn bản nằm trong `build_proposal.js`; mọi số liệu/bảng nằm trong `numbers.json`; hình sinh từ dữ liệu thô bởi `make_figs.py`.

## Rebuild (chạy từ thư mục gốc repo)
```
# 1. (một lần) cài thư viện docx cục bộ: cd docs/proposal && npm install docx
# 2. hình + thống kê tính lại từ results/bench/*.csv|jsonl (ghi lại khối "computed" và n/UB trong numbers.json)
PYTHONPATH=src .venv/bin/python docs/proposal/make_figs.py
# 3. docx + pdf
node docs/proposal/build_proposal.js && (cd docs/proposal && soffice --headless --convert-to pdf ThuyetMinh_ITHackathon2026_draft_v1.docx)
```

## Cập nhật số liệu
- Kết quả mới (CSV trong `results/bench/`): sửa tên tệp trong `make_figs.py` nếu đổi, chạy lại bước 2–3. Các số trong B3 (n/UB, thắng/hòa/thua, theo UB, phân rã vải thừa, checker demo) được tính tự động.
- Số nhập tay (n/UB của rot180, trần sparrow, mốc thời gian, mục tiêu, `eval_plan`, danh sách tài liệu tham khảo): sửa `numbers.json`.
- Văn bản: sửa `build_proposal.js`. Cú pháp: `**đậm**`, `*nghiêng*`, `[[ĐIỀN: ...]]` (ô vàng cần điền), `{cite:khóa}` (trích dẫn; số thứ tự theo thứ tự trong `numbers.json > references`, script cảnh báo nếu có tài liệu chưa được trích).
- Mọi tài liệu tham khảo chỉ lấy từ `research/references_{a,b}.bib` (đã xác minh).
- Nhãn đầu/cuối trang: `draft_label` trong `numbers.json`.
- Số "đã đo" trong văn bản B3 (một số câu như "+1 bộ ở 9 instance", H3b 0/23, LNS 0/8…) lấy từ `research/exp_*.md`, không tự tính; cần rà lại khi có số mới.

---
# v2 (bản nháp v2, 14/12/2026) — pipeline song song, KHÔNG ghi đè v1
Tệp: `build_proposal_v2.js` (văn bản), `numbers_v2.json` (số nhập tay: bảng baseline, timeline, tham khảo), `computed_v2.json` (tính tự động), `make_figs_v2.py` (hình dữ liệu), `make_diagrams.py` (5 sơ đồ thuật toán, matplotlib; graphviz không có), hình trong `fig_v2/`.
```
# từ thư mục gốc repo
PYTHONPATH=src .venv/bin/python docs/proposal/make_figs_v2.py     # hình dữ liệu + computed_v2.json
PYTHONPATH=src .venv/bin/python docs/proposal/make_diagrams.py    # sơ đồ (đọc results/bench/kas_m9 logs/layout)
node docs/proposal/build_proposal_v2.js && (cd docs/proposal && soffice --headless --convert-to pdf ThuyetMinh_ITHackathon2026_draft_v2.docx)
```
- Tham chiếu chéo tự đánh số: `{fig:khóa}`, `{tab:khóa}` (thứ tự khai báo ở `FIG_ORDER`/`TAB_ORDER` đầu build_proposal_v2.js; script báo lỗi nếu thứ tự trong văn bản lệch).
- Ô vàng `[[ĐIỀN: ...]]` = số chưa có (dev-200/eval-200, thông tin cá nhân, xác nhận BTC). Không điền số ước đoán.
- Số trong sơ đồ (b) (c) (d) (e) được gõ tay hoặc đọc từ log; nguồn ghi ở đầu `make_diagrams.py`.
