#!/bin/sh
# Benchmark a text or stream ZeroLang coreutil against GNU coreutils and uutils.
# Usage: scripts/bench-text.sh <util>
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
DEPS="$ROOT/.deps"
UUTILS_VERSION=0.13.0
UUTILS_DIR="$DEPS/coreutils-$UUTILS_VERSION-x86_64-unknown-linux-musl"
UUTILS="$UUTILS_DIR/coreutils"
HYPERFINE_VERSION=2.0.0
HYPERFINE_DIR="$DEPS/hyperfine-v$HYPERFINE_VERSION-x86_64-unknown-linux-gnu"
HYPERFINE="$HYPERFINE_DIR/hyperfine"
WORK="$DEPS/bench-work"

if [ "$#" -eq 0 ]; then
  set -- $(find "$ROOT/utils" -mindepth 1 -maxdepth 1 -type d -printf '%f\n' | sort)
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

python3 - "$WORK" << 'PY'
import pathlib, sys
work = pathlib.Path(sys.argv[1])
text = work / "large.txt"
binary = work / "large.bin"
small = work / "small.txt"
uniq = work / "uniq.txt"
line = ("word " * 12) + "\n"
need = 32 * 1024 * 1024
with text.open("w") as fh:
    written = 0
    while written < need:
        fh.write(line)
        written += len(line)
