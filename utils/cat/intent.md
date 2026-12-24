# Intent: cat

## Purpose

Standalone Linux x86-64 `cat` for zerolang-coreutils. The program is a static PIE ELF64 image authored as hex in `src/x86_64/cat.hex` (headers and read-only strings) and `src/x86_64/code.hex`. It is packed with `zero pack` and checked with `zero verify-elf --layout standalone --require-guard-gaps`.

## Behavior

Concatenate files or standard input to standard output. Options: `-A`, `-b`, `-e`, `-E`, `-n`, `-s`, `-t`, `-T`, `-u`, `-v`, `--help`, `--version`. Processed output is written as soon as each input chunk is transformed. Copying a file onto itself is rejected. Diagnostics and exit status follow GNU coreutils 9.4 `cat`.

## Layout

Read-only `PT_LOAD` for headers and strings, 4 KiB guard gap, executable code at file offset 4096 / vaddr 8192, non-executable stack. Syscalls: `read`, `write`, `close`, `fstat`, `openat`, `exit_group`.
