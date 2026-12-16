# Thí nghiệm tập góc xoay (grain) — rà soát code (chưa có số đo)

Câu hỏi: kas mất 3,0 % bộ (601 -> 583) khi giới hạn góc {0,180} trong khi sparrow lại tăng (555 -> 566). Do ràng buộc bản chất hay do lỗi cách truyền góc / ghép khối?

## Kết quả rà soát code (không tìm thấy lỗi)
- `kas/crates/kas-blocks/src/run.rs:65-69` `to_sparrow_instance_rot`: `Some(a)` -> `ExtRotation::Discrete{angles}` (độ), gán cho mọi item (dòng 80). `spec.rotations` được truyền ở `run.rs:148`.
- `kas/crates/kas/src/main.rs:77-90` `parse_rotations`: chuẩn hoá về [0,360), bỏ trùng (nên không có trùng -180/180). Đơn vị độ nhất quán: jagua-rs `io/import.rs:223-262` tự `rem_euclid(360)`, sắp xếp, dedup rồi đổi sang radian. `[0]` duy nhất -> `RotationRange::None`.
- Sparrow lấy mẫu rời rạc: `sparrow/src/sample/uniform_sampler.rs:83` dùng đúng danh sách góc; `convert_sample_to_closest_feasible` (dòng ~124) ánh xạ về góc gần nhất; `sample/search.rs:81,93` tắt "wiggle" khi không phải Continuous (đúng, không xoay lệch góc). Liên tục thì dùng `ROT_N_SAMPLES` góc đều.
- rot180: `main.rs:131` `rot180 = a.rot180 && closed_under_180(rotations)`; {0,180} đóng dưới +180 nên rot180 BẬT. `sched.rs:275-333` dùng cờ này cho DP + thư viện khối; `kas-blocks/src/convert.rs:99-114` `rot180` cộng PI vào theta, lật tx,ty qua tâm khối -> góc vẫn thuộc {0,180}.
- Job k3/k4 và phase B (`run_warm`, `sched.rs:392-398`, 494, 551) đều nhận `rotations` (`spec.rotations = ...`). Fallback: `sched.rs:438-439` đổi độ -> radian đúng, `shelf_layout_rot`.
- Kết quả đo cũ: max |góc - {0,180}| = 5e-8 rad, 0 lỗi hợp lệ.
=> Không có lỗi truyền góc. Giả thuyết còn lại: (H1) khối {0,180} thực sự rộng hơn (bản chất), (H2) tập rời rạc nhiều góc có thể thắng liên tục.
- Lưu ý giao thức: sparrow nguyên tấm chạy 3 lượt 33 s tìm n; ít góc -> không gian nhỏ -> hội tụ nhanh hơn trong 33 s, đó là lý do nó "tăng". kas dùng khối nhỏ k=1,2 thời gian dư, nên liên tục đã hội tụ và ràng buộc chỉ gây mất mát hình học.
- Thay đổi code: thêm `--rotations` cho `blk batch` (`kas-blocks/src/bin/blk.rs`); mặc định kas không đổi.

## Thực nghiệm đã xếp hàng
`experiments/rot/go.sh` (nohup, chờ C2_RERUN_DONE + REPLAY_DONE + không còn kas/sparrow): 10 bộ (`experiments/rot/sets.txt`), seed 0, 100 s, cấu hình free / r4 / r8 / r16 / r2 -> `results/bench/rot/runs.jsonl`; sau đó `blk` k=1,2 free vs {0,180} (6 bộ, 2 seed, 80 s) -> `results/bench/rot/blk_{free,r2}/results.jsonl`; tổng hợp `results/bench/rot/summary.md`; in `ROT_DONE` vào `results/bench/rot/go.log`.
