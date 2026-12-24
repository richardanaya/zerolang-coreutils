#!/bin/sh
# Install the ZeroLang toolchain if `zero` is not already on PATH.
set -eu

if command -v zero >/dev/null 2>&1; then
  zero --version
  exit 0
fi

if [ -x "$HOME/.zerolang/bin/zero" ]; then
  "$HOME/.zerolang/bin/zero" --version
  exit 0
fi

curl -fsSL https://zerolang.ai/install.sh | sh
export PATH="$HOME/.zerolang/bin:$PATH"
zero --version
