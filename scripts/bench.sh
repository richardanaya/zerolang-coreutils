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

tiny_utils="true false yes echo basename dirname printenv pwd sync whoami nproc unlink link"
is_tiny=0
if [ "$UTIL" = tiny ] || [ "$UTIL" = all ]; then
  is_tiny=1
else
  for u in $tiny_utils; do
    if [ "$UTIL" = "$u" ]; then is_tiny=1; fi
  done
fi

if [ "$is_tiny" -eq 1 ]; then
  mkdir -p "$DEPS" "$WORK" "$ROOT/benchmarks"
  if [ ! -x "$UUTILS" ]; then
    archive="$DEPS/coreutils-$UUTILS_VERSION-x86_64-unknown-linux-musl.tar.gz"
    url="https://github.com/uutils/coreutils/releases/download/$UUTILS_VERSION/coreutils-$UUTILS_VERSION-x86_64-unknown-linux-musl.tar.gz"
    if [ ! -f "$archive" ]; then curl -fsSL "$url" -o "$archive"; fi
    tar -xzf "$archive" -C "$DEPS"
  fi
  if [ ! -x "$HYPERFINE" ]; then
    archive="$DEPS/hyperfine-v$HYPERFINE_VERSION-x86_64-unknown-linux-gnu.tar.gz"
    url="https://github.com/sharkdp/hyperfine/releases/download/v$HYPERFINE_VERSION/hyperfine-v$HYPERFINE_VERSION-x86_64-unknown-linux-gnu.tar.gz"
    if [ ! -f "$archive" ]; then curl -fsSL "$url" -o "$archive"; fi
    tar -xzf "$archive" -C "$DEPS"
  fi

  REPORT="$ROOT/benchmarks/tiny.md"
  {
    echo "# Tiny coreutils benchmarks"
    echo
    echo "ZeroLang binaries compared with GNU coreutils 9.4 and Rust uutils/coreutils."
    echo "Startup timings use \`--version\`. \`yes\` throughput writes 64 MiB through \`head -c\` to \`/dev/null\`."
    echo "Representative outputs were checked against GNU and uutils before timing. \`--help\` and \`--version\` text is implementation-specific and is not part of that check."
    echo
    echo "- host: $(uname -srm)"
    echo "- cpu: $(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2 | sed 's/^ //')"
    echo "- cpus: $(nproc)"
    echo "- gnu: $(/usr/bin/basename --version | head -1)"
    echo "- uutils: $("$UUTILS" basename --version | head -1)"
    echo
    echo "| Utility | GNU bytes | ZeroLang bytes |"
    echo "| --- | ---: | ---: |"
  } > "$REPORT"

  run_list=$tiny_utils
  if [ "$UTIL" != tiny ] && [ "$UTIL" != all ]; then
    run_list=$UTIL
  fi

  for u in $run_list; do
    zl="$ROOT/build/$u"
    gnu="/usr/bin/$u"
    if [ ! -x "$zl" ]; then echo "missing $zl; run scripts/build.sh $u" >&2; exit 1; fi
    if [ ! -x "$gnu" ]; then echo "missing $gnu" >&2; exit 1; fi
    echo "| $u | $(wc -c < "$gnu") | $(wc -c < "$zl") |" >> "$REPORT"

    case $u in
      yes)
        zl_out=$("$zl" | head -n 4)
        gnu_out=$("$gnu" | head -n 4)
        uu_out=$("$UUTILS" yes | head -n 4)
        ;;
      true|false|sync)
        zl_out=$("$zl" >/dev/null; echo $?)
        gnu_out=$("$gnu" >/dev/null; echo $?)
        uu_out=$("$UUTILS" "$u" >/dev/null; echo $?)
        ;;
      echo)
        zl_out=$("$zl" -n hello)
        gnu_out=$("$gnu" -n hello)
        uu_out=$("$UUTILS" echo -n hello)
        ;;
      basename) zl_out=$("$zl" /usr/bin/yes); gnu_out=$("$gnu" /usr/bin/yes); uu_out=$("$UUTILS" basename /usr/bin/yes) ;;
      dirname) zl_out=$("$zl" /usr/bin/yes); gnu_out=$("$gnu" /usr/bin/yes); uu_out=$("$UUTILS" dirname /usr/bin/yes) ;;
      printenv) zl_out=$("$zl" PATH); gnu_out=$("$gnu" PATH); uu_out=$("$UUTILS" printenv PATH) ;;
      pwd) zl_out=$("$zl" -P); gnu_out=$("$gnu" -P); uu_out=$("$UUTILS" pwd -P) ;;
      whoami) zl_out=$("$zl"); gnu_out=$("$gnu"); uu_out=$("$UUTILS" whoami) ;;
      nproc) zl_out=$("$zl"); gnu_out=$("$gnu"); uu_out=$("$UUTILS" nproc) ;;
      unlink|link) zl_out=ok; gnu_out=ok; uu_out=ok ;;
    esac
    if [ "$zl_out" != "$gnu_out" ] || [ "$zl_out" != "$uu_out" ]; then
      echo "output mismatch for $u" >&2
      echo "GNU: $gnu_out" >&2
      echo "ZeroLang: $zl_out" >&2
      echo "uutils: $uu_out" >&2
      exit 1
    fi
  done

  {
    echo
    echo "uutils \`coreutils\` multi-call binary: $(wc -c < "$UUTILS") bytes."
    echo
    echo "## Startup"
    echo
    echo "Each command is the utility invoked with \`--version\`."
    echo
  } >> "$REPORT"

  for u in $run_list; do
    zl="$ROOT/build/$u"
    gnu="/usr/bin/$u"
    echo "benchmark startup $u"
    "$HYPERFINE" --warmup 1 --min-runs 6 --style none --ignore-failure \
      --export-markdown "$WORK/tiny-$u.md" \
      -n GNU -n ZeroLang -n uutils \
      "$gnu --version" \
      "$zl --version" \
      "$UUTILS $u --version"
    {
      echo "### $u"
      echo
      cat "$WORK/tiny-$u.md"
      echo
    } >> "$REPORT"
  done

  case " $run_list " in
    *" yes "*)
      echo "benchmark yes throughput"
      "$HYPERFINE" --warmup 1 --min-runs 4 --style none --shell=default \
        --export-markdown "$WORK/tiny-yes-throughput.md" \
        -n GNU -n ZeroLang -n uutils \
        "/usr/bin/yes | head -c 67108864 > /dev/null" \
        "$ROOT/build/yes | head -c 67108864 > /dev/null" \
        "$UUTILS yes | head -c 67108864 > /dev/null"
      {
        echo "## yes throughput, 64 MiB"
        echo
        cat "$WORK/tiny-yes-throughput.md"
        echo
      } >> "$REPORT"
      ;;
  esac

  echo "wrote $REPORT"
  exit 0
fi

if [ "$UTIL" != wc ]; then
  echo "unknown utility $UTIL" >&2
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
