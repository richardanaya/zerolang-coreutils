# Intent: uniq

## Purpose

Standalone Linux x86-64 `uniq` in ZeroLang (`zerolang-coreutils`). The complete static PIE ELF64 image is authored in `src/x86_64/uniq.hex` and verified with `zero catalog validate` and `zero verify-elf --layout standalone --require-guard-gaps`.

## Behavior

Filter adjacent matching lines. Options include `-c`, `-d`, `-D`, `-u`, `-i`, `-f`, `-s`, `-w`, `-z`, `--all-repeated`, and `--group`. Comparison uses byte equality, with optional ASCII case folding. Diagnostics follow GNU coreutils 9.4 for the covered options.

## Layout

Standalone W^X static PIE with a 4 KiB virtual guard gap and non-executable stack. Syscalls: `read`, `write`, `openat`, `exit_group`.
