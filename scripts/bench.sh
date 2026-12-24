#!/bin/sh
# Benchmark ZeroLang wc against GNU coreutils and uutils/coreutils.
# Usage: scripts/bench.sh [util]
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
UTIL=${1:-wc}
ZL="$ROOT/build/$UTIL"
DEPS="$ROOT/.deps"
GNU_WC=${GNU_WC:-/usr/bin/wc}
UUTILS_VERSION=0.13.0
UUTILS_DIR="$DEPS/coreutils-$UUTILS_VERSION-x86_64-unknown-linux-musl"
UUTILS="$UUTILS_DIR/coreutils"
HYPERFINE_VERSION=2.0.0
HYPERFINE_DIR="$DEPS/hyperfine-v$HYPERFINE_VERSION-x86_64-unknown-linux-gnu"
HYPERFINE="$HYPERFINE_DIR/hyperfine"
WORK="$DEPS/bench-work"
OUT="$ROOT/build/bench-results.txt"

if [ "$UTIL" != wc ]; then
  echo "the benchmark currently covers wc" >&2
  exit 1
fi

if [ ! -x "$ZL" ]; then
  echo "missing $ZL; run scripts/build.sh wc" >&2
  exit 1
fi

mkdir -p "$DEPS" "$WORK"

if [ ! -x "$UUTILS" ]; then
  archive="$DEPS/coreutils-$UUTILS_VERSION-x86_64-unknown-linux-musl.tar.gz"
  url="https://github.com/uutils/coreutils/releases/download/$UUTILS_VERSION/coreutils-$UUTILS_VERSION-x86_64-unknown-linux-musl.tar.gz"
  if [ ! -f "$archive" ]; then
    curl -fsSL "$url" -o "$archive"
  fi
  tar -xzf "$archive" -C "$DEPS"
fi

if [ ! -x "$HYPERFINE" ]; then
  archive="$DEPS/hyperfine-v$HYPERFINE_VERSION-x86_64-unknown-linux-gnu.tar.gz"
  url="https://github.com/sharkdp/hyperfine/releases/download/v$HYPERFINE_VERSION/hyperfine-v$HYPERFINE_VERSION-x86_64-unknown-linux-gnu.tar.gz"
  if [ ! -f "$archive" ]; then
    curl -fsSL "$url" -o "$archive"
  fi
  tar -xzf "$archive" -C "$DEPS"
fi

if [ ! -x "$GNU_WC" ]; then
  echo "GNU wc not found at $GNU_WC" >&2
  exit 1
fi

# 32 MiB of newline-terminated words, plus a 32 MiB binary file.
python3 - "$WORK" << 'PY'
import pathlib, sys
work = pathlib.Path(sys.argv[1])
text = work / "large.txt"
binary = work / "large.bin"
small = work / "small.txt"
line = ("word " * 12) + "\n"
need = 32 * 1024 * 1024
with text.open("w") as fh:
    written = 0
    while written < need:
        fh.write(line)
        written += len(line)
small.write_text("alpha beta\ngamma\n")
binary.write_bytes(bytes(range(256)) * (32 * 1024 * 1024 // 256))
PY

uu() {
  "$UUTILS" wc "$@"
}

check_same() {
  label=$1
  shift
  gnu_out=$("$GNU_WC" "$@" | sed "s|^|$label gnu |")
  zl_out=$("$ZL" "$@" | sed "s|^|$label zl |")
  uu_out=$(uu "$@" | sed "s|^|$label uu |")
  gnu_norm=$("$GNU_WC" "$@")
  zl_norm=$("$ZL" "$@")
  uu_norm=$(uu "$@")
  if [ "$gnu_norm" != "$zl_norm" ] || [ "$gnu_norm" != "$uu_norm" ]; then
    echo "output mismatch for: $*" >&2
    echo "GNU: $gnu_norm" >&2
    echo "ZeroLang: $zl_norm" >&2
    echo "uutils: $uu_norm" >&2
    exit 1
  fi
}

echo "checking output equivalence"
check_same small "$WORK/small.txt"
check_same lines -l "$WORK/large.txt"
check_same bytes -c "$WORK/large.txt"
check_same words -w "$WORK/large.txt"
check_same default "$WORK/large.txt"
check_same binary -c "$WORK/large.bin"
echo "outputs match"

{
  echo "host: $(uname -srm)"
  echo "cpu: $(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2 | sed 's/^ //')"
  echo "cpus: $(nproc)"
  echo "memory_kb: $(awk '/MemTotal/ {print $2}' /proc/meminfo)"
  echo "gnu: $("$GNU_WC" --version | head -1)"
  echo "uutils: $("$UUTILS" wc --version | head -1)"
  echo "zerolang: $("$ZL" --version | head -1)"
  echo "gnu_bytes: $(wc -c < "$GNU_WC")"
  echo "uutils_bytes: $(wc -c < "$UUTILS")"
  echo "zerolang_bytes: $(wc -c < "$ZL")"
  echo "uutils_note: uutils size is the multi-call coreutils binary"
} > "$OUT"

run_case() {
  name=$1
  shift
  echo "benchmark $name"
  "$HYPERFINE" --warmup 2 --min-runs 8 --style none \
    --export-markdown "$WORK/$name.md" \
    -n GNU -n ZeroLang -n uutils \
    "$GNU_WC $*" \
    "$ZL $*" \
    "$UUTILS wc $*"
  {
    echo
    echo "## $name"
    cat "$WORK/$name.md"
  } >> "$OUT"
}

run_case startup "$WORK/small.txt"
run_case lines-32MiB -l "$WORK/large.txt"
run_case bytes-32MiB -c "$WORK/large.txt"
run_case words-32MiB -w "$WORK/large.txt"
run_case default-32MiB "$WORK/large.txt"
run_case binary-bytes-32MiB -c "$WORK/large.bin"

echo "wrote $OUT"
cat "$OUT"
