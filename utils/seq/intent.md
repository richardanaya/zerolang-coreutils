# Intent: seq

## Purpose

Standalone Linux x86-64 `seq` for ZeroLang coreutils. The program is a static PIE ELF64 image authored as one instruction-framed hex file `src/x86_64/seq.hex` (ELF headers, read-only strings, and `seq_main`). It is packed with `zero pack` and checked with `zero catalog validate` and `zero verify-elf --layout standalone --require-guard-gaps`.

## Users

- Command-line callers that expect GNU coreutils `seq` formatting, precision, and exit status
- Reviewers checking the verified ELF layout, syscall allowlist, and GNU coreutils parity tests

## Behavior and priorities

1. Print a sequence of numbers from FIRST through LAST by INCREMENT. Support `-f`, `--format`, `-s`, `--separator`, `-w`, `--equal-width`, `--help`, and `--version`.
2. Follow GNU coreutils precision and equal-width formatting rules across integer, decimal, scientific, and hexadecimal floating-point operands.
3. Static PIE layout: read-only `PT_LOAD` for headers and strings, a 4 KiB virtual guard gap, executable code at file offset 4096 / vaddr 8192, and a non-executable `PT_GNU_STACK`. Inline syscalls are limited to `close`, `exit_group`, `openat`, `read`, and `write`.

## Out of scope

- Non-Linux and non-x86-64 hosts
- Dynamic linking

## Trade-offs

Direct syscalls and fixed buffers keep the binary small. `--help` and `--version` text identify this ZeroLang implementation rather than copying GNU wording.
