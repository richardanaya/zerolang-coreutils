# Intent: rmdir

## Purpose

Standalone Linux x86-64 `rmdir` for ZeroLang coreutils. The program is a static PIE ELF64 image authored as one instruction-framed hex file `src/x86_64/rmdir.hex` (ELF headers, read-only strings, and `rmdir_main`). It is packed with `zero pack` and checked with `zero catalog validate` and `zero verify-elf --layout standalone --require-guard-gaps`.

## Users

- Command-line callers that expect GNU coreutils `rmdir` behavior, diagnostics, and exit status
- Reviewers checking the verified ELF layout, syscall allowlist, and GNU coreutils parity tests

## Behavior and priorities

1. Remove empty directories. Support `-p`, `-v`, `--parents`, `--verbose`, `--ignore-fail-on-non-empty`, `--help`, and `--version`.
2. Match GNU coreutils diagnostics and exit status, including trailing-slash symlink handling and parent directory removal.
3. Static PIE layout: read-only `PT_LOAD` for headers and strings, a 4 KiB virtual guard gap, executable code at file offset 4096 / vaddr 8192, and a non-executable `PT_GNU_STACK`. Inline syscalls are limited to `close`, `exit_group`, `getdents64`, `newfstatat`, `openat`, `rmdir`, and `write`.

## Out of scope

- Non-Linux and non-x86-64 hosts
- Dynamic linking

## Trade-offs

Direct syscalls and fixed stack buffers keep the binary small. `--help` and `--version` text identify this ZeroLang implementation rather than copying GNU wording.
