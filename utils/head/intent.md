# Intent: head

## Purpose

Standalone Linux x86-64 `head` for zerolang-coreutils. The complete ELF64 image is the instruction-framed hex file `src/x86_64/head.hex`.

## Behavior

Print the first 10 lines by default. Options: `-c`, `-n`, `-q`, `-v`, `-z`, `--bytes`, `--lines`, `--quiet`, `--silent`, `--verbose`, `--zero-terminated`, `--help`, `--version`. Counts accept a leading `-` to elide a tail, obsolete `-NUM` forms, and GNU multiplier suffixes. Seekable inputs are rewound so unused bytes remain unread.

## Layout

Same standalone W^X layout as `wc`. Syscalls: `read`, `write`, `close`, `lseek`, `mmap`, `munmap`, `openat`, `exit_group`.
