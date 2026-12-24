# Intent: nl

## Purpose

Standalone Linux x86-64 `nl` for zerolang-coreutils.

## Behavior

Number lines of files or standard input. Supports `-b`, `-f`, `-h`, `-d`, `-i`, `-n`, `-p`, `-s`, `-v`, `-w`, `--help`, and `--version`. Default style matches GNU coreutils 9.4 `nl` for the official `tests/misc/nl.sh` cases.

## Layout

Standalone W^X static PIE. Syscalls: `read`, `write`, `close`, `openat`, `exit_group`.
