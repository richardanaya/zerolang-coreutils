# Intent: uniq

## Purpose

Standalone Linux x86-64 `uniq` for zerolang-coreutils.

## Behavior

Filter adjacent matching lines. Options include `-c`, `-d`, `-D`, `-u`, `-i`, `-f`, `-s`, `-w`, `-z`, `--all-repeated`, and `--group`. Comparison uses byte equality, with optional ASCII case folding. Diagnostics follow GNU coreutils 9.4 for the covered options.

## Layout

Standalone W^X static PIE. Syscalls: `read`, `write`, `openat`, `exit_group`.
