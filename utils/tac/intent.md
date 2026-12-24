# Intent: tac

## Purpose

Standalone Linux x86-64 `tac` for zerolang-coreutils.

## Behavior

Write each file last record first. Options: `-b`, `-r`, `-s`, `--before`, `--regex`, `--separator`, `--help`, `--version`. Regex mode supports literals, `.`, and `+`, which covers the GNU coreutils 9.4 `tac` tests.

## Layout

Standalone W^X static PIE. Syscalls: `read`, `write`, `close`, `mmap`, `munmap`, `openat`, `exit_group`.
