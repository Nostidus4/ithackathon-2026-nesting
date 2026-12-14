# 09b — Kế hoạch Track 2 (SPEED): chuyển đường chạy chính thức sang một binary Rust `kas` (2026-12-14)

Phạm vi: **chỉ kế hoạch**, chưa triển khai. Gắn nhãn: **[E]** = đã đọc code/số liệu thật (có trích dẫn file); **[D]** = suy diễn; **[H]** = giả định chưa kiểm chứng (liệt kê lại ở mục 10).
Tài liệu nền: `research/08_proposed_method.md` (kiến trúc KAS), `07_...` (L7), `exp_H3e`, `exp_H3f`, `exp_LNS_gap_targeted`, `exp_oracle_repair`.

---

## 0. Tóm tắt điều hành và kỳ vọng thực tế

1. **Rust không tự nhiên cho "3–8× tìm kiếm hữu ích"** (giả định ở 08 §6 là [H]). Số liệu hiện có cho thấy mức lợi ích tối đa của "thêm compute":
   - [E] H3e: width/kit giảm ≈ 0.5–1 % mỗi lần nhân đôi T (k=1: T20→T40→T80 = 1.000 → 0.9957 → 0.9908); best-of-4 seed thêm ≈ −0.7 %.
   - [D] 1 % width ≈ 0.85 điểm n/UB (n ∝ 1/width); n nguyên nên làm tròn làm mất một phần.
   - ⇒ Một binary *nhanh gấp 3×* (1.6 lần nhân đôi) ≈ **+0.5–0.7 điểm**; *gấp 8×* ≈ +1.2 điểm. Nếu chỉ port orchestration (không tối ưu lõi) thì thu được ≈ T_job 80→100 s (+0.1–0.2 điểm) + tail stage H3f (+0.3–0.6 điểm, [E] 0.8471→0.8503).
   - Mục tiêu cam kết của Track 2 (mini_30, wall ≤ 110 s): **n/UB ≥ 0.850 (≥ 602 kit/600 baseline H3e), 0 invalid cả 2 checker**; stretch 0.853. Mọi con số "x× nhanh hơn" chỉ được nêu sau khi đo (mục 7).
2. **Nguồn tăng tốc xếp theo độ chắc chắn**: (a) song song thật + không bỏ phí lõi + không khởi động lại tiến trình/JSON (chắc chắn nhưng nhỏ, ~5–15 s wall); (b) chia lại workers/job (có thể lớn, [H], đo bằng thí nghiệm E1 *trước khi viết Rust*); (c) tối ưu lõi sparrow theo profile (chưa biết, [H]); (d) tail stage dùng compute đã tiết kiệm (H3f).
3. **Điều kiện dừng dự án (kill criterion)**: nếu cuối 15/12 pipeline Rust chưa tái hiện H3e (≥ 600 kit trên mini_30, 0 invalid) thì quay lại Python orchestrator + binary sparrow làm đường chính thức và chỉ giữ module Rust đã qua gate (validator, safety). Đường lui này giữ nguyên (`experiments/h3e/*`).

---

## 1. Sự thật đã xác minh từ code (nền cho thiết kế)

| # | Phát hiện | Nguồn | Hệ quả |
|---|---|---|---|
| F1 | `optimize()` đã generic theo `SolutionListener` + `Terminator`; nhận `initial_solution: Option<&SPSolution>` (warm start) và tách `ExplorationConfig.time_limit` / `CompressionConfig.time_limit` | `external/sparrow/src/optimizer/mod.rs` | Chạy block "in-process" chỉ cần gọi hàm này; `-e 0 -c T` = warm compress đã có sẵn ([E] H3f `wrun.py`) |
| F2 | `SolutionListener::report(ReportType::{ExplFeas,CmprFeas,Final}, &SPSolution)` được gọi mỗi khi tìm được nghiệm khả thi | `util/listener.rs`, `compress.rs` L46, `explore.rs` | Lấy *chuỗi (width, layout) theo thời gian* không cần sửa lõi; `jagua_rs::probs::spp::io::export(&sol, EPOCH)` cho dữ liệu thuần (`ExtSPSolution`) |
| F3 | `Terminator` là trait: `kill()`, `new_timeout()`, `timeout_at()`; `optimize()` gọi `new_timeout(expl)` rồi `new_timeout(cmpr)` | `util/terminator.rs`, `mod.rs` | Cần terminator tuỳ biến (AtomicBool + deadline toàn cục + deadline pha). Đã đủ để dừng sớm |
| F4 | Vòng lặp trong của `separate()` (`while n_iter_no_improvement < iter_no_imprv_limit` — 200 lần ở explore, 100 ở compress) **không kiểm `term.kill()`**; chỉ vòng ngoài (strike) kiểm | `optimizer/separator.rs` | Có thể overshoot deadline vài iteration (ms–s với block lớn) — cần patch P3 |
| F5 | `move_items_multi`: mỗi iteration, master `prob.save()`, mỗi worker `load()` (restore + `ct.clone()`), chạy `move_items` song song, rồi **chọn 1 worker tốt nhất theo weighted loss, vứt công của các worker còn lại** | `separator.rs` L158–190, `worker.rs` | Hiệu suất lõi giảm khi workers↑ (khớp [E] 2→6 workers chỉ +0.5 điểm). Song song mức **job** (seed độc lập) rất có thể hiệu quả hơn mức worker — thí nghiệm E1 |
| F6 | `Separator::new` tạo `rayon::ThreadPool` cục bộ (`n_workers` thread) **mỗi lần** (explore và compress là 2 Separator) | `separator.rs` L48–57, `mod.rs` | Tạo/huỷ pool cho mỗi pha/job: rẻ nhưng nên cho phép truyền pool; `n_workers=1` vẫn qua rayon |
| F7 | Patch pinned của LNS dùng **biến toàn cục process** `OnceLock` đọc từ env `SPARROW_LNS` | `external/sparrow_lns/src/lns.rs` | **Không dùng được khi chạy nhiều job khác cấu hình trong cùng tiến trình** ⇒ phải chuyển thành tham số theo Separator (patch P4). Vị trí cần sửa (diff đã đọc): `explore.rs` 3 chỗ, `separator.rs::change_strip_width` (chọn `split_position` trong cửa sổ), `worker.rs::move_items` (lọc pinned), `tracker.rs` 2 chỗ (bỏ loss pinned–pinned và pinned–container) |
| F8 | `SPSolution` chứa `LayoutSnapshot` (cả CDE snapshot) — clone khi báo cáo; fields `pub(crate)`; `DTransformation{rotation: f32 rad, translation f32}` | `jagua-rs-2.0.0/src/probs/spp/entities/solution.rs`, `entities/layout.rs` | Chỉ clone khi có cải thiện (vài chục lần/job) — chấp nhận; chuyển ngay thành `BlockLayout` thuần f32 trong listener, đừng giữ SPSolution trong Library |
| F9 | Hình học jagua-rs là **f32** (`Point(f32,f32)`); cấu hình mặc định `poly_simpl_tolerance=Some(0.001)` (làm **phình** item, bảo thủ) và `narrow_concavity_cutoff_ratio=Some((0.01,0.01))` | `jagua-rs/src/geometry/primitives/point.rs`, `sparrow/src/config.rs` | Giữ margin 0.003 mm (`SEP=1.005`, `YS=0.003`, `GAP+0.003` khi ghép) như H3; lắp ghép khối ở **f64** nên sai số f32 chỉ tồn tại trong toạ độ cục bộ khối (≤ ~1500 mm, ulp ≈ 1.2e-4 mm) [D] |
| F10 | Convention chuyển đổi (SEP, `strip_height=W+2·sep`, `T = t + Rot(θ)·G`, kit gán tuỳ ý theo `k // quantity`) | `experiments/sparrow_ref/convert.py` | Rust port đúng từng công thức; kiểm bằng so sánh số với Python trên block đã lưu (fixture) |
| F11 | Dữ liệu train: 1000 set, **0 set có `radius`** (circle); ≤ 40 mảnh/kit, TB 25.15 | grep/Python trên `data/official_repo/train` | Circle chưa có dữ liệu thật để kiểm; hidden test có thể có (format nêu `center`) ⇒ dùng test tổng hợp |
| F12 | Python validator `exact` dùng numpy cho **mọi** cặp ứng viên; `auto` dùng GEOS rồi exact cho cặp sát ngưỡng `|gap−0.999999|<1e-8`; ngưỡng `A_THR=1−1e-6`, `fail iff dist+1e-10 < a`, bounds ±1e-6, rigid fit residual ≤ 1e-6, kit-completeness | `src/nesting/validate.py` | Spec để port; parity chuẩn là `method="exact"` |
| F13 | Oracle false-positive (cạnh song song, `|cross|≤1e-12` ⇒ nhánh "collinear" chỉ test bbox) → `preventive_jitter` (xoay quanh centroid Δ∈[1e-8,5e-8] rad, tô màu tham lam 41 mức theo bbox lân cận margin 2.0) | `src/nesting/oracle_repair.py` docstring + `_levels`, `preventive_jitter`; `oracle.py` (node worker) | Port `preventive_jitter` + predicate "rủi ro song song"; không port toàn bộ vòng `repair` phụ thuộc node |
| F14 | Máy dev: Apple M1 Pro **6P+2E** (`hw.perflevel0/1.physicalcpu`), 32 GB; macOS có `/usr/bin/sample`, `dtrace`, **không có `xctrace`/Xcode**, không có `samply`/`flamegraph`; `~/.cargo/bin` rỗng, cargo tại `~/.rustup/toolchains/stable-aarch64-apple-darwin/bin`; rustc 1.94.0; toolchain nightly có sẵn; `cargo build --offline` chạy được (≈1 phút, [E] LNS) | `sysctl`, `which`, `rustup` | 8 thread ≠ 8 lõi P: 2 thread rơi vào E-core ⇒ khi đo scaling phải ghi nhận; profiling dựa chủ yếu vào bộ đếm tự gắn + `sample` |
| F15 | `simd` feature cần nightly (`portable_simd`); đo thực: native/simd ≈ 0 ở 2 workers | `sparrow/src/lib.rs`, [E] 07 L46 | **Không** dùng SIMD/nightly cho binary nộp; giữ stable 1.94 (sparrow yêu cầu ≥ 1.90, edition 2024) |
| F16 | Thể lệ: ràng buộc 2 phút/bộ; ghi chú "cách đo thời gian chạy sẽ công bố sau"; ngôn ngữ không giới hạn; thư viện mã nguồn mở có giấy phép phù hợp được phép nhưng phải khai báo; hoà WA (<0.01 mm²) xếp theo thời gian chạy | `docs/competition/de_thi.md` L53, L184, L401; `the_le.md` L214–215, 580 | Mặc định `--time 110`; early-stop khi chắc chắn không cải thiện có giá trị tie-break (xem 5.6) |

