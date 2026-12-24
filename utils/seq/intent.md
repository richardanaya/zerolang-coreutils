# Intent: seq

## Purpose

Standalone Linux x86-64 `seq` for zerolang-coreutils.

## Behavior

Print a sequence of numbers. Supports `-f`, `-s`, `-w`, `--help`, and `--version`. Default formatting follows GNU coreutils 9.4 precision and equal-width rules, including decimal, scientific, and hexadecimal operands.

## Layout

Standalone W^X static PIE. Syscalls: `read`, `write`, `close`, `openat`, `exit_group`.
