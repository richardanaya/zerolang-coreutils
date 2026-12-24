# Intent: tr

## Purpose

Standalone Linux x86-64 `tr` for zerolang-coreutils. The complete ELF64 image is the instruction-framed hex file `src/x86_64/tr.hex`.

## Behavior

Translate, squeeze, and delete bytes from standard input. Options: `-c`, `-C`, `-d`, `-s`, `-t`, `--help`, `--version`. Set syntax follows GNU coreutils 9.4 in the C locale: ranges, classes, equivalence classes, repeats, and backslash escapes.

## Layout

Standalone W^X static PIE. Syscalls: `read`, `write`, `exit_group`.