---

## 2. Bố cục workspace/crate

Vị trí đề xuất: `/Users/mac/Documents/ITHackathon/kas/` (thư mục mới; không đụng `external/*`, `src/nesting`, `experiments/*`).

```
kas/
  Cargo.toml                 # [workspace] members = ["crates/*"], resolver = "3"
  Cargo.lock                 # commit
  rust-toolchain.toml        # channel = "1.94.0" (stable). KHÔNG nightly (F15)
  .cargo/config.toml         # [source] vendored-sources; net.offline = true
  vendor/                    # `cargo vendor` (jagua-rs 2.0.0 NGUYÊN BẢN + deps) => build tái lập, offline
  crates/
    sparrow/                 # FORK thư viện: copy external/sparrow/src (bỏ cli/, tui) + patch P1..P8
      LICENSE (MIT, giữ nguyên bản quyền Gardeyn) ; PATCHES.md (danh sách file đã sửa, mỗi chỗ có `// KAS:`)
    kas-core/                # thư viện thuần của ta (không phụ thuộc sparrow trừ module `blocks`)
      src/{model,io,geom,validate,safety,fallback,convert,blocks,compose,sched,tail,clock}.rs
    kas/                     # bin: `kas --input --output [--time 110] [--threads N] [--seed 0] [--policy a|b] ...`
    kas-bench/               # bin: validate-batch, block-run (đo width-vs-time), replay (H3e từ block đã lưu), profile counters
  tests/fixtures/            # symlink/copy nhỏ: 30 final_S2, block H3e (results/bench/h3e/blocks), expected JSON từ Python
  scripts/                   # Python: gen_parity_corpus.py, compare_parity.py (chỉ dùng khi test, KHÔNG nằm trong đường chạy chính thức)
```

Quyết định:
- **Fork thay vì submodule**: `crates/sparrow` là bản copy `external/sparrow/src` + patch, giữ `LICENSE`; `jagua-rs` **không sửa** (xem 8.4: MPL-2.0 file-level) — mọi thay đổi cần cho block API nằm ở sparrow.
- `kas-core` không phụ thuộc sparrow ở các module `model/io/geom/validate/safety/compose` ⇒ test được độc lập, build nhanh, validator có thể tái dùng làm CLI riêng.
- Profile release: `opt-level=3, lto="fat", codegen-units=1, panic="unwind"` (cần unwind cho `catch_unwind` quanh job, xem 5.5), `debug=1` cho profile `profiling`. **Không** `-C target-cpu=native` (máy chấm chưa biết, F15 cho thấy ≈0 lợi).
- Dependency tối thiểu cho `kas-core`: `serde`, `serde_json`, `anyhow` (đã có trong registry sẵn của sparrow); không thêm crate cần mạng ngoài các crate đã vendor.

### API sparrow cần thay đổi (patch list)

| Patch | File | Nội dung | Mức rủi ro |
|---|---|---|---|
| P1 | `optimizer/mod.rs` | Tách `optimize()` thành `explore_stage()` và `compress_stage()` (giữ `optimize()` làm wrapper); thêm `BlockRun`: `run_block(instance, BlockSpec, &mut impl Terminator, &mut impl SolutionListener) -> Result<BlockResult>` | thấp |
| P2 | `config.rs` | `BlockSpec { seed: u64, n_workers: usize, explore: Duration, compress: Duration, warm: Option<SPSolution>, target_width: Option<Arc<AtomicU32 /*f32 bits*/>>, pins: Option<Arc<PinSpec>> }` | thấp |
| P3 | `separator.rs`, `explore.rs`, `compress.rs` | (a) kiểm `term.kill()` trong vòng lặp trong của `separate()` (F4); (b) dừng sớm khi `width ≤ target_width` (đọc atomic mỗi lần có nghiệm khả thi) ở cả explore và compress | thấp–trung (đổi hành vi dừng; kiểm: không đổi kết quả khi `target=None`) |
| P4 | `lns.rs`, `explore.rs`, `separator.rs`, `worker.rs`, `tracker.rs` | Thay `OnceLock` toàn cục (F7) bằng `pins: Option<Arc<PinSpec{pin_from,lo,hi,w0}>>` lưu trong `Separator`, `SeparatorWorker`, `CollisionTracker` | trung (chạm 5 file; chỉ làm ở M9 nếu LNS được chọn) |
| P5 | `separator.rs` | `Separator::new(.., pool: Option<Arc<ThreadPool>>)`; khi `n_workers==1` chạy tuần tự không qua rayon (F6) | thấp |
| P6 | `lib.rs`/`Cargo.toml` | `log` với feature `release_max_level_info`; tắt `debug_assertions`/`assertions.rs` trong release (đã mặc định); xoá `EPOCH` phụ thuộc | thấp |
| P7 | `util/` | Feature `prof`: bộ đếm `AtomicU64` (evals, moves, iterations, số lần `separate()`, thời gian trong `search_placement` vs đồng bộ master/worker, bytes clone) — mở ra qua `SeparationResult` đã có (`total_evals,total_moves,iterations,elapsed_seconds`) cộng thêm bộ đếm phụ | thấp |
| P8 | `optimizer/mod.rs` | `BlockResult { best: BlockLayout, trace: Vec<(Duration, f32 /*width*/)> }`; `BlockLayout` = dữ liệu thuần Send (`Vec<{item_id:u32, rot_deg:f32, tx:f32, ty:f32}>`, `strip_width:f32`) lấy từ `export()` | thấp |

Quy tắc kiểm cho mọi patch: với `target=None, pins=None, n_workers` như cũ và cùng seed, `run_block` phải cho **width không tệ hơn** CLI gốc ở cùng T (so phân phối, vì timing không tất định — xem M5 DoD). Không patch jagua-rs.

---

## 3. Kế hoạch theo module (thứ tự triển khai, giao diện, test, DoD)

Hợp đồng kiểu dữ liệu do Opus chốt ở M0 (file `model.rs`) trước khi các subagent chạy song song:

```rust
// kas-core/src/model.rs
#[derive(Clone, Copy, Debug, PartialEq)] pub struct P2 { pub x: f64, pub y: f64 }
pub enum Shape { Poly(Vec<P2>), Circle { r: f64 } }
pub struct PieceType { pub index: usize, pub id: String, pub quantity: u32, pub shape: Shape,
                       pub area: f64, pub centroid: P2 /*area centroid G*/, pub rmax: f64, pub bbox: [f64;4] }
