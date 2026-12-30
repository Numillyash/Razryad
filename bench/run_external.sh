#!/usr/bin/env bash
# From the repository root. Keep the two Cargo projects independent.
set -euo pipefail
out=${1:-build/external}
mkdir -p "$out"
out=$(cd "$out" && pwd)
export CARGO_TARGET_DIR="$out/target"
cxx=${CXX:-g++}
flags=(-std=c++17 -O3 -DNDEBUG)
"$cxx" "${flags[@]}" bench/native.cpp -o "$out/cpp"
"$cxx" "${flags[@]}" bench/gmp.cpp -lgmpxx -lgmp -o "$out/gmp"
"$cxx" "${flags[@]}" bench/boost.cpp -o "$out/boost"
"$cxx" "${flags[@]}" bench/openssl.cpp -lcrypto -o "$out/openssl"
cargo build --locked --release --manifest-path rust/Cargo.toml --example timing
cargo build --locked --release --manifest-path bench/num/Cargo.toml
cp "$CARGO_TARGET_DIR/release/bench-num" "$out/bench-num"
python3 -B bench/compare.py "$out/cpp" "$CARGO_TARGET_DIR/release/examples/timing" \
    --external "$out" > "$out/results.csv"
python3 -B bench/summary.py "$out/results.csv"
