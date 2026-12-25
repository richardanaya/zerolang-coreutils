# Intent: nl

## Purpose

Standalone Linux x86-64 `nl` in ZeroLang (`zerolang-coreutils`). The static PIE ELF64 image is authored in `src/x86_64/nl.hex` and verified with `zero catalog validate` and `zero verify-elf --layout standalone --require-guard-gaps`.

## Behavior

Number lines of files or standard input. Supports `-b`, `-f`, `-h`, `-d`, `-i`, `-n`, `-p`, `-s`, `-v`, `-w`, `--help`, and `--version`. Default numbering and diagnostics match GNU coreutils `nl`.

## Layout

Standalone W^X static PIE with a 4 KiB virtual guard gap and non-executable stack. Syscalls: `read`, `write`, `close`, `openat`, `exit_group`.