pub struct Instance { pub name: String, pub l: f64, pub w: f64, pub pieces: Vec<PieceType>,
                      pub a_set: f64, pub ub: u32 /*floor(L*W/a_set + 1e-9)*/ }
#[derive(Clone, Copy)] pub struct Placement { pub set_id: u32, pub type_index: u32, pub theta: f64, pub tx: f64, pub ty: f64 }
#[derive(Clone, Default)] pub struct Layout { pub placements: Vec<Placement> }   // = Python Solution
impl Layout { pub fn n_sets(&self)->usize; pub fn complete_sets(&self,&Instance)->Layout; }
```
`materialise(inst,&Placement)->Vec<P2>` = `T + Rot(θ)(P−G)` (đúng `solution.py::materialise`); circle → tâm.

### M0 — Scaffold + build tái lập (Haiku, 1–1.5 h)
- Tạo workspace, vendor, toolchain pin, `cargo build --release --offline` thành công, CI script `scripts/check.sh` (fmt, clippy `-D warnings` cho kas-core, test).
- Khai báo `logs/third_party.md` (sparrow MIT, jagua-rs MPL-2.0, serde…).
- **DoD**: build sạch từ thư mục trống bằng đúng 1 lệnh offline; `Cargo.lock` + `vendor/` đóng băng; hash binary reproducible 2 lần build liên tiếp (kiểm `shasum`, ghi nhận nếu không — `[H]` do đường dẫn nhúng).

### M1 — `model` + `io` (Sonnet, ~2 h; song song với M5)
```rust
pub fn parse_instance(json: &[u8], name: &str) -> anyhow::Result<Instance>;
pub fn circle_to_polygon(r: f64, m: usize) -> Vec<P2>;          // ngoại tiếp: r/cos(π/m), m mặc định 32 (≈+1 % diện tích)
pub fn write_output(inst:&Instance, lay:&Layout, w:&mut impl Write, decimals:usize)->io::Result<()>; // = format_output
pub fn write_atomic(path:&Path, bytes:&[u8]) -> io::Result<()>;  // ghi tmp + fsync + rename
```
Quy tắc: `piece_id` = id đầu vào; `set_id` đánh lại 1..n theo thứ tự xuất hiện (như `to_json_dict`); đỉnh 10 chữ số thập phân, không dùng ký hiệu mũ; circle → `"center"`.
- **Test**: (1) round-trip 1000 instance train (area, centroid, ub khớp `instance.py` sai ≤ 1e-9; đối chiếu bằng script Python xuất expected); (2) `write_output` **byte-identical** với `solution.format_output` trên 30 layout `final_S2`; (3) mảnh circle/đỉnh ≥ 256/quantity lớn/JSON thiếu trường → lỗi rõ ràng không panic.
- **DoD**: 3 nhóm test xanh; fuzz nhẹ (cargo test với 1000 JSON hỏng sinh ngẫu nhiên) không panic.

### M2 — `geom` (Sonnet, ~2 h, cùng agent với M1 hoặc song song)
```rust
pub fn poly_area_centroid(v:&[P2])->(f64,P2);
pub fn exact_polygon_distance(a:&[P2], b:&[P2]) -> f64;     // 0 nếu cắt/chạm/chứa; port numpy narrow phase
pub struct Grid { /* bbox hash/sweep, margin 2.0 */ } impl Grid { pub fn pairs(&self, boxes:&[[f64;4]], margin:f64)->Vec<(u32,u32)> }
pub fn translate(..), rotate_about(..), bbox(..)
```
- Giữ cùng ngữ nghĩa với `validate.py`: `_cross_any` kiểm *orientation strict* (`d1>0&d2<0`…), `_pip` ray casting, khoảng cách = min khoảng cách đỉnh–cạnh hai chiều.
- **Test**: 5 000 cặp đa giác ngẫu nhiên + cạnh sát/chạm/lồng nhau; so với Python `exact_polygon_distance` (đã xuất JSON expected) sai ≤ 1e-9; trường hợp suy biến (cạnh song song trùng đường, khoảng cách đúng 1.0).
- **DoD**: parity ≤ 1e-9; benchmark: 500 mảnh, 40 k cặp ứng viên < 0.5 s.

### M3 — `validate` (Sonnet, ~3 h) — **GATE #1**
```rust
pub struct Report { pub valid: bool, pub n: u32, pub min_gap: Option<f64>, pub n_errors: usize,
                    pub codes: BTreeMap<String,usize>, pub errors: Vec<String> /*<=50*/ }
pub fn validate(inst:&Instance, out:&OutputDoc) -> Report;     // luôn dùng narrow-phase exact
pub fn recover_placements(inst:&Instance, out:&OutputDoc)->(Vec<Placement>, Vec<String>); // fit_rigid
```
Port đủ: rigid fit (u = z/|z|, residual ≤ 1e-6, cùng số đỉnh/thứ tự), bounds ±1e-6, gap (`dist+1e-10 < 0.999999` ⇒ lỗi), kit-completeness, mã lỗi `BAD_FORMAT/UNKNOWN_PIECE/NOT_RIGID/OUT_OF_SHEET/GAP_VIOLATION/INCOMPLETE_KIT`, circle (`center`, trừ bán kính). CLI: `kas validate --instance X --output Y [--json]` và `kas-bench validate-batch manifest.json`.
- Test song hành chi tiết ở mục 6.
- **DoD**: bộ parity 6.1 qua 100 % (verdict, tập mã lỗi, `min_gap` sai ≤ 1e-9); thời gian validate 1 layout 480 mảnh < 0.3 s (Python ~vài giây).

### M4 — `safety` (Sonnet, ~2.5 h)
```rust
pub fn clamp_into_sheet(inst:&Instance, lay:&mut Layout) -> ClampReport;       // fix_y: dịch cứng tối thiểu nếu thò ≤ 1e-3
pub fn preventive_jitter(inst:&Instance, lay:&mut Layout, seed:u64);           // Δ∈[1e-8,5e-8] rad, 41 mức, màu hoá bbox margin 2.0
pub fn parallel_risk_pairs(inst:&Instance, lay:&Layout) -> Vec<(u32,u32)>;      // dự đoán false-positive demo checker
```
Cần đọc `experiments/harness/node_oracle.js` / `docs/competition/checker_site` để port đúng hàm `ft` (**chưa đọc — [H]**: ghi nhận là việc đầu tiên của M4).
- **Test**: xem 6.3. **DoD**: sau `safety` mọi layout trong corpus qua cả Python exact và node oracle; dịch chuyển tối đa ≤ `rmax·5e-8·1.01`; idempotent (chạy 2 lần không làm hỏng).

### M5 — Fork sparrow + `run_block` (Sonnet, ~4–5 h; **rủi ro cao nhất, bắt đầu song song với M1–M4**)
Việc: copy sparrow src → `crates/sparrow`, áp P1,P2,P3,P5,P6,P7,P8 (P4 hoãn đến M9). Viết `kas-core::blocks`:
```rust
pub struct BlockSpec { pub k: u8, pub seed: u64, pub workers: usize, pub explore_s: f32, pub compress_s: f32,
                       pub warm: Option<Arc<BlockLayout>>, pub target: Option<Arc<AtomicF32>> }
