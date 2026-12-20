#!/usr/bin/env bash
# Build Bob with rustc (no Rattle compiler needed). Unverified local/test build.
# Usage: ./build.sh [install-path]
set -euo pipefail
cd "$(dirname "$0")"

export PATH="$HOME/.cargo/bin:$PATH"
if ! command -v cargo >/dev/null 2>&1; then
  echo "cargo not found: install Rust from https://rustup.rs" >&2
  exit 1
fi

python3 prepare.py
cargo build --release
cp target/release/bob ./bob
if [ "$#" -ge 1 ]; then
  mkdir -p "$(dirname "$1")"
  install -m 755 target/release/bob "$1"
  echo "installed: $1"
fi
./bob version
