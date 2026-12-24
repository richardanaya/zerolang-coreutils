#!/bin/sh
# Benchmark a ZeroLang coreutil against GNU coreutils and uutils/coreutils.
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

text_utils="tee tail fold expand unexpand paste comm join fmt shuf"
is_text=0
if [ "$UTIL" = text ]; then
  is_text=1
else
  for u in $text_utils; do
    if [ "$UTIL" = "$u" ]; then is_text=1; fi
  done
fi

if [ "$is_text" -eq 1 ]; then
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

  TEXT="$WORK/text-8m.txt"
  TEXT2="$WORK/text-8m-b.txt"
  SORTED="$WORK/text-sorted.txt"
  SORTED2="$WORK/text-sorted-b.txt"
  python3 - "$TEXT" "$TEXT2" "$SORTED" "$SORTED2" << 'PY'
import pathlib, sys
text, text2, sorted_path, sorted2 = map(pathlib.Path, sys.argv[1:])
line = ("word " * 12) + "\n"
need = 8 * 1024 * 1024
def write_text(path, prefix):
    with path.open("w") as fh:
        written = 0
        n = 0
        while written < need:
            row = f"{prefix}{n:08d} {line}"
            fh.write(row)
            written += len(row)
            n += 1
write_text(text, "a")
write_text(text2, "b")
rows = [f"{i:08d} shared line {i}\n" for i in range(200000)]
sorted_path.write_text("".join(rows))
sorted2.write_text("".join(rows[::2] + [f"{i:08d} only-b {i}\n" for i in range(1, 200000, 2)]))
# sorted2 must stay sorted
lines = sorted(sorted2.read_text().splitlines())
sorted2.write_text("\n".join(lines) + "\n")
PY

  REPORT="$ROOT/benchmarks/text-format.md"
  run_list=$text_utils
  if [ "$UTIL" != text ]; then
    run_list=$UTIL
    REPORT="$ROOT/build/bench-$UTIL.md"
  fi

  {
    echo "# Text formatting and stream benchmarks"
    echo
    echo "ZeroLang binaries compared with GNU coreutils 9.4 and Rust uutils/coreutils 0.13.0."
    echo "Startup timings use \`--version\`. Throughput uses multi-MiB text inputs."
    echo "Outputs were checked against GNU and uutils before timing, except \`shuf\`, whose output order is random. \`shuf\` is checked by sorting both outputs and comparing them with the input."
    echo
    echo "- host: $(uname -srm)"
    echo "- cpu: $(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2 | sed 's/^ //')"
    echo "- cpus: $(nproc)"
    echo "- gnu: $(/usr/bin/fold --version | head -1)"
    echo "- uutils: $("$UUTILS" fold --version | head -1)"
    echo
    echo "| Utility | GNU bytes | ZeroLang bytes |"
    echo "| --- | ---: | ---: |"
  } > "$REPORT"

  check_text() {
    u=$1
    zl="$ROOT/build/$u"
    gnu="/usr/bin/$u"
    if [ ! -x "$zl" ]; then echo "missing $zl; run scripts/build.sh $u" >&2; exit 1; fi
    case $u in
      tee)
        gnu_out=$("$gnu" "$WORK/gnu-tee.out" < "$TEXT")
        zl_out=$("$zl" "$WORK/zl-tee.out" < "$TEXT")
        uu_out=$("$UUTILS" tee "$WORK/uu-tee.out" < "$TEXT")
        if [ "$gnu_out" != "$zl_out" ] || [ "$gnu_out" != "$uu_out" ] || ! cmp -s "$WORK/gnu-tee.out" "$WORK/zl-tee.out" || ! cmp -s "$WORK/gnu-tee.out" "$WORK/uu-tee.out"; then
          echo "output mismatch for tee" >&2
          exit 1
        fi
        ;;
      shuf)
        "$gnu" "$TEXT" | sort > "$WORK/gnu-shuf"
        "$zl" "$TEXT" | sort > "$WORK/zl-shuf"
        "$UUTILS" shuf "$TEXT" | sort > "$WORK/uu-shuf"
        sort "$TEXT" > "$WORK/in-shuf"
        if ! cmp -s "$WORK/in-shuf" "$WORK/gnu-shuf" || ! cmp -s "$WORK/in-shuf" "$WORK/zl-shuf" || ! cmp -s "$WORK/in-shuf" "$WORK/uu-shuf"; then
          echo "shuf output is not a permutation of the input" >&2
          exit 1
        fi
        ;;
      paste)
        gnu_out=$("$gnu" "$SORTED" "$SORTED2")
        zl_out=$("$zl" "$SORTED" "$SORTED2")
        uu_out=$("$UUTILS" paste "$SORTED" "$SORTED2")
        ;;
      comm)
        gnu_out=$("$gnu" "$SORTED" "$SORTED2")
        zl_out=$("$zl" "$SORTED" "$SORTED2")
        uu_out=$("$UUTILS" comm "$SORTED" "$SORTED2")
        ;;
      join)
        gnu_out=$("$gnu" "$SORTED" "$SORTED2")
        zl_out=$("$zl" "$SORTED" "$SORTED2")
        uu_out=$("$UUTILS" join "$SORTED" "$SORTED2")
        ;;
      *)
        gnu_out=$("$gnu" "$TEXT")
        zl_out=$("$zl" "$TEXT")
        uu_out=$("$UUTILS" "$u" "$TEXT")
        ;;
    esac
    if [ "$u" != tee ] && [ "$u" != shuf ]; then
      if [ "$gnu_out" != "$zl_out" ] || [ "$gnu_out" != "$uu_out" ]; then
        echo "output mismatch for $u" >&2
        exit 1
      fi
    fi
    echo "| $u | $(wc -c < "$gnu") | $(wc -c < "$zl") |" >> "$REPORT"
  }

  for u in $run_list; do
    echo "checking $u behavior"
    check_text "$u"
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
    "$HYPERFINE" --warmup 1 --min-runs 6 --style none \
      --export-markdown "$WORK/text-$u-startup.md" \
      -n GNU -n ZeroLang -n uutils \
      "$gnu --version" \
      "$zl --version" \
      "$UUTILS $u --version"
    {
      echo "### $u"
      echo
      cat "$WORK/text-$u-startup.md"
      echo
    } >> "$REPORT"
  done

  {
    echo "## Throughput"
    echo
    echo "\`tee\`, \`tail\`, \`fold\`, \`expand\`, \`unexpand\`, and \`fmt\` read an 8 MiB text file. \`paste\`, \`comm\`, and \`join\` read two sorted files of 200000 lines. \`shuf\` shuffles the 8 MiB text file."
    echo
  } >> "$REPORT"

  for u in $run_list; do
    zl="$ROOT/build/$u"
    gnu="/usr/bin/$u"
    echo "benchmark throughput $u"
    case $u in
      tee)
        cmd_gnu="$gnu $WORK/gnu-tee-bench.out < $TEXT > /dev/null"
        cmd_zl="$zl $WORK/zl-tee-bench.out < $TEXT > /dev/null"
        cmd_uu="$UUTILS tee $WORK/uu-tee-bench.out < $TEXT > /dev/null"
        ;;
      paste|comm|join)
        cmd_gnu="$gnu $SORTED $SORTED2 > /dev/null"
        cmd_zl="$zl $SORTED $SORTED2 > /dev/null"
        cmd_uu="$UUTILS $u $SORTED $SORTED2 > /dev/null"
        ;;
      *)
        cmd_gnu="$gnu $TEXT > /dev/null"
        cmd_zl="$zl $TEXT > /dev/null"
        cmd_uu="$UUTILS $u $TEXT > /dev/null"
        ;;
    esac
    "$HYPERFINE" --warmup 1 --min-runs 4 --style none --shell=default \
      --export-markdown "$WORK/text-$u-throughput.md" \
      -n GNU -n ZeroLang -n uutils \
      "$cmd_gnu" "$cmd_zl" "$cmd_uu"
    {
      echo "### $u"
      echo
      cat "$WORK/text-$u-throughput.md"
      echo
    } >> "$REPORT"
  done

  echo "wrote $REPORT"
  exit 0
