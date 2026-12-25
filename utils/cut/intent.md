# Intent: cut

## Purpose

Standalone Linux x86-64 `cut` in ZeroLang for zerolang-coreutils.

## Behavior

Select bytes, characters, or fields. Options: `-b`, `-c`, `-f`, `-d`, `-s`, `-n`, `-z`, `--complement`, `--output-delimiter`, `--help`, `--version`. Empty `-d` and empty `--output-delimiter` mean NUL. Diagnostics follow GNU coreutils 9.4 for the covered cases.

## Layout

Standalone W^X static PIE. Syscalls: `read`, `write`, `close`, `openat`, `exit_group`.
