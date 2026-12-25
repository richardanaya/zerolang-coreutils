#!/bin/sh
# Verify a packed ZeroLang coreutil. Usage: scripts/verify.sh [util]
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
BIN="$ROOT/build/$UTIL"
PROJECT="$ROOT/utils/$UTIL"
if [ "$UTIL" = lbracket ]; then
  BIN="$ROOT/build/["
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

if [ ! -x "$BIN" ]; then
  echo "missing $BIN; run scripts/build.sh $UTIL" >&2
  exit 1
fi

cd "$ROOT"
# A hung verifier must fail the job. CI runs of this branch stopped while
# verify-elf was printing the b2sum report, and the step never returned.
timeout --kill-after=5s 30s zero catalog validate --dir "utils/$UTIL"
if [ "$UTIL" = lbracket ]; then
  timeout --kill-after=5s 30s zero verify-elf --elf "build/[" --project "utils/$UTIL" --layout standalone --require-guard-gaps --json
else
  timeout --kill-after=5s 30s zero verify-elf --elf "build/$UTIL" --project "utils/$UTIL" --layout standalone --require-guard-gaps --json
fi