pub struct BlockResult { pub layout: BlockLayout /*sparrow frame f32*/, pub trace: Vec<(f32 /*s*/, f32 /*width*/)>, pub stats: RunStats }
pub fn run_block(inst:&Instance, spec:&BlockSpec, clock:&Clock, stop:&AtomicBool,
                 on_improve:&mut dyn FnMut(&BlockLayout)) -> anyhow::Result<BlockResult>;
```
Bên trong: dựng `ExtSPInstance` bằng đúng công thức `to_sparrow` (item `id=type_index`, `demand=quantity·k`, `orientation.rotation=continuous`, không reflection, `min_item_separation=1.005`, `strip_height=W−2·0.003+2·1.005`) rồi dùng `Importer::new(config.cde_config, poly_simpl_tolerance, narrow_concavity_cutoff_ratio)` + `import_instance` (cùng đường với CLI ⇒ không sinh lệch hành vi). Thêm `catch_unwind` quanh job (sparrow có `expect`/`unwrap` trong `search_placement`, `exploration_phase`).
- **Test**: (a) `block_matches_cli`: 6 set × k∈{1,2} × T=20 s × 3 seed, w=2: phân phối width/kit của `run_block` vs binary `external/sparrow_s1` (cùng cấu hình) không khác biệt có ý nghĩa (|Δmean| ≤ 0.4 %, ≈ ½ nhiễu seed cv 0.6 %); (b) `target`: đặt target = 0.99·width_ref ⇒ job dừng sớm trong ≤ 1 s sau khi đạt; (c) `stop` flag: dừng ≤ 0.5 s sau khi set (k=4, 160 mảnh), kiểm F4 đã vá; (d) panic giả (feature test) bị bắt, process sống; (e) 8 job song song, không data race (`RUSTFLAGS=-Zsanitizer=thread` chỉ chạy trên nightly ở máy dev, không nằm trong build nộp); (f) `from_sparrow`/`to_sparrow` khớp Python (M6).
- **DoD**: (a)–(f) xanh; `evals/s` mỗi job ≥ 0.95× CLI gốc (đo bằng bộ đếm P7, 3 lần); bộ đếm xuất được JSONL.

### M6 — `convert` + thư viện khối (Sonnet, ~1.5 h)
```rust
pub fn from_sparrow(inst:&Instance, k:u8, b:&BlockLayout) -> Layout;   // T = t + Rot(θ)·G − sep ; set_id = (đếm theo loại)/quantity
pub fn normalise_block(inst:&Instance, lay:&Layout) -> Block;           // dịch để xmin = 0; width = xmax−xmin (f64)
pub fn rot180(inst:&Instance, b:&Block) -> Block;                       // quanh (cx, W/2): θ+π, (x,y)→(2cx−x, W−y)  — H3f
pub struct Block { pub k:u8, pub lay: Layout, pub width: f64, pub tag: BlockTag{seed:u64, rot180:bool, t_found:f32} }
```
- **Test**: `results/bench/h3e/blocks/*.json` (đã là Solution của ta, `[set,type,θ,tx,ty]`) — kiểm `materialise`+`width` khớp Python `xrange_`; rot180 hợp lệ (validator Rust: nằm trong dải, gap giữ nguyên) trên 50 block; từ sparrow JSON mẫu trong `results/bench/h3e` (nếu còn) so `from_sparrow` với Python từng placement sai ≤ 1e-9 (cùng input f32).
- **DoD**: parity số học; rot180 không đổi `min_gap`.

### M7 — `compose` (Sonnet, ~4 h) — **GATE #2 (replay H3e)**
```rust
pub struct Lib { pub blocks: Vec<Block> }               // mọi (k, seed, rot180)
pub fn pair_offset(a:&Block, b:&Block) -> f64;          // = h3.pair_offset: trượt b sang trái đến khi dist ≥ 1.003
pub fn slide_left(fixed:&PolySet, mov:&PolySet, start_dx:f64, step:f64, target:f64, floor:f64) -> f64; // quét 3 mm + bisect 14 lần (giữ nguyên ngữ nghĩa Python)
pub fn dp_compose(inst:&Instance, lib:&Lib, l:f64) -> Plan { n:u32, seq:Vec<u16>, length:f64 };      // = h3.compose (relaxation)
pub fn assemble(inst:&Instance, lib:&Lib, seq:&[u16]) -> Layout;                                      // slide so với hợp mọi khối đã đặt (như h3.assemble)
pub fn excess_for(inst:&Instance, lib:&Lib, n_plus:u32) -> f64;                                       // độ dài DP cho n+1 − L  (dùng cho tail/scheduler)
```
Tối ưu hiệu năng (sau khi parity xanh): cache `PolySet` (bbox từng mảnh, sắp theo x), cắt tỉa theo bbox chồng y và x; cache offset theo cặp khối. Mục tiêu `compose` ≤ 0.5 s cho 8–16 khối (Python: ≤ 4 s [E]).
- **Test (xác định, không phụ thuộc sparrow)**: `replay_h3e`: nạp đúng thư viện khối mà `build_final.py` đã chọn (`results/bench/h3e/blocks/{set}_k1_T80_s{0,1}.json`, `_k2_T80_s{0,1}`; best-of-S theo width) cho 30 set ⇒ Rust `dp_compose` phải cho **cùng n và cùng seq** như `final_S2.jsonl` (n/UB 0.8471, 600 kit) và `xmax` sai ≤ 1e-2 mm; `assemble` + `validate` + `safety` ⇒ 30/30 valid; thêm `rot180` ⇒ kỳ vọng 601 kit ([E] H3f `final_rot.jsonl`).
- **DoD**: replay 30/30 trùng n; thời gian compose ≤ 1 s/instance trên M1 (mục tiêu 0.5 s); offset khác Python ≤ 1e-3 mm trên 12 instance (như kiểm `asm_check` của H3f).

### M8 — `sched` + `fallback` + `clock` + bin `kas` (Sonnet, ~5 h; Opus review kỹ)
Giao diện (xem chi tiết mục 4):
```rust
pub struct Clock { start: Instant, hard: Duration, reserve: Duration }  // hard = --time (110 s), reserve ≈ 3 s (đo ở M8)
pub struct Incumbent { /* Mutex<Option<Committed{layout, n, source, t}>> */ }
pub fn run(inst:Instance, cfg:Config) -> Outcome;      // trả nghiệm đã validate; luôn ghi file atomic mỗi lần cải thiện
pub fn stage0_shelf(inst:&Instance) -> Layout;          // bbox shelf, luôn hợp lệ nếu mỗi kit vừa 1 hàng
```
- **Test**: xem 4.7 (deadline, kill giữa chừng, mọi lõi bận, input cực đoan).
- **DoD**: end-to-end `kas` trên mini_30 với policy A (tĩnh, như H3e) ⇒ 30/30 valid cả hai checker, wall mỗi set ≤ 100 s (đo từ lúc fork process đến khi file đóng, `/usr/bin/time -l`), kit tổng ≥ 597 (tái hiện H3e ±3).

### M9 — `tail` (H4: target-width, rot180, warm compress; LNS tuỳ chọn) (Sonnet, ~4 h)
```rust
pub fn plan_targets(inst:&Instance, lib:&Lib) -> Option<TargetPlan{ n_plus:u32, excess:f64, dominant:Vec<(BlockKey, need_pct:f64)> }>;
pub fn decide_phase2(plan:&TargetPlan, time_left:f32) -> Phase2;   // theo bảng H3f: need% ≤0.5→seed mới/warm ; 0.5–1.5→warm compress; >1.5→bỏ n+1
```
LNS pinned (patch P4) là **stretch**: [E] 0/8 instance +1 ở 35 s, 1/8 ở 300 s ⇒ kỳ vọng +0.002–0.004; chỉ làm nếu M8/M9 xong trước 16/12 trưa.
- **Test**: `tail_replay`: dùng block H3f (`results/bench/h3f/blocks`), 10 instance near-miss (`targets.json`) ⇒ chọn đúng "dominant block" và need% khớp `targets.json` sai ≤ 0.05 %; end-to-end 10 instance: kỳ vọng ≥ 3/10 đạt n+1 như H3f (`achieved.txt`).
- **DoD**: policy B ≥ policy A + 2 kit trên mini_30 (3 seed, trung vị) và 0 invalid.

### M10 — Đóng gói, benchmark, ablation flags (Haiku + Sonnet, 2 h)
- `kas --policy a|b`, `--no-rot180`, `--no-tail`, `--workers-per-job w`, `--no-safety` (chỉ để A5), `--dump-trace dir` (JSONL width-vs-time mỗi job).
- Build các target nộp: `aarch64-apple-darwin` (có sẵn), và cố gắng `x86_64-unknown-linux-musl`, `aarch64-unknown-linux-musl` (xem 8.3). `scripts/build_release.sh` + `SHA256SUMS`.
- **DoD**: bảng kết quả A0–A5/T (mục 7) có số thật hoặc ghi rõ "chưa chạy".

---

## 4. Thiết kế song song (8 lõi, thích ứng số lõi chưa biết)

### 4.1 Thread model
- Một process, `T = --threads` (mặc định `std::thread::available_parallelism()`, tôn trọng cgroup/affinity ở Linux; **trên macOS đếm cả 2 E-core** — F14).
- `w` = workers/job (thread rayon trong `Separator`), `J = ⌊T / w⌋` job slot. Thêm tối đa 1 thread *coordinator* (DP, ra quyết định, verifier/validator, ghi file) chạy nền, ưu tiên thấp; chi phí [D] < 3 % của 1 lõi.
- **Giá trị `w` quyết định bằng thí nghiệm E1 (mục 7.2)**, không đoán: F5 cho thấy w≥2 vứt bớt công; ứng viên: (J=8,w=1) vs (J=4,w=2, như H3e) vs (J=2,w=4). Mặc định tạm thời `w=2` (H3e). Nếu E1 cho thấy `w=1` đạt width tương đương/better-of-seeds tốt hơn ⇒ chuyển mặc định sang `w=1` (và tăng seed đa dạng).

### 4.2 Lập lịch job ban đầu (hàm `plan_jobs(T, budget)`)
Ưu tiên theo giá trị biên (từ H3e/H3f): cả **k=2 và k=1** phải có (b1+b2 hơn k=1-only +2 điểm), sau đó seed thứ 2 của mỗi loại, sau đó seed thứ 3–4. k=3,4 **không** dùng ([E] H3f ý tưởng 1: không bao giờ được DP chọn).
```
thứ tự ưu tiên: (k2,s0) (k1,s0) (k2,s1) (k1,s1) (k2,s2) (k1,s2) (k2,s3) (k1,s3)
T≥8  : w=2 -> 4 job : (k2,s0)(k1,s0)(k2,s1)(k1,s1)         [H3e]
T=4  : w=2 -> 2 job : (k2,s0)(k1,s0)
T=2–3: w=1 -> 2 job : (k2,s0)(k1,s0)
T=1  : tuần tự: k1 trước 40 % thời gian, k2 sau (k1 xong mới có nghiệm hợp lệ nhanh)
T≥16 : thêm job seed (cho đến 8 job w=2); ngoài ra dành lõi dư cho tail stage (4.4)
```
(Nếu E1 chọn w=1: T=8 ⇒ 8 job: 4×k2, 4×k1 hoặc 3:5 theo `dp` ưu tiên; quyết định sau E1.)

### 4.3 Chia sẻ kết quả tốt nhất (Shared state)
- `Shared { lib: RwLock<LibSnapshot>, best_width: [AtomicF32; K×rot], target: [AtomicF32; K], stop: AtomicBool, incumbent: Mutex<..>, trace: Mutex<Vec<..>> }`.
- Listener của mỗi job (trên `report(ExplFeas|CmprFeas)`) chỉ: so `width` mới với best của job; nếu tốt hơn → `export` (thuần f32), `from_sparrow` (f64), đẩy vào queue (`crossbeam`/`std::sync::mpsc`) cho coordinator. **Không** tính DP trong luồng job.
- Coordinator (chu kỳ 1 s hoặc khi có event cải thiện ≥ 0.1 % width, tối đa mỗi 4 s): cập nhật `Lib` (giữ best-per-(k) + top-2 theo seed để DP chọn xen kẽ + bản rot180), chạy `dp_compose` (≤ 0.5 s mục tiêu), nếu `n_new > n_incumbent` ⇒ `assemble` → `safety` → `validate` → `Incumbent.commit()` → ghi file atomic.
- **Tổ hợp tiến hoá**: job nén tiếp khối mới hơn thay vì chạy lại từ đầu bằng cách warm start job kế tiếp từ khối tốt nhất của cùng loại (`BlockSpec.warm`) — dùng ở pha 2 (H3f: warm đạt −0.01…−0.64 %; seed mới đạt −0.76…−1.09 % nhưng cần ~80 s ⇒ chọn theo ngân sách còn lại).

### 4.4 Chính sách thời gian (2 chính sách, quyết định bằng ablation)
- **Policy A (tĩnh, "H3e trong Rust")**: mọi job chạy `explore = compress = T_job/2` với `T_job = hard − reserve − 1 s ≈ 105 s` (đặt `explore:compress=50:50` theo `best_split.json`); cuối cùng compose + rot180 + safety + validate. Đây là mốc tái hiện và nhánh an toàn.
- **Policy B (thích ứng, "H3f native")**: pha 1 đến `t1 ≈ 0.62·hard` (≈ 68 s); coordinator tính `excess(n+1)` và `need%` cho khối trội ([E] H3f bảng; cần ≤ ~1.5 %); (i) `need%≤1.5`: giao `target = width·(1−need%)` cho job loại trội (dừng sớm khi đạt, P3b), giải phóng lõi của job đã đạt cho **warm compress song song** (mỗi lõi 1 seed RNG khác, xuất phát từ khối tốt nhất) tới `hard − reserve`; (ii) `need%>1.5` ⇒ không săn n+1: tiếp tục pha 1 đến hết (width vẫn có thể giúp DP đạt mức n hiện tại tốt hơn khi chuỗi khối thay đổi; **đo, không giả định**) hoặc dừng sớm (4.6).
- Cả hai chính sách dùng chung hạ tầng; cờ `--policy`.

### 4.5 Xử lý deadline, panic, SIGTERM; luôn có nghiệm hợp lệ
Chuỗi đảm bảo "always valid":
1. `t<1 s`: `stage0_shelf` ⇒ commit (qua validator) ⇒ **ghi file ngay** (atomic rename). Nếu không kit nào vừa ⇒ ghi `{"placements": []}` hợp lệ (n=0).
2. Khi job đầu tiên báo nghiệm khả thi (sparrow LBF + explore thường vài giây [H]) ⇒ DP với thư viện hiện có ⇒ commit ⇒ ghi lại.
3. Mỗi cải thiện: chỉ `Incumbent.commit` khi `validate(...).valid && n > n_cur` (hoặc n bằng nhưng `min_gap` an toàn hơn); ghi lại atomic.
4. Hard deadline: `Clock.hard` (mặc định 110 s tính từ **đầu `main`**; cộng thêm hằng số bù khởi động process [H]); `reserve` = tối đa(3 s, 6×thời gian compose+validate+write đo gần nhất); jobs dừng ở `hard−reserve`.
5. **Watchdog thread**: tại `hard + 3 s` nếu bin chưa thoát ⇒ in lỗi, đảm bảo file incumbent đã ghi, `process::exit(0)`.
6. `catch_unwind` quanh mỗi job và quanh `compose`/`validate`; job panic ⇒ log, slot được tái dùng cho job mới (seed khác) nếu còn ≥ 25 % thời gian.
7. Bắt `SIGTERM/SIGINT` (crate `ctrlc` đã có trong sparrow-cli) ⇒ dừng mềm + ghi incumbent.

### 4.6 Early stopping
- **Tuyệt đối**: `n == inst.ub` ⇒ dừng ngay (không thể tốt hơn).
- **Cấp job**: job (k,seed) có width > 1.01× best cùng loại tại `t ≥ 0.5·hard` ⇒ dừng, lõi chuyển sang seed mới warm từ best (4.3) [H, chưa ablation].
- **Cấp bài toán (tuỳ chọn, mặc định TẮT)**: khi `need%>3.5 %` (H3f: >1 % đạt 0/2; >3 % hầu như không) và đã qua `0.6·hard` ⇒ dừng sớm. Lợi ích duy nhất là tie-break theo thời gian chạy (F16); chỉ bật nếu ablation cho thấy không mất kit trên mini_30 (rủi ro mất kit > lợi ích hạng phụ).

### 4.7 Test của scheduler (M8)
- `deadline_hard`: `--time 20` ⇒ process thoát ≤ 20.5 s trên 30 set × (k lớn nhất = 160 mảnh).
- `kill_midway`: `kill -TERM` ở 7 mốc thời gian ngẫu nhiên ⇒ file output luôn parse được và qua validator (7 × 5 set); `kill -KILL` cũng để lại file hợp lệ (nhờ ghi atomic).
- `panic_injection`: feature `inject_panic` làm job (k1,s0) panic ở t=5 s ⇒ kết quả vẫn hợp lệ, n ≥ n của chạy không có (k1,s0) − 1.
- `threads_sweep`: `--threads {1,2,3,4,8,16}` ⇒ luôn valid; kit tổng đơn điệu xấp xỉ (cho phép −1 nhiễu); ghi bảng (không ép đơn điệu).
- `oversubscribe`: chạy 2 `kas` song song trên 8 lõi ⇒ cả hai valid, wall ≤ `hard+1`.
- `degenerate`: 1 loại mảnh, mảnh lớn gần bằng W, kit không vừa hàng nào (n=0), 3 đỉnh, 256 đỉnh, quantity lớn, circle tổng hợp.

---

## 5. (đã gộp vào mục 4) — Ghi chú về song song mức worker

Đề xuất dài hạn nếu E1 xác nhận giả thuyết F5: giữ `w=1` cho mọi job và thêm "ensemble best-of" ở mức coordinator (job chọn nghiệm tốt nhất của nhóm sau mỗi nửa chặng, copy sang job yếu ⇒ như *population restarts*). Việc này thay đổi thuật toán (không bảo toàn H3e) ⇒ chỉ làm nếu A/B trên mini_30 cho kết quả tốt hơn có ý nghĩa.

---

## 6. Cổng đúng đắn (correctness gates)

### 6.1 Parity validator Rust ↔ Python ↔ node oracle (≥ 200 layout)
Corpus (sinh bằng `scripts/gen_parity_corpus.py`, lưu `tests/fixtures/parity/manifest.json` + expected Python):

| Nhóm | Số lượng (tối thiểu) | Nguồn |
|---|---|---|
| Hợp lệ thật | 30 + 28 + 130 + ≥ 12 | `results/bench/h3e/final_S2/*.json`, `results/bench/h3_p3_repaired`, `results/bench/h3f/final_{rot,rotwarm,rotfresh}*` (+ layout đã repair) |
| Đột biến "sát ngưỡng" (kết quả đúng đã biết) | ≥ 60 | lấy ≥ 12 layout hợp lệ, mỗi cái 5 biến thể: dịch 1 mảnh sao cho gap = 1−0.5e-6 (PASS), 1−2e-6 (FAIL), 0 (chạm), chồng; ra ngoài biên 0.5e-6 (PASS) / 2e-6 (FAIL) |
| Đột biến cấu trúc | ≥ 40 | bỏ 1 mảnh (INCOMPLETE_KIT), nhân đôi mảnh, đổi `piece_id` lạ, thiếu đỉnh, nhiễu 2e-6 làm hỏng độ cứng (NOT_RIGID), set_id không nguyên, vertices NaN |
| Ca có cạnh song song | ≥ 20 | layout `final_S2` **chưa** qua `safety` (demo checker từng báo lỗi sai) |
| Tổng hợp nhỏ (có circle) | ≥ 15 | 3–6 mảnh, circle, vừa-khít (gap 1.0000001/0.9999991) |
| **Tổng** | **≥ 250** | |

Tiêu chí (script `compare_parity.py`): (a) **verdict Rust == verdict Python exact** 100 %; (b) tập mã lỗi giống nhau, số lỗi GAP khớp; (c) |min_gap Rust − Python| ≤ 1e-9 trên mọi layout hợp lệ; (d) với node oracle: trên mọi layout sau `safety` ⇒ oracle valid 100 %; trên nhóm đột biến FAIL ⇒ oracle cũng FAIL (loại trừ nhóm false-positive đã ghi ở `exp_oracle_repair`, vốn oracle FAIL còn Rust PASS — phải liệt kê và khớp với danh sách `parallel_risk_pairs`).
Chạy trong CI cục bộ `scripts/check.sh --parity` (cần python3 + node có sẵn trên máy dev; **không** là phụ thuộc của binary nộp).

### 6.2 Output format
- Test byte-identical với `solution.format_output` (30 layout), kiểm: `set_id` liên tục từ 1, `piece_id` là id đầu vào (kể cả id không phải số), 10 chữ số thập phân, không `e`/`NaN`, kết thúc `\n`, JSON parse được bởi `json.loads` Python và `JSON.parse` node.
- Thứ tự mảnh trong kit không ảnh hưởng (kiểm bằng hoán vị ngẫu nhiên → validator Rust cùng verdict).

### 6.3 `post::safety`
- `clamp`: tạo ca thò ra 5e-4 và 5e-3 (chỉ cái đầu được sửa); `jitter`: dịch ≤ `rmax·5e-8`, tô màu: không hai mảnh có bbox gần nhau (margin 2.0) cùng mức Δ; idempotent theo `seed`.
- Parity với `oracle_repair.preventive_jitter` về **tính chất** (không cần cùng giá trị Δ): cả 30 `final_S2` + 130 H3f sau Rust-`safety` ⇒ Python exact valid, oracle valid, `min_gap` giảm ≤ 2e-5 mm so với trước jitter.
- Ngưỡng chấp nhận để thay nghiệm: `validate` nội bộ (f64) valid **và** `min_gap ≥ 1.000` − 1e-7? (khác với ngưỡng chính thức 0.999999) — chốt dùng ngưỡng nội bộ chặt hơn `≥ 1.0 − 2e-7` làm "vùng đệm an toàn" để đề phòng chênh lệch checker thật [H]; báo Opus nếu nghiệm tốt nhất rơi vào vùng này.

### 6.4 Cổng build
`cargo test --release` xanh; `cargo clippy -D warnings` (kas-core); không `unsafe` trong kas-core (trừ khối đã giải trình); `cargo deny`-style kiểm giấy phép thủ công (mục 8.4).

---

## 7. Kế hoạch đo hiệu năng

### 7.1 Chỉ số
| Chỉ số | Cách lấy | Dùng để |
|---|---|---|
| `evals/s`, `moves/s`, `iter/s` mỗi job | `SeparationResult{total_evals,total_moves,iterations,elapsed_seconds}` (đã có trong listener, F2) cộng bộ đếm P7 | so Rust in-process vs CLI; scaling theo số job |
| `separate()` calls/s, tỉ lệ thành công | đếm `report_separation_result` | tốc độ thử shrink ở compress |
| Width-vs-time mỗi (k, seed) | chuỗi `CmprFeas/ExplFeas` ⇒ `trace` JSONL (`--dump-trace`) | đường cong chất lượng theo thời gian; chọn explore:compress; chọn `t1` policy B |
| Tỉ lệ thời gian: `search_placement` vs đồng bộ (`prob.save`, `load`, `ct.clone`) | P7 `Instant` tích luỹ | bằng chứng cho/ chống F5 |
| Hiệu suất song song `η = (evals/s trên mỗi job khi chạy J job) / (evals/s khi 1 job)` | E1/E2 | phát hiện bão hoà bộ nhớ/E-core |
| Thời gian cố định: parse, fallback, compose, validate, safety, write | `Clock` mốc | giảm `reserve` |
| Chất lượng: kit/instance, n/UB, #invalid mỗi checker, `min_gap` | script tổng hợp | tiêu chí chấp nhận |
| Wall tổng (từ spawn đến exit), RSS tối đa | `/usr/bin/time -l` | ≤ ngân sách, bộ nhớ |

### 7.2 Thí nghiệm
- **E1 (làm TRƯỚC khi viết Rust, ~45 phút máy trống, bằng binary hiện có `external/sparrow_s1/target_simd/release/sparrow` hoặc bản `target_native`)**: trên 6 set mini_30 × k∈{1,2}: cấu hình tương đương 8 thread: (8 tiến trình × `--workers 1`), (4 × 2), (2 × 4), mỗi cái T=40 s explore:compress 50:50, 3 seed. So sánh: best-of-group width, median width, tổng evals/s. Kết luận cho `w` mặc định (4.1). Cảnh báo: **máy phải trống** (H3e/H3f đã bị nhiễu S1 chạy song song, load 6–10); ghi `uptime` mỗi run.
- **E2 (sau M5)**: so `run_block` vs CLI (đã nêu M5-a); đo `η` khi 1,2,4,8 job song song (xác định ảnh hưởng 6P+2E, memory bandwidth).
- **E3 (profiling lõi, sau E2)**: ngân sách ≤ 2 h; thứ tự giả thuyết (mỗi cái chỉ sửa nếu số đo ủng hộ): H-a overhead đồng bộ master/worker (`prob.save`, `restore`, `ct.clone` mỗi iteration); H-b cấp phát bộ nhớ (thử `mimalloc`, đặc biệt cần cho musl, 8.3); H-c vòng lặp `search_placement` (đường nóng collision detection/poles — không đụng thuật toán); H-d false sharing/`Arc` clone ở worker. Công cụ: bộ đếm P7 (chính), `/usr/bin/sample <pid> 15 -file out.txt` (có sẵn, F14), `dtrace` hầu như không dùng được khi SIP bật [H]; `samply`/`cargo flamegraph` cần cài từ mạng — chỉ dùng nếu `cargo install` được (chưa kiểm, [H]); Linux/x86 qua docker `--platform linux/amd64` + `perf` nếu daemon chạy [H].
- **E4 (đường cong thời gian)**: `T_job ∈ {40, 60, 80, 100}` s cho k=1,2 trên 12 set ⇒ vẽ width/kit vs T (cập nhật bảng H3e cho Rust) để định giá "thời gian tiết kiệm".

### 7.3 Ngân sách tính toán (thực tế, để không hứa quá)
1 lượt mini_30 ở `T=110 s` ≈ 30 × 110 s ≈ **55 phút** máy trống; eval 200 set ≈ **6.1 giờ**/cấu hình/seed. Với ~30 giờ máy khả dụng 14–16/12 (và có thể chia với Track khác — cần PO/Opus phân lịch): 
- Điều chỉnh/ablation dùng **proxy `T=55 s` trên mini_30** (≈ 28 phút/cấu hình) + 1 điểm chuẩn ở T=110;
- Chỉ **một** lượt eval 200 set cho cấu hình cuối (đêm 16→17/12, 6 h) + sparrow-thuần A0 chạy trên subset 60 set (≈ 1.8 h) — không chạy đủ A1–A5 trên 200 set; nói rõ trong báo cáo.

