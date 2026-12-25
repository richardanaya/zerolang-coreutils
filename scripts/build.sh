#!/bin/sh
# Pack one ZeroLang coreutil. Usage: scripts/build.sh [util]
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
UTIL=${1:-wc}
if [ "$UTIL" = "[" ]; then
  UTIL=lbracket
fi
if [ "$UTIL" = all ]; then
  for util in wc true false yes echo basename dirname printenv pwd sync whoami nproc unlink link mkdir rmdir touch sleep uname readlink mktemp cat head tac tr cut uniq nl seq base64 base32 arch hostid tty logname id groups users uptime realpath pathchk cksum sum md5sum sha1sum sha224sum sha256sum sha384sum sha512sum b2sum basenc env nice nohup timeout truncate ln mkfifo mknod split od tee tail fold expand unexpand paste comm join fmt shuf du df chmod chown chgrp chroot stdbuf chcon runcon ls dir vdir cp mv rm install stat shred test lbracket expr printf factor numfmt tsort dircolors csplit date dd kill pinky pr ptx sort stty who; do
    "$0" "$util"
  done
  exit 0
fi
SRC="$ROOT/utils/$UTIL/src/x86_64/$UTIL.hex"
OUTDIR="$ROOT/build"
OUT="$OUTDIR/$UTIL"
PACK_OUT="build/$UTIL"
if [ "$UTIL" = lbracket ]; then
  OUT="$OUTDIR/["
  PACK_OUT="build/["
fi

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
timeout --kill-after=5s 30s zero pack --file "utils/$UTIL/src/x86_64/$UTIL.hex" --out "$PACK_OUT" --executable
echo "built $OUT"
