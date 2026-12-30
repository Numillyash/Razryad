#!/usr/bin/env bash
set -eu
export PATH="$NIGHTLY/bin:$PATH"
export CARGO_HOME="$NIGHTLY/cargo"
export CARGO_TARGET_DIR="$PWD/build/sim/rust"
export RUSTFLAGS="-C panic=abort -Zlocation-detail=none"
args=()
if [[ $2 == 128 ]]; then args=(--features wide); fi
cargo build --offline -Zbuild-std=core --release --target "$1" --manifest-path embedded/avr/Cargo.toml "${args[@]}"
