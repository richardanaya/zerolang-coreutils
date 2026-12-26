# Intent: base32

## Purpose

Standalone Linux x86-64 `base32` in ZeroLang for zerolang-coreutils.

## Behavior

Encode or decode standard input or one FILE using the RFC 4648 5-bit alphabet. Options: `-d`, `-i`, `-w`, `--decode`, `--ignore-garbage`, `--wrap`, `--help`, `--version`. Default wrap is 76. Decode ignores newlines. Diagnostics follow GNU coreutils 9.4.

## Layout

Standalone W^X static PIE. Syscalls: `close`, `exit_group`, `openat`, `read`, `write`.
