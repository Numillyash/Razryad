#!/usr/bin/env bash
set -eu
export PATH="$NIGHTLY/bin:$PATH"
export CARGO_HOME="$NIGHTLY/cargo"
export CARGO_TARGET_DIR="$PWD/build/avr/rust"
export RUSTFLAGS="-C target-cpu=atmega328p -C panic=abort -Zlocation-detail=none"
features=()
if [[ $1 == 128 ]]; then features=(--features wide); elif [[ $1 != 8 ]]; then exit 2; fi
cargo build --offline -Zbuild-std=core --target avr-none --release --lib \
    --manifest-path embedded/avr/Cargo.toml "${features[@]}"
extra=()
if [[ ${4:-0} == 1 ]]; then extra=(-DNEGATIVE_CONTROL); fi
avr-gcc -mmcu=atmega328p -Os -std=gnu11 -Wl,--gc-sections -DWORDS="$1" -DPAINT="$2" "${extra[@]}" \
    -DRUST_CORE embedded/avr/probe.c "$CARGO_TARGET_DIR/avr-none/release/libfixed_probe.a" -o "$3"
