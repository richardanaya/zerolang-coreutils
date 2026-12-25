# Intent: cksum

## Purpose

Standalone Linux x86-64 `cksum` in ZeroLang for zerolang-coreutils. The program is a static PIE ELF64 image authored as one instruction-framed hex file, `src/x86_64/cksum.hex`. It is packed with `zero pack` and checked with `zero catalog validate` and `zero verify-elf --layout standalone --require-guard-gaps`.

## Users

- Command-line callers that expect GNU coreutils 9.4 `cksum` checksum, encoding, diagnostic, and exit-status behavior
- Reviewers checking the verified ELF layout, syscall allowlist, and the GNU coreutils 9.4 tests

## Behavior and priorities

1. Compute CRC, BSD, SYSV, and digest checksums selected by `--algorithm`, including `--check`, `--raw`, and `--base64`.
2. Default CRC output is `checksum bytecount name`. Digest algorithms default to the tagged format.
3. Match GNU coreutils 9.4 output for the official cksum tests.

Static PIE layout: read-only `PT_LOAD` for headers and strings, a 4 KiB virtual guard gap, executable code at file offset 4096 / vaddr 8192, and a non-executable `PT_GNU_STACK`. Inline syscalls are limited to `read`, `write`, `close`, `openat`, and `exit_group`.

## Out of scope

- Non-Linux and non-x86-64 hosts
- Dynamic linking
- `--help` and `--version` text is implementation-specific

## Trade-offs

Direct syscalls and fixed buffers keep the binary small. Hash constants are built in the stack frame. Diagnostics use the program name from `argv[0]`.