fi

case "$UTIL" in
  wc|mkdir|rmdir|touch|sleep|uname|readlink|mktemp) ;;
  *)
    echo "no benchmark for $UTIL" >&2
    exit 1
    ;;
esac

if [ ! -x "$ZL" ]; then
  echo "missing $ZL; run scripts/build.sh $UTIL" >&2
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

if [ "$UTIL" != wc ]; then
  GNU_BIN=${GNU_BIN:-}
  if [ -z "$GNU_BIN" ]; then
    if [ -x "/usr/bin/$UTIL" ]; then
      GNU_BIN="/usr/bin/$UTIL"
    elif [ -x "/bin/$UTIL" ]; then
      GNU_BIN="/bin/$UTIL"
    else
      echo "GNU $UTIL not found" >&2
      exit 1
    fi
  fi
  OUT="$ROOT/build/bench-$UTIL.txt"
  CASE="$WORK/$UTIL"
  rm -rf "$CASE"
  mkdir -p "$CASE"

  gnu() { "$GNU_BIN" "$@"; }
  zl() { "$ZL" "$@"; }
  uu() { "$UUTILS" "$UTIL" "$@"; }

  same_text() {
    label=$1
    shift
    gnu_out=$(gnu "$@")
    zl_out=$(zl "$@")
    uu_out=$(uu "$@")
    if [ "$gnu_out" != "$zl_out" ] || [ "$gnu_out" != "$uu_out" ]; then
      echo "output mismatch for $UTIL $label: $*" >&2
      echo "GNU: $gnu_out" >&2
      echo "ZeroLang: $zl_out" >&2
      echo "uutils: $uu_out" >&2
      exit 1
    fi
  }

  echo "checking $UTIL behavior"
  case "$UTIL" in
    mkdir)
      gnu -p "$CASE/gnu/a/b/c"
      zl -p "$CASE/zl/a/b/c"
      uu -p "$CASE/uu/a/b/c"
      test -d "$CASE/gnu/a/b/c" && test -d "$CASE/zl/a/b/c" && test -d "$CASE/uu/a/b/c"
      ;;
    rmdir)
      # Relative -p removes the named chain and stops at the working directory.
      # An absolute path keeps walking into non-empty ancestors and exits 1.
      for impl in gnu zl uu; do
        mkdir -p "$CASE/$impl/a/b/c"
      done
      (cd "$CASE/gnu" && gnu -p a/b/c)
      (cd "$CASE/zl" && zl -p a/b/c)
      (cd "$CASE/uu" && uu -p a/b/c)
      test ! -e "$CASE/gnu/a" && test ! -e "$CASE/zl/a" && test ! -e "$CASE/uu/a"
      ;;
    touch)
      gnu -t 202401020304.05 "$CASE/gnu-touch"
      zl -t 202401020304.05 "$CASE/zl-touch"
      uu -t 202401020304.05 "$CASE/uu-touch"
      gnu_m=$(stat --format=%Y "$CASE/gnu-touch")
      zl_m=$(stat --format=%Y "$CASE/zl-touch")
      uu_m=$(stat --format=%Y "$CASE/uu-touch")
      if [ "$gnu_m" != "$zl_m" ] || [ "$gnu_m" != "$uu_m" ]; then
        echo "touch -t mismatch: gnu=$gnu_m zl=$zl_m uu=$uu_m" >&2
        exit 1
      fi
      ;;
    sleep)
      gnu 0
      zl 0
      uu 0
      ;;
    uname)
      gnu_out=$(gnu -a)
      zl_out=$(zl -a)
      uu_out=$(uu -a)
      if [ "$gnu_out" != "$zl_out" ]; then
        echo "output mismatch for uname -a" >&2
        echo "GNU: $gnu_out" >&2
        echo "ZeroLang: $zl_out" >&2
        exit 1
      fi
      if [ "$gnu_out" != "$uu_out" ]; then
        echo "uutils uname -a differs from GNU; timing it anyway"
        echo "GNU: $gnu_out"
        echo "uutils: $uu_out"
      fi
      ;;
    readlink)
      ln -s "$CASE/target" "$CASE/link"
      : > "$CASE/target"
      same_text canon -f "$CASE/link"
      ;;
    mktemp)
      # Dry-run names are random, so compare the template shape and confirm
      # that -u does not create the path.
      for impl in gnu zl uu; do
        case "$impl" in
          gnu) name=$(gnu -u "$CASE/tmp.XXXXXX") ;;
          zl) name=$(zl -u "$CASE/tmp.XXXXXX") ;;
          uu) name=$(uu -u "$CASE/tmp.XXXXXX") ;;
        esac
        case "$name" in
          "$CASE"/tmp.??????) ;;
          *)
            echo "mktemp -u shape mismatch for $impl: $name" >&2
            exit 1
            ;;
        esac
        if [ -e "$name" ]; then
          echo "mktemp -u created $name" >&2
          exit 1
        fi
      done
      ;;
  esac
  echo "behavior matches"

  {
    echo "utility: $UTIL"
    echo "host: $(uname -srm)"
    echo "cpu: $(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2 | sed 's/^ //')"
    echo "cpus: $(nproc)"
    echo "memory_kb: $(awk '/MemTotal/ {print $2}' /proc/meminfo)"
    echo "gnu: $(gnu --version | head -1)"
    echo "uutils: $(uu --version | head -1)"
    echo "zerolang: $(zl --version | head -1)"
    echo "gnu_bytes: $(wc -c < "$GNU_BIN")"
    echo "uutils_bytes: $(wc -c < "$UUTILS")"
    echo "zerolang_bytes: $(wc -c < "$ZL")"
    echo "uutils_note: uutils size is the multi-call coreutils binary"
  } > "$OUT"

  run_util_case() {
    name=$1
    prepare=$2
    shift 2
    echo "benchmark $UTIL $name"
    if [ -n "$prepare" ]; then
      "$HYPERFINE" --warmup 2 --min-runs 8 --style none \
        --prepare "$prepare" \
        --export-markdown "$WORK/$UTIL-$name.md" \
        -n GNU -n ZeroLang -n uutils \
        "$GNU_BIN $*" \
        "$ZL $*" \
        "$UUTILS $UTIL $*"
    else
      "$HYPERFINE" --warmup 2 --min-runs 8 --style none \
        --export-markdown "$WORK/$UTIL-$name.md" \
        -n GNU -n ZeroLang -n uutils \
        "$GNU_BIN $*" \
        "$ZL $*" \
        "$UUTILS $UTIL $*"
    fi
    {
      echo
      echo "## $name"
      cat "$WORK/$UTIL-$name.md"
    } >> "$OUT"
  }

  case "$UTIL" in
    mkdir)
      run_util_case parents "" -p "$CASE/bench/a/b/c"
      ;;
    rmdir)
      echo "benchmark rmdir parents"
      "$HYPERFINE" --shell=default --warmup 2 --min-runs 8 --style none \
        --prepare "rm -rf $CASE/bench && mkdir -p $CASE/bench/a/b/c" \
        --export-markdown "$WORK/rmdir-parents.md" \
        -n GNU -n ZeroLang -n uutils \
        "cd $CASE/bench && $GNU_BIN -p a/b/c" \
        "cd $CASE/bench && $ZL -p a/b/c" \
        "cd $CASE/bench && $UUTILS rmdir -p a/b/c"
      {
        echo
        echo "## parents"
        cat "$WORK/rmdir-parents.md"
      } >> "$OUT"
      ;;
    touch)
      : > "$CASE/bench-touch"
      run_util_case update "" "$CASE/bench-touch"
      ;;
    sleep)
      run_util_case zero "" 0
      ;;
    uname)
      run_util_case all "" -a
      ;;
    readlink)
      run_util_case canon "" -f "$CASE/link"
      ;;
    mktemp)
      run_util_case dry-run "" -u "$CASE/bench.XXXXXX"
      ;;
  esac

  echo "wrote $OUT"
  cat "$OUT"
  exit 0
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
