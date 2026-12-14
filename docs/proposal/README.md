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
