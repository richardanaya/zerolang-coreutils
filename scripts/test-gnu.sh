#!/bin/sh
# Run the GNU coreutils wc tests against the ZeroLang binary.
# Usage: scripts/test-gnu.sh [util]
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
UTIL=${1:-wc}
BIN="$ROOT/build/$UTIL"
VERSION=9.4
TARBALL="coreutils-$VERSION.tar.xz"
URL="https://ftp.gnu.org/gnu/coreutils/$TARBALL"
DEPS="$ROOT/.deps"
SRC="$DEPS/coreutils-$VERSION"
SUITE="$DEPS/gnu-wc-suite"

if [ "$UTIL" != wc ]; then
  echo "the GNU suite runner currently covers wc" >&2
  exit 1
fi

if [ ! -x "$BIN" ]; then
  echo "missing $BIN; run scripts/build.sh wc" >&2
  exit 1
fi

mkdir -p "$DEPS"
if [ ! -f "$SRC/tests/wc/wc.pl" ]; then
  if [ ! -f "$DEPS/$TARBALL" ]; then
    curl -fsSL "$URL" -o "$DEPS/$TARBALL"
  fi
  tar -xJf "$DEPS/$TARBALL" -C "$DEPS"
fi

rm -rf "$SUITE"
mkdir -p "$SUITE/tests/wc" "$SUITE/src"
cp "$SRC/tests/init.sh" "$SRC/tests/Coreutils.pm" "$SRC/tests/CuSkip.pm" "$SUITE/tests/"
cp "$SRC/init.cfg" "$SUITE/init.cfg"
cp "$SRC/tests/wc/"* "$SUITE/tests/wc/"
cp "$BIN" "$SUITE/src/wc"
chmod +x "$SUITE/src/wc"
ln -sf "$(command -v printf)" "$SUITE/src/printf"

# wc-total.sh asks getlimits for UINTMAX_MAX. The GNU binary is not required
# for the other wc tests, so this stub supplies the 64-bit limits.
cat > "$SUITE/src/getlimits" << 'EOF'
#!/bin/sh
echo 'UINTMAX_MAX=18446744073709551615'
echo 'SIZE_MAX=18446744073709551615'
echo 'INT_MAX=2147483647'
echo 'UINT_MAX=4294967295'
EOF
chmod +x "$SUITE/src/getlimits"

pass=0
fail=0
skip=0

run_test() {
  name=$1
  log="$SUITE/$name.log"
  set +e
  (
    cd "$SUITE"
    srcdir="$SUITE"
    built_programs="wc printf getlimits truncate"
    VERSION="$VERSION"
    PATH="$SUITE/src:$PATH"
    LC_ALL=C
    export srcdir built_programs VERSION PATH LC_ALL
    if [ "${name%.pl}" != "$name" ]; then
      perl -w -I "$SUITE/tests" -MCuSkip -MCoreutils "$SUITE/tests/wc/$name"
    else
      bash "$SUITE/tests/wc/$name"
    fi
  ) >"$log" 2>&1
  status=$?
  set -e
  if [ "$status" -eq 0 ]; then
    pass=$((pass + 1))
    echo "PASS $name"
  elif [ "$status" -eq 77 ]; then
    skip=$((skip + 1))
    echo "SKIP $name"
  else
    fail=$((fail + 1))
    echo "FAIL $name (exit $status)"
    sed -n '1,40p' "$log"
  fi
}

echo "GNU coreutils $VERSION wc tests"
echo "source: $URL"
for name in wc.pl wc-files0-from.pl wc-files0.sh wc-nbsp.sh wc-parallel.sh wc-proc.sh wc-total.sh; do
  run_test "$name"
done

echo "pass=$pass fail=$fail skip=$skip"
if [ "$fail" -ne 0 ]; then
  exit 1
fi