### 7.4 Tiêu chí chấp nhận (acceptance)
| ID | Điều kiện | Ngưỡng |
|---|---|---|
| ACC-1 | `replay_h3e` (M7): cùng thư viện khối ⇒ cùng n | 30/30 trùng, 600 kit |
| ACC-2 | Tái hiện H3e bằng `kas --policy a --time 100`, mini_30, 3 seed | median tổng kit ≥ 600, min ≥ 597; **wall ≤ 100 s** mỗi set; 0 invalid (exact + oracle) |
| ACC-3 | "Thời gian tiết kiệm → chất lượng": `kas --policy a` ở `--time 110` | tổng kit ≥ 603 (kỳ vọng +0.1–0.3 điểm từ E4); báo cáo cả kết quả âm |
| ACC-4 | Policy B (rot180 + target + warm) `--time 110` | tổng kit ≥ 602 median (H3f: 0.8503); stretch 604 |
| ACC-5 | Không hồi quy tốc độ lõi | `evals/s` mỗi job ≥ 0.95× CLI; `η(8 job)` ≥ 0.75 (báo cáo giá trị đo) |
| ACC-6 | An toàn | 0 invalid trên toàn bộ chạy; `kill_midway` 35/35 hợp lệ |
| ACC-7 | Hiệu năng validator/compose | validate ≤ 0.3 s; compose ≤ 1 s; reserve ≤ 3 s |
| ACC-8 | Ablation A0 (sparrow thuần, cùng binary/8 lõi/cùng giờ) | báo cáo n/UB; kỳ vọng KAS ≥ A0 + 4 điểm ([E] H3a +3.5 điểm so với 0.803) |

