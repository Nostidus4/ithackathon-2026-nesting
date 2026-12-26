# Cơ sở dữ liệu

SQLite (thư viện chuẩn của Python), một tệp `finals/var/jobs.db` (đổi bằng `CUTPLAN_DATA_DIR`; git bỏ qua; trong Docker là volume `/data`). Không ORM, SQL viết tay trong `server/db/`.

## Vì sao SQLite
Một máy chủ, một máy, một tiến trình ghi (hàng đợi chỉ chạy một lượt tối ưu một lúc). SQLite đi kèm Python và Docker, không cần dịch vụ riêng, sao lưu là một tệp. Chế độ WAL cho nhiều người đọc cùng lúc với một người ghi, giao dịch ghi đều ngắn nên người đọc không phải chờ.
**Giới hạn:** chỉ một người ghi tại một lúc; chỉ một máy (không nhân bản, không chạy nhiều bản máy chủ trên cùng một tệp qua mạng); không có phân quyền trong tệp, nên ứng dụng luôn gắn `workspace_id` vào mọi truy vấn. Nếu sau này cần nhiều máy, các câu SQL ở đây chuyển sang PostgreSQL gần như nguyên vẹn.

## Sơ đồ
```mermaid
erDiagram
  workspaces ||--o{ orders : "có"
  workspaces ||--o{ jobs : "có"
  orders ||--|{ order_quantities : "S M L XL"
  orders ||--o{ jobs : "được tính bởi"
  jobs |o--o{ jobs : "parent_job_id"
  jobs ||--o{ plans : "cho ra"
  plans |o--o{ plans : "parent_plan_id (bản chỉnh tay)"
  plans ||--|{ markers : "gồm"
  markers ||--|{ marker_sets : "số bộ mỗi cỡ"
  markers ||--|{ spreads : "bàn trải"
  workspaces { int id PK; text token_hash UK; real created_at; real last_seen }
  orders { int id PK; int workspace_id FK; text name; real cloth_width; blob input_blob; text content_hash "UNIQUE cùng workspace" }
  jobs { text id PK; int workspace_id FK; int order_id FK; text parent_job_id FK; text kind; text status; text outcome; text mode; int max_layers; int max_sets; real max_length; real time_budget_s; int cores; text app_version; text engine_version; blob trace_log_preview_request }
  plans { int id PK; text job_id FK; text code "P1 M1 R1 V1"; text source "algorithm|edited"; int parent_plan_id FK; int valid; real total_fabric_m; real efficiency; text share_hash UK; text note }
  markers { int id PK; int plan_id FK; int number; int layers; real length_mm; real efficiency; blob placements_blob }
```
Chuẩn hóa ở nơi cần truy vấn (đơn hàng, cỡ, lượt tính, chỉ tiêu của phương án, số bộ, bàn trải); khối nén (zlib) ở nơi chỉ đọc nguyên khối (đầu vào của đơn, tọa độ chi tiết, nhật ký). JSON ghi bằng dạng ngắn nhất đọc lại đúng từng bit của số thực, nên kết quả đọc lại giống hệt lúc lưu (có test, kể cả `-0.0` và số cực nhỏ).
Ràng buộc: khóa ngoại bật, `CHECK` cho cỡ (S/M/L/XL), trạng thái, chế độ, giá trị dương; `UNIQUE` (workspace, nội dung đơn), (lượt tính, mã phương án), (phương án, số sơ đồ). Chỉ mục: `jobs(workspace_id, created_at)`, `jobs(order_id, created_at)`, `plans(job_id, rank)`, `orders(workspace_id, last_used)`; kiểm tra bằng `EXPLAIN QUERY PLAN` trong test.

