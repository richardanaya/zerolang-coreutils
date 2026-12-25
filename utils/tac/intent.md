# Intent: tac

## Purpose

Standalone Linux x86-64 `tac` in ZeroLang (`zerolang-coreutils`). The complete static PIE ELF64 image is authored in `src/x86_64/tac.hex` and verified with `zero catalog validate` and `zero verify-elf --layout standalone --require-guard-gaps`.

## Behavior

Write each file last record first. Options: `-b`, `-r`, `-s`, `--before`, `--regex`, `--separator`, `--help`, `--version`. Regex mode supports literals, `.`, and `+`, which covers the GNU coreutils 9.4 `tac` tests.

## Layout

Standalone W^X static PIE with a 4 KiB virtual guard gap and non-executable stack. Syscalls: `read`, `write`, `close`, `mmap`, `munmap`, `openat`, `exit_group`.