Kết luận "x× nhanh hơn Python-orchestrated" chỉ nêu khi có số E2/E4 (cùng chất lượng ở T nhỏ hơn).

---

## 8. Rủi ro và biện pháp

### 8.1 Nội bộ sparrow / jagua-rs
- `expect/unwrap/assert` trong lõi có thể panic ở dữ liệu lạ (F4/E5) ⇒ `catch_unwind` + test `degenerate`; panic trong thread rayon lan sang `pool.install` (đã bắt ở mức job).
- `separate()` vòng trong không kiểm kill (F4) ⇒ P3a + test (c) M5.
- Patch pinned dùng global (F7) ⇒ P4 mới làm khi cần; nếu P4 quá tốn ⇒ bỏ LNS (kỳ vọng +0.002–0.004 thấp).
- Không tất định (timing quyết định `shrink_decay` TimeBased, deadline) ⇒ không thể replay bit-exact; mọi so sánh dùng phân phối nhiều seed; `replay_h3e` (M7) xác định vì bỏ qua sparrow.
- Hiệu năng thật của sparrow ở `w>2` yếu (F5) — nếu E1 xác nhận, đừng kỳ vọng tăng theo lõi ở máy chấm nhiều lõi; tăng seed/đa dạng thay vì workers.

### 8.2 f32 và hình học
- Giữ `SEP=1.005`, `YS=0.003` và `GAP+0.003=1.003` khi ghép khối (F9, [E] H3); ghép ở f64. Nghiệm cuối luôn qua validator f64 ⇒ f32 chỉ có thể làm *mất kit*, không làm nộp nghiệm sai.
- Circle ⇒ đa giác ngoại tiếp m=32 (≈ −1 % diện tích hiệu dụng); output vẫn là `center` ⇒ validator tính theo bán kính thật (hình tròn thật nằm trong đa giác ⇒ an toàn). **Chưa có dữ liệu thật** để kiểm (F11) ⇒ test tổng hợp; thêm cờ `--circle-sides`.
- Lỗi tích luỹ khi `rot180`/ghép nhiều khối: `assemble` trượt so với hợp mọi khối (không cộng dồn offset ⇒ không tích luỹ).

