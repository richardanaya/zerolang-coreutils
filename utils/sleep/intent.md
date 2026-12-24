# Intent: sleep

## Purpose

Standalone Linux x86-64 `sleep` for zerolang-coreutils. The program is a static PIE ELF64 image authored as hex in `src/x86_64/sleep.hex` (headers and read-only strings) and `src/x86_64/code.hex` (`sleep_main`). It is packed with `zero pack` and checked with `zero verify-elf --layout standalone --require-guard-gaps`.

## Users

- Command-line callers that expect GNU coreutils `sleep` intervals, suffixes, and exit status
- Reviewers checking the verified ELF layout and syscall allowlist

## Behavior and priorities

1. Pause for the sum of the given intervals. Each interval is a nonnegative decimal or hexadecimal number with an optional `s`, `m`, `h`, or `d` suffix. `inf` and `infinity` sleep until interrupted. `--help` and `--version` are supported.
2. Match GNU coreutils 9.4 `sleep` on `tests/misc/sleep.sh`, including fractional seconds, `0x.002p1`, invalid intervals, and a missing operand.
3. Static PIE layout: read-only `PT_LOAD` for headers and strings, a 4 KiB virtual guard gap, executable code at file offset 4096 / vaddr 8192, and a non-executable `PT_GNU_STACK`. Inline syscalls are limited to `write`, `nanosleep`, and `exit_group`.

## Out of scope

- Non-Linux and non-x86-64 hosts
- Dynamic linking

## Trade-offs

Intervals are parsed into seconds and nanoseconds. Values that overflow that range sleep until interrupted. Diagnostics use the program name `sleep`.
