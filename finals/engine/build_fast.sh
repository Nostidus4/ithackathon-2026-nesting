#!/bin/sh
# Engine build (F10, issue #54). `cargo build --release` alone is now the fast build: feature `lanes` is default,
# panic=abort is set in Cargo.toml. PGO was measured and made things slower (see issue #54), so it is not used.
# Mac ARM: default target CPU is already apple-m1, no -C target-cpu flag needed.
# Linux x86-64: generic x86-64 by default. X86_V3=1 builds for x86-64-v3 only if the CPU has AVX2/FMA/BMI2 (not measured).
set -e
cd "$(dirname "$0")"
FLAGS=""
if [ "${X86_V3:-0}" = "1" ] && [ "$(uname -s)" = "Linux" ] && [ "$(uname -m)" = "x86_64" ]; then
  if grep -q avx2 /proc/cpuinfo && grep -q fma /proc/cpuinfo && grep -q bmi2 /proc/cpuinfo; then FLAGS="-C target-cpu=x86-64-v3"
  else echo "CPU lacks AVX2/FMA/BMI2: using generic x86-64"; fi
fi
RUSTFLAGS="$FLAGS" nice cargo build --release
