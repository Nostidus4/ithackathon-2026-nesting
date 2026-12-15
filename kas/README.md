# kas — solver Rust (Kit-Aware Sparrow)

Workspace gồm: `kas-core` (model, I/O, validator chính xác), `kas-blocks` (khối k bộ qua sparrow), `kas-compose`
(ghép DP + tail), `kas` (binary CLI + scheduler), `sparrow` (fork MIT, xem `crates/sparrow/PATCHES.md`),
`kas-bench` (`validate-batch`, `safety-batch`, `replay`). Hợp đồng model: `MODEL_CONTRACT.md`.

## Build
Toolchain: `rust-toolchain.toml` (kênh `stable`, không dùng nightly).
```bash
cargo build --release --offline          # ra target/release/kas
```

## Chạy
```bash
target/release/kas --input X.json --output Y.json --time 100 [--threads N] [--seed S]
target/release/kas validate --instance X.json --output Y.json --json
```
Mặc định `--time 110`, `--threads 0` (tự chọn), `--seed 0`. Ablation: `--no-k34`, `--no-tail`, `--no-rot180`; `--verbose` để xem log.

## Test
```bash
cargo test --release --offline --workspace     # gồm tests e2e của crate kas
scripts/check.sh [--parity]                    # build + test kas-core; --parity thêm đối chiếu Python/oracle (cần .venv, node)
```
Python tương ứng: `src/nesting/validate.py`, `src/nesting/oracle.py` (xem README ở thư mục gốc repo).
