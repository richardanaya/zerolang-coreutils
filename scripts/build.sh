#!/bin/sh
# Pack one ZeroLang coreutil. Usage: scripts/build.sh [util]
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
UTIL=${1:-wc}
SRC="$ROOT/utils/$UTIL/src/x86_64"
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

if [ ! -f "$SRC/$UTIL.hex" ] || [ ! -f "$SRC/code.hex" ]; then
  echo "missing hex sources for $UTIL" >&2
  exit 1
fi

mkdir -p "$OUTDIR"
# The ELF header and strings live in $UTIL.hex; wc_main lives in code.hex.
# Concatenation is source assembly of authored rulers, not instruction generation.
cat "$SRC/$UTIL.hex" "$SRC/code.hex" > "$OUTDIR/$UTIL.hex"
zero pack --file "$OUTDIR/$UTIL.hex" --out "$OUT" --executable
echo "built $OUT"
