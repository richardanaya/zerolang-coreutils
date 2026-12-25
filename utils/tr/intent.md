# Intent: tr

## Purpose

Standalone Linux x86-64 `tr` in ZeroLang (`zerolang-coreutils`). The complete static PIE ELF64 image is authored in `src/x86_64/tr.hex` and verified with `zero catalog validate` and `zero verify-elf --layout standalone --require-guard-gaps`.

## Behavior

Translate, squeeze, and delete bytes from standard input. Options: `-c`, `-C`, `-d`, `-s`, `-t`, `--help`, `--version`. Set syntax follows GNU coreutils 9.4 in the C locale: ranges, classes, equivalence classes, repeats, and backslash escapes.

## Layout

Standalone W^X static PIE with a 4 KiB virtual guard gap and non-executable stack. Syscalls: `read`, `write`, `exit_group`.