## Riêng tư
- **Không tài khoản.** Mỗi trình duyệt có một workspace ẩn danh từ mã ngẫu nhiên trong cookie `cp_workspace` (HttpOnly, SameSite=Lax, Secure khi qua https). Chỉ lưu băm SHA-256 của mã; không tên, email, địa chỉ.
- Mọi đọc và ghi bị giới hạn trong workspace của người gọi; id của người khác trả 404 (trạng thái, dừng, xuất file, phương án, đơn hàng, cả câu hỏi cho trợ lý).
- Chia sẻ chỉ qua đường dẫn chỉ-xem do chủ tạo cho **một phương án** (`/api/shared/{token}`), thu hồi được; chỉ lưu băm mã.
- `DELETE /api/me` xóa toàn bộ dữ liệu của workspace (và `secure_delete` ghi đè nội dung đã xóa).

## Luật đề thi: kết quả phải tính từ đầu vào
Cơ sở dữ liệu chỉ là **lịch sử có ngày giờ**. Cùng một đơn hàng chạy lại luôn tính lại từ đầu; máy chủ không bao giờ trả lời một lượt tính bằng kết quả cũ, và không có dữ liệu cài sẵn (tệp được tạo rỗng khi chạy lần đầu, `var/` bị git bỏ qua).

## Lưu giữ và hạn mức
Mặc định (biến môi trường trong `server/settings.py`): 30 ngày, 50 lượt tính đã xong mỗi workspace, tệp tối đa 300 MB (xóa lượt cũ nhất trước, trả lại chỗ bằng `incremental_vacuum`), 20 MB dữ liệu mỗi workspace, 3 lượt đang chạy/chờ mỗi workspace, 8 mỗi địa chỉ, 10 lần bấm tính mỗi phút, 100 workspace mới mỗi giờ mỗi địa chỉ. Dọn khi khởi động và sau mỗi lượt tính; **không bao giờ xóa lượt đang chạy hoặc đang chờ**.

## An toàn dữ liệu
- WAL, `busy_timeout` 5 s, một đường ghi duy nhất (giao dịch ngắn, ghi cả khối hoặc không gì cả). Lúc đang giải, chỉ có các lần lưu nhanh (mỗi 5 giây một bản lưu tạm kết quả tốt nhất).
- Tắt đột ngột (kể cả `kill -9`): giao dịch dở bị hủy, phần còn lại nguyên vẹn (có test). Lượt đang chạy lúc đó được báo `interrupted`, kèm sơ đồ tốt nhất đã lưu nếu có. Tắt bình thường: gộp WAL vào tệp chính.
- Tệp hỏng: đổi tên thành `jobs.db.damaged-<giờ>`, tạo tệp mới, ghi một dòng log ERROR rõ ràng.
- Đĩa đầy hoặc chỉ-đọc: máy chủ vẫn tính và trả kết quả (giữ trong bộ nhớ, 20 lượt gần nhất), `saved: false` ở trạng thái lượt tính, `saving: false` ở `/api/health` và `/api/me`; khi đĩa ổn lại thì tự ghi bù.
- Migration: `server/db/migrations/NNNN_*.sql`, mỗi bước một giao dịch, bảng `schema_version`, sao lưu `jobs.db.before-vN-<giờ>` trước khi đổi. Tệp của bản đầu (một bảng `jobs`) được nhập vào workspace riêng không ai giữ cookie (kết quả không mất, không lộ). Tệp mới hơn chương trình bị từ chối với thông báo rõ, không bị sửa.

## Sao lưu
    python -m server.db backup FILE     # chạy được khi máy chủ đang chạy (SQLite online backup)
    python -m server.db check           # toàn vẹn, khóa ngoại, phiên bản; mã thoát 1 nếu có vấn đề
    python -m server.db stats           # kích thước, số dòng, lượt cũ nhất/mới nhất
Khôi phục: dừng máy chủ, chép tệp sao lưu đè lên `jobs.db` (xóa `jobs.db-wal` và `jobs.db-shm` nếu còn). Lệnh nhận `--file` để chỉ tệp khác. Trong Docker: `docker exec <container> python -m server.db backup /data/backup.db`.