small.write_text("alpha beta\ngamma\n")
binary.write_bytes(bytes(range(256)) * (32 * 1024 * 1024 // 256))
with uniq.open("w") as fh:
    for i in range(900000):
        fh.write(f"line-{i // 3}\n")
PY

check_same() {
  util=$1
  shift
  gnu="/usr/bin/$util"
  zl="$ROOT/build/$util"
  "$gnu" "$@" > "$WORK/out.gnu"
  "$zl" "$@" > "$WORK/out.zl"
  "$UUTILS" "$util" "$@" > "$WORK/out.uu"
  if ! cmp -s "$WORK/out.gnu" "$WORK/out.zl" || ! cmp -s "$WORK/out.gnu" "$WORK/out.uu"; then
    echo "output mismatch for $util: $*" >&2
    exit 1
  fi
}

check_stdin() {
  util=$1
  input=$2
  shift 2
  gnu="/usr/bin/$util"
  zl="$ROOT/build/$util"
  "$gnu" "$@" < "$input" > "$WORK/out.gnu"
  "$zl" "$@" < "$input" > "$WORK/out.zl"
  "$UUTILS" "$util" "$@" < "$input" > "$WORK/out.uu"
  if ! cmp -s "$WORK/out.gnu" "$WORK/out.zl" || ! cmp -s "$WORK/out.gnu" "$WORK/out.uu"; then
    echo "output mismatch for $util stdin: $*" >&2
    exit 1
  fi
}

write_runner() {
  runner=$1
  input=$2
  shift 2
  {
    echo '#!/bin/sh'
    printf 'exec'
    for arg in "$@"; do
      printf " '%s'" "$(printf "%s" "$arg" | sed "s/'/'\\\\''/g")"
    done
    if [ -n "$input" ]; then
      printf " < '%s'" "$input"
    fi
    echo
  } > "$runner"
  chmod +x "$runner"
}

run_case() {
  util=$1
  name=$2
  shift 2
  write_runner "$WORK/run-gnu" "" "/usr/bin/$util" "$@"
  write_runner "$WORK/run-zl" "" "$ROOT/build/$util" "$@"
  write_runner "$WORK/run-uu" "" "$UUTILS" "$util" "$@"
  echo "benchmark $util $name"
  "$HYPERFINE" --warmup 1 --min-runs 5 --style none \
    --export-markdown "$WORK/$util-$name.md" \
    -n GNU -n ZeroLang -n uutils \
    "$WORK/run-gnu" \
    "$WORK/run-zl" \
    "$WORK/run-uu"
}

run_stdin_case() {
  util=$1
  name=$2
  input=$3
  shift 3
  write_runner "$WORK/run-gnu" "$input" "/usr/bin/$util" "$@"
  write_runner "$WORK/run-zl" "$input" "$ROOT/build/$util" "$@"
  write_runner "$WORK/run-uu" "$input" "$UUTILS" "$util" "$@"
  echo "benchmark $util $name"
  "$HYPERFINE" --warmup 1 --min-runs 5 --style none \
    --export-markdown "$WORK/$util-$name.md" \
    -n GNU -n ZeroLang -n uutils \
    "$WORK/run-gnu" \
    "$WORK/run-zl" \
    "$WORK/run-uu"
}

bench_util() {
  util=$1
  zl="$ROOT/build/$util"
  gnu="/usr/bin/$util"
  out="$ROOT/build/bench-$util.txt"
  if [ ! -x "$zl" ]; then
    echo "missing $zl; run scripts/build.sh $util" >&2
    exit 1
  fi
  if [ ! -x "$gnu" ]; then
    echo "GNU $util not found at $gnu" >&2
    exit 1
  fi

  echo "checking output equivalence for $util"
  case $util in
    wc)
      check_same wc "$WORK/small.txt"
      check_same wc -l "$WORK/large.txt"
      check_same wc -c "$WORK/large.bin"
      ;;
    cat) check_same cat "$WORK/large.txt" ;;
    head)
      check_same head "$WORK/large.txt"
      check_same head -c 16777216 "$WORK/large.txt"
      ;;
    tac) check_same tac "$WORK/large.txt" ;;
    tr) check_stdin tr "$WORK/large.txt" a-z A-Z ;;
    cut) check_same cut -d ' ' -f 1 "$WORK/large.txt" ;;
    uniq) check_same uniq "$WORK/uniq.txt" ;;
    nl) check_same nl "$WORK/large.txt" ;;
    seq)
      check_same seq 1 200000
      check_same seq 1 10
      ;;
    base64|base32) check_same "$util" "$WORK/large.bin" ;;
    *)
      echo "no benchmark workload for $util" >&2
      exit 1
      ;;
  esac
  echo "outputs match"

  {
    echo "util: $util"
    echo "host: $(uname -srm)"
    echo "cpu: $(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2 | sed 's/^ //')"
    echo "cpus: $(nproc)"
    echo "memory_kb: $(awk '/MemTotal/ {print $2}' /proc/meminfo)"
    echo "gnu: $("$gnu" --version | head -1)"
    echo "uutils: $("$UUTILS" "$util" --version | head -1)"
    echo "zerolang: $("$zl" --version | head -1)"
    echo "gnu_bytes: $(wc -c < "$gnu")"
    echo "uutils_bytes: $(wc -c < "$UUTILS")"
    echo "zerolang_bytes: $(wc -c < "$zl")"
  } > "$out"

  case $util in
    wc)
      run_case wc startup "$WORK/small.txt"
      run_case wc lines-32MiB -l "$WORK/large.txt"
      run_case wc bytes-32MiB -c "$WORK/large.txt"
      run_case wc words-32MiB -w "$WORK/large.txt"
      run_case wc default-32MiB "$WORK/large.txt"
      run_case wc binary-bytes-32MiB -c "$WORK/large.bin"
      cases="startup lines-32MiB bytes-32MiB words-32MiB default-32MiB binary-bytes-32MiB"
      ;;
    cat)
      run_case cat startup "$WORK/small.txt"
      run_case cat copy-32MiB "$WORK/large.txt"
      cases="startup copy-32MiB"
      ;;
    head)
      run_case head startup "$WORK/small.txt"
      run_case head bytes-16MiB -c 16777216 "$WORK/large.txt"
      cases="startup bytes-16MiB"
      ;;
    tac)
      run_case tac startup "$WORK/small.txt"
      run_case tac reverse-32MiB "$WORK/large.txt"
      cases="startup reverse-32MiB"
      ;;
    tr)
      run_stdin_case tr startup "$WORK/small.txt" a-z A-Z
      run_stdin_case tr upcase-32MiB "$WORK/large.txt" a-z A-Z
      cases="startup upcase-32MiB"
      ;;
    cut)
      run_case cut startup -d ' ' -f 1 "$WORK/small.txt"
      run_case cut field-32MiB -d ' ' -f 1 "$WORK/large.txt"
      cases="startup field-32MiB"
      ;;
    uniq)
      run_case uniq startup "$WORK/small.txt"
      run_case uniq repeats "$WORK/uniq.txt"
      cases="startup repeats"
      ;;
    nl)
      run_case nl startup "$WORK/small.txt"
      run_case nl number-32MiB "$WORK/large.txt"
      cases="startup number-32MiB"
      ;;
    seq)
      run_case seq startup 1 10
      run_case seq count-200000 1 200000
      cases="startup count-200000"
      ;;
    base64|base32)
      run_case "$util" startup "$WORK/small.txt"
      run_case "$util" encode-32MiB "$WORK/large.bin"
      cases="startup encode-32MiB"
      ;;
  esac

  for name in $cases; do
    {
      echo
      echo "## $name"
      cat "$WORK/$util-$name.md"
    } >> "$out"
  done
  echo "wrote $out"
}

for util in "$@"; do
  bench_util "$util"
done
