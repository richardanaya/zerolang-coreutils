#!/bin/sh
# Verify a packed ZeroLang coreutil. Usage: scripts/verify.sh [util]
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
UTIL=${1:-wc}
if [ "$UTIL" = all ]; then
  for util in wc true false yes echo basename dirname printenv pwd sync whoami nproc unlink link mkdir rmdir touch sleep uname readlink mktemp tee tail fold expand unexpand paste comm join fmt shuf; do
    "$0" "$util"
  done
  exit 0
fi
BIN="$ROOT/build/$UTIL"
PROJECT="$ROOT/utils/$UTIL"

if ! command -v zero >/dev/null 2>&1; then
  if [ -x "$HOME/.zerolang/bin/zero" ]; then
    PATH="$HOME/.zerolang/bin:$PATH"
    export PATH
  else
    echo "zero is not installed; run scripts/install-zero.sh" >&2
    exit 1
  fi
fi

if [ ! -x "$BIN" ]; then
  echo "missing $BIN; run scripts/build.sh $UTIL" >&2
  exit 1
fi

cd "$ROOT"
zero catalog validate --dir "utils/$UTIL"
zero verify-elf --elf "build/$UTIL" --project "utils/$UTIL" --layout standalone --require-guard-gaps --json