### 8.3 Build tái lập trên máy chấm, static binary, cross-compile
- Chưa biết máy chấm là Linux x86_64 hay arm64/macOS hay họ có cargo [H, then F16 "ngôn ngữ không giới hạn", thể thức nộp chưa rõ]. Chiến lược: (1) nộp **source + vendor + lockfile** để `cargo build --release --offline` chạy được với rustc ≥ 1.90; (2) kèm binary dựng sẵn cho `aarch64-apple-darwin` (có thể kiểm ngay), và `x86_64-unknown-linux-musl`/`aarch64-unknown-linux-musl` nếu `rustup target add` hoạt động (cần mạng, [H]) với linker phù hợp (không có `zig`/`cross` trên máy — F14; docker có `/usr/local/bin/docker` nhưng daemon chưa kiểm).
- **musl + glibc malloc/ musl malloc chậm đa luồng** ⇒ dùng `mimalloc`/`jemalloc` (cần trình biên dịch C; vendored) — đo ở E3; nếu không build được thì build `gnu` động và khai báo glibc tối thiểu.
- Kiểm tra: binary chạy với `env -i` (không biến môi trường), không đọc `HOME`, không ghi ra ngoài `--output` (sparrow CLI mặc định ghi `output/log.txt` — **thư viện `kas` không dùng logger tệp**), không phụ thuộc `node`/`python`.
- Số lõi máy chấm chưa biết ⇒ `plan_jobs` thích ứng (4.2); kiểm bằng `taskset`-tương đương: trên macOS không có `taskset` ⇒ mô phỏng bằng `--threads N` (không phải cô lập CPU thật, ghi chú).
- Thời gian đo bởi BTC (wall vs CPU, có tính khởi động?) chưa công bố (F16) ⇒ mặc định `--time 110`; nếu đo bằng CPU time thì chạy 8 lõi sẽ vượt 120 s ⇒ **rủi ro lớn cần hỏi BTC/PO**; cung cấp `--cpu-budget` để quy đổi (T_wall = 110/T).

