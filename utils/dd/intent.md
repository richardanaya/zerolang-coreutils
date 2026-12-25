# Intent: dd

## Purpose

Standalone Linux x86-64 `dd` in ZeroLang for zerolang-coreutils. The program is a static PIE ELF64 image authored as one instruction-framed hex file `src/x86_64/dd.hex` (ELF headers, read-only strings, and `dd_main`). It is packed with `zero pack` and checked with `zero catalog validate` and `zero verify-elf --layout standalone --require-guard-gaps`.

## Users

- Command-line callers that expect GNU coreutils 9.4 `dd` behavior, diagnostics, and exit status
- Reviewers checking the verified ELF layout, syscall allowlist, and GNU tests or parity checks

## Behavior and priorities

1. Copy a file, converting and formatting according to the operands. Supports if, of, ibs, obs, bs, cbs, skip/iseek, seek/oseek, count, conv (ascii, ebcdic, ibm, block, unblock, lcase, ucase, sparse, swab, sync, noerror, nocreat, excl, notrunc, fdatasync, fsync), iflag, oflag, and status.
2. Match GNU coreutils 9.4 on the official tests when a dedicated suite exists, including `--help`, `--version`, operand checks, and error exits.
3. Static PIE layout: read-only `PT_LOAD` for headers and strings, a 4 KiB virtual guard gap, executable code at file offset 4096 / vaddr 8192, and a non-executable `PT_GNU_STACK`. Inline syscalls are limited to `clock_gettime`, `close`, `exit_group`, `fcntl`, `fdatasync`, `fstat`, `fsync`, `ftruncate`, `lseek`, `mmap`, `openat`, `read`, `rt_sigprocmask`, `write`.

## Out of scope

- Non-Linux and non-x86-64 hosts
- Dynamic linking
- Locale-specific quoting beyond the C locale used by the GNU tests

## Trade-offs

Direct syscalls and fixed buffers keep the binary small. Diagnostics use the last component of `argv[0]`. `--help` and `--version` text identify this implementation rather than copying the GNU wording.
