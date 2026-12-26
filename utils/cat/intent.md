# Intent: cat

## Purpose

Standalone Linux x86-64 `cat` in ZeroLang for zerolang-coreutils. The complete ELF64 image is the instruction-framed hex file `src/x86_64/cat.hex`. It is packed with `zero pack --file` and checked with `zero catalog validate` and `zero verify-elf --layout standalone --require-guard-gaps`.

## Behavior

Concatenate files or standard input to standard output. Options: `-A`, `-b`, `-e`, `-E`, `-n`, `-s`, `-t`, `-T`, `-u`, `-v`, `--help`, `--version`. Plain copies use zero-copy `copy_file_range` (regular-to-regular) and `sendfile` (regular-to-any) with a lazy 256 KiB `mmap` read/write fallback. Processed output is flushed as soon as each input chunk is transformed. Copying a file onto itself is rejected. Diagnostics and exit status follow GNU coreutils 9.4 `cat`.

## Layout

Read-only `PT_LOAD` for headers and strings, 4 KiB guard gap, executable code at file offset 4096 / vaddr 8192, non-executable stack. Syscalls: `read`, `write`, `close`, `fstat`, `lseek`, `mmap`, `sendfile`, `copy_file_range`, `openat`, `exit_group`.
