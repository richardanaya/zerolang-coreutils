# Intent: head

## Purpose

Standalone Linux x86-64 `head` in ZeroLang (`zerolang-coreutils`). The complete static PIE ELF64 image is authored in `src/x86_64/head.hex` and verified with `zero catalog validate` and `zero verify-elf --layout standalone --require-guard-gaps`.

## Behavior

Print the first 10 lines of each input by default, matching GNU coreutils `head` behavior. Options: `-c`, `-n`, `-q`, `-v`, `-z`, `--bytes`, `--lines`, `--quiet`, `--silent`, `--verbose`, `--zero-terminated`, `--help`, `--version`. Counts accept a leading `-` to elide a tail, obsolete `-NUM` forms, and GNU multiplier suffixes. Seekable inputs are rewound so unused bytes remain unread.

## Layout

Standalone W^X static PIE with a 4 KiB virtual guard gap and non-executable stack. Syscalls: `read`, `write`, `close`, `lseek`, `mmap`, `munmap`, `openat`, `exit_group`.