### 8.4 Giấy phép
- sparrow MIT: giữ `LICENSE` + dòng bản quyền trong `crates/sparrow`, ghi `PATCHES.md`; khai báo trong `logs/third_party.md` (cập nhật dòng sparrow từ "chỉ làm mốc" thành "fork thư viện, dùng trong sản phẩm").
- jagua-rs MPL-2.0 (file-level copyleft): dùng **nguyên bản, không sửa file** ⇒ chỉ cần giữ nguyên thông báo giấy phép và cung cấp được mã nguồn của các file MPL (đã có trong `vendor/`). **Nếu buộc sửa jagua-rs** thì file đã sửa phải công khai theo MPL; quyết định cần Opus/PO. Mã của ta (kas-core) không bị ràng buộc.
- Thể lệ: thư viện mở có giấy phép phù hợp được phép nhưng phải khai báo (the_le.md L214–215, 580); "mọi dòng mã phải viết trong 24+ giờ thi" (L204) áp cho vòng chung kết [H] — cần PO xác nhận cách tính fork sparrow và vòng áp dụng.

### 8.5 Rủi ro kế hoạch
- Gain nhỏ so với công sức (mục 0): mitigated bởi kill criterion + E1 sớm.
- Nhiễu CPU khi benchmark (đã gây nhiễu H3e/H3f): quy ước **khung giờ máy trống**; ghi `uptime` mỗi run; không build nặng khi đo.
- E-core: kết quả scaling trên M1 Pro không ngoại suy được sang máy chấm.
- Thiếu thời gian eval (7.3).

---

## 9. Lịch ngày 14–16/12 và checkpoint cho Opus

Phân công song song (không sửa cùng file): Sonnet-A (M1–M4: `kas-core/{model,io,geom,validate,safety}`), Sonnet-B (M5–M6: `crates/sparrow`, `kas-core/{blocks,convert}`), Sonnet-C (M7 sau khi M2 xong; `kas-core/compose`), Haiku (M0, corpus parity script, tài liệu, build scripts). Opus: chốt `model.rs`, review mỗi checkpoint, chạy lại test/benchmark độc lập.

| Thời điểm | Việc | Checkpoint (Opus review, đọc diff thật + chạy lại lệnh) |
|---|---|---|
| **14/12 sáng (đến ~10:00)** | Opus duyệt kế hoạch + chốt `model.rs`; **E1** chạy 45 phút trên máy trống (chưa build gì song song); Haiku M0 | — |
| 14/12 10:00–18:00 | Sonnet-A: M1,M2,M3; Sonnet-B: M5 (fork + P1,P2,P3,P5–P8), Haiku: corpus parity + fixtures | **CP1 (18:00)**: `cargo build --offline` sạch; **validator parity ≥ 250 layout 100 %** (verdict/min_gap/format); E1 ⇒ chốt `w` mặc định; `run_block` chạy được 1 job 20 s |
| 14/12 tối | Sonnet-A: M4 (safety); Sonnet-B: M6; chạy E2 (đo `η`, `run_block` vs CLI) khi máy trống | — |
| 15/12 sáng | Sonnet-C: M7 (port compose) + `replay_h3e`; Sonnet-A: bắt đầu M8 `clock/incumbent/fallback/io-ghi atomic` | **CP2 (12:00)**: `replay_h3e` 30/30 trùng n (600 kit), compose ≤ 1 s; `block_matches_cli` đạt; safety parity |
| 15/12 chiều | M8 `sched` + bin `kas` (policy A); chạy mini_30 @T=55 (28 phút) để kiểm đường ống | **CP3 (18:00)**: end-to-end policy A 30/30 valid cả 2 checker, wall ≤ 100 s; `kill_midway`, `deadline_hard` xanh. **Quyết định kill criterion** (mục 0.3) |
| 15/12 tối–đêm | E3 profiling (nếu CP3 đạt) + 1 lượt mini_30 @T=110 policy A (55 phút, ACC-2 seed 0) | — |
| 16/12 sáng | M9 (tail, policy B); ACC-2 seed 1–2 (2 giờ) song song với code (không chạy cùng lúc build nặng — dùng cửa sổ riêng) | **CP4 (12:00)**: ACC-2 (3 seed) báo cáo; M9 `tail_replay` xanh |
| 16/12 chiều | Policy B @T=110 mini_30 (55 phút ×2 seed); E4 (đường cong T) một phần; đóng gói M10 | **CP5 (18:00)**: ACC-3/4/5/6/7 bảng số; chọn cấu hình cuối (A hay B); build các target nộp; cập nhật `logs/third_party.md`, `decision_log.md` |
| 16/12 đêm → 17/12 sáng | Eval 200 set (cấu hình cuối, 6 h) + A0 subset 60 set; Opus tổng hợp cho B3 | báo cáo kết quả 17/12 |

LNS pinned (P4) chỉ chạy nếu CP3 đạt sớm; nếu không, ghi "chưa làm" trong báo cáo.

---

## 10. Giả định chưa kiểm chứng (cần xác minh trước/khi làm)

1. [H] Lợi ích song song mức job > mức worker (E1). 2. [H] `search_placement` là hot path chính, overhead đồng bộ nhỏ (E3). 3. [H] `SPSolution`/`BlockLayout` là `Send` (cần để chuyển qua thread) — `export()` trả `ExtSPSolution` thuần nên không phụ thuộc điều này. 4. [H] `mimalloc` build được offline/vendor, và có lợi ở Linux/musl. 5. [H] `rustup target add x86_64-unknown-linux-musl` khả thi (mạng), hoặc có linker thay thế. 6. [H] `sample` trên macOS đủ để lấy flame thô; `samply` không cài được. 7. [H] Thời gian khởi động process + đọc JSON trên Python hiện tại ≈ 5–15 s (suy từ "wall ~85 s + compose" của H3e; chưa đo riêng). 8. [H] Hàm `ft` của demo checker (chưa đọc `node_oracle.js`) — M4 phải đọc trước khi port predicate. 9. [H] Cách BTC đo thời gian (wall/CPU) và số lõi máy chấm (F16). 10. [H] Quy định "mã viết trong 24+ giờ" áp dụng thế nào với fork sparrow. 11. [H] ngưỡng "đệm an toàn" 1−2e-7 ở 6.3 có thể quá chặt/quá lỏng so với checker thật. 12. [H] Hành vi `separate()` trên `k=4` (160 mảnh) khi dừng bằng `stop` — M5 (c) kiểm. 13. [H] Mọi số "kỳ vọng" ở mục 0 và 7.4 (ACC-3/4) là dự báo từ H3e/H3f (30 set, nhiễu ±1 kit/set), không phải kết quả đo của Rust.
