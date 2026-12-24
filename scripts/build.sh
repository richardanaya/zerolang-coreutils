#!/bin/sh
# Pack one ZeroLang coreutil. Usage: scripts/build.sh [util]
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
UTIL=${1:-wc}
if [ "$UTIL" = all ]; then
  for util in wc true false yes echo basename dirname printenv pwd sync whoami nproc unlink link mkdir rmdir touch sleep uname readlink mktemp tee tail fold expand unexpand paste comm join fmt shuf; do
    "$0" "$util"
  done
  exit 0
fi
SRC="$ROOT/utils/$UTIL/src/x86_64/$UTIL.hex"
OUTDIR="$ROOT/build"
OUT="$OUTDIR/$UTIL"

if ! command -v zero >/dev/null 2>&1; then
  if [ -x "$HOME/.zerolang/bin/zero" ]; then
    PATH="$HOME/.zerolang/bin:$PATH"
    export PATH
  else
    echo "zero is not installed; run scripts/install-zero.sh" >&2
    exit 1
  fi
fi

if [ ! -f "$SRC" ]; then
  echo "missing hex source for $UTIL" >&2
  exit 1
fi

mkdir -p "$OUTDIR"
cd "$ROOT"
zero pack --file "utils/$UTIL/src/x86_64/$UTIL.hex" --out "build/$UTIL" --executable
echo "built $OUT"
