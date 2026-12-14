#!/usr/bin/env bash
# Local gate: build + kas-core tests; with --parity also run the Python/oracle parity gates (needs .venv + node).
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$HOME/.rustup/toolchains/stable-aarch64-apple-darwin/bin:$PATH"
cargo build --release --offline -p kas-core -p kas -p kas-bench
cargo test --release --offline -p kas-core
if [ "${1:-}" = "--parity" ]; then
  cd ..
  .venv/bin/python kas/scripts/compare_parity.py
  PYTHONPATH=src .venv/bin/python kas/scripts/check_safety.py
fi
