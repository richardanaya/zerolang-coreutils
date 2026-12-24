#!/bin/sh
# Run GNU coreutils 9.4 tests against a ZeroLang binary.
# Usage: scripts/test-gnu.sh [util]
# With no util, runs wc so the original MVP target stays the same.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
UTIL=${1:-wc}
BIN="$ROOT/build/$UTIL"
VERSION=9.4
TARBALL="coreutils-$VERSION.tar.xz"
URL="https://ftp.gnu.org/gnu/coreutils/$TARBALL"
DEPS="$ROOT/.deps"
SRC="$DEPS/coreutils-$VERSION"
SUITE="$DEPS/gnu-suite-$UTIL"

if [ ! -x "$BIN" ]; then
  echo "missing $BIN; run scripts/build.sh $UTIL" >&2
  exit 1
fi

case "$UTIL" in
  wc|mkdir|rmdir|touch|sleep|uname|readlink|mktemp) ;;
  *)
    echo "no GNU test list for $UTIL" >&2
    exit 1
    ;;
esac

mkdir -p "$DEPS"
if [ ! -f "$SRC/tests/init.sh" ]; then
  if [ ! -f "$DEPS/$TARBALL" ]; then
    curl -fsSL "$URL" -o "$DEPS/$TARBALL"
  fi
  tar -xJf "$DEPS/$TARBALL" -C "$DEPS"
fi

# uname has no dedicated GNU coreutils 9.4 test. tests/misc/arch.sh checks
# the arch program, which this batch does not implement.
if [ "$UTIL" = uname ]; then
  echo "GNU coreutils $VERSION uname tests"
  echo "source: $URL"
  echo "no dedicated uname tests in GNU coreutils $VERSION"
  echo "pass=0 fail=0 skip=0"
  exit 0
fi

rm -rf "$SUITE"
mkdir -p "$SUITE/src" "$SUITE/tests"
cp "$SRC/tests/init.sh" "$SRC/tests/Coreutils.pm" "$SRC/tests/CuSkip.pm" "$SUITE/tests/"
cp "$SRC/init.cfg" "$SUITE/init.cfg"
cp "$BIN" "$SUITE/src/$UTIL"
chmod +x "$SUITE/src/$UTIL"

# Dummy config lets SELinux checks run far enough to skip, and lets
# touch -h tests see HAVE_UTIMENSAT.
printf '%s\n' '#define HAVE_UTIMENSAT 1' > "$SUITE/config.h"

link_helper() {
  helper=$1
  srcbin=$(command -v "$helper" || true)
  if [ -z "$srcbin" ]; then
    echo "missing helper $helper" >&2
    exit 1
  fi
  ln -sf "$srcbin" "$SUITE/src/$helper"
}

built_programs="$UTIL"

case "$UTIL" in
  wc)
    testdir=tests/wc
    tests="wc.pl wc-files0-from.pl wc-files0.sh wc-nbsp.sh wc-parallel.sh wc-proc.sh wc-total.sh"
    link_helper printf
    built_programs="wc printf getlimits truncate"
    ;;
  mkdir)
    testdir=tests/mkdir
    tests="p-1.sh p-2.sh p-3.sh p-acl.sh p-slashdot.sh p-thru-slink.sh p-v.sh parents.sh perm.sh restorecon.sh selinux.sh smack-no-root.sh smack-root.sh special-1.sh t-slash.sh writable-under-readonly.sh"
    link_helper mkfifo
    link_helper mknod
    built_programs="mkdir mkfifo mknod"
    ;;
  rmdir)
    testdir=tests/rmdir
    tests="fail-perm.sh ignore.sh symlink-errors.sh t-slash.sh"
    ;;
  touch)
    testdir=tests/touch
    tests="60-seconds.sh dangling-symlink.sh dir-1.sh empty-file.sh fail-diag.sh fifo.sh no-create-missing.sh no-dereference.sh no-rights.sh not-owner.sh now-owned-by-other.sh obsolescent.sh read-only.sh relative.sh trailing-slash.sh"
    link_helper test
    built_programs="touch test"
    ;;
  sleep)
    testdir=tests/misc
    tests="sleep.sh"
    link_helper printf
    built_programs="sleep printf getlimits"
    ;;
  readlink)
    testdir=tests/readlink
    tests="can-e.sh can-f.sh can-m.sh multi.sh readlink-fp-loop.sh readlink-root.sh rl-1.sh"
    # A real pwd binary. A symlink to a shell builtin wrapper can loop.
    ln -sf /bin/pwd "$SUITE/src/pwd"
    built_programs="readlink pwd"
    ;;
  mktemp)
    testdir=tests/misc
    tests="mktemp.pl"
    ;;
esac

mkdir -p "$SUITE/$testdir"
for name in $tests; do
  cp "$SRC/$testdir/$name" "$SUITE/$testdir/$name"
done

if [ "$UTIL" = wc ] || [ "$UTIL" = sleep ]; then
  cat > "$SUITE/src/getlimits" << 'EOF'
#!/bin/sh
echo 'UINTMAX_MAX=18446744073709551615'
echo 'SIZE_MAX=18446744073709551615'
echo 'INT_MAX=2147483647'
echo 'UINT_MAX=4294967295'
echo 'LDBL_MAX=1.189731495357231765021e+4932'
EOF
  chmod +x "$SUITE/src/getlimits"
fi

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
    VERSION="$VERSION"
    PATH="$SUITE/src:$PATH"
    LC_ALL=C
    CONFIG_HEADER="$SUITE/config.h"
    # POSIXLY_CORRECT stops mktemp option parsing after the first operand.
    # Tests that need it set it themselves.
    unset POSIXLY_CORRECT
    export srcdir built_programs VERSION PATH LC_ALL CONFIG_HEADER
    if [ "${name%.pl}" != "$name" ]; then
      perl -w -I "$SUITE/tests" -MCuSkip -MCoreutils "$SUITE/$testdir/$name"
    else
      bash "$SUITE/$testdir/$name"
    fi
  ) >"$log" 2>&1
  status=$?
  set -e
  if [ "$status" -eq 0 ]; then
    pass=$((pass + 1))
    echo "PASS $name"
  elif [ "$status" -eq 77 ]; then
    skip=$((skip + 1))
    reason=$(sed -n 's/.*skipped test: //p' "$log" | tail -1)
    if [ -n "$reason" ]; then
      echo "SKIP $name ($reason)"
    else
      echo "SKIP $name"
    fi
  else
    fail=$((fail + 1))
    echo "FAIL $name (exit $status)"
    sed -n '1,40p' "$log"
  fi
}

echo "GNU coreutils $VERSION $UTIL tests"
echo "source: $URL"
for name in $tests; do
  run_test "$name"
done

echo "pass=$pass fail=$fail skip=$skip"
if [ "$fail" -ne 0 ]; then
  exit 1
fi
