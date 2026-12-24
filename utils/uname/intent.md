# Intent: uname

## Purpose

Standalone Linux x86-64 `uname` for zerolang-coreutils. The program is a static PIE ELF64 image authored as hex in `src/x86_64/uname.hex` (headers and read-only strings) and `src/x86_64/code.hex` (`uname_main`). It is packed with `zero pack` and checked with `zero verify-elf --layout standalone --require-guard-gaps`.

## Users

- Command-line callers that expect GNU coreutils `uname` field selection, spacing, and exit status
- Reviewers checking the verified ELF layout and syscall allowlist

## Behavior and priorities

1. Print system information from the `uname` syscall. With no option, print the kernel name. Supported options are `-a`, `-s`, `-n`, `-r`, `-v`, `-m`, `-p`, `-i`, `-o`, the corresponding long options, `--help`, and `--version`.
2. Match GNU coreutils 9.4 `uname` field order and spacing. On this Linux host, `-p` and `-i` print the machine hardware name, matching the system GNU `uname -a` output used by the benchmarks.
3. Static PIE layout: read-only `PT_LOAD` for headers and strings, a 4 KiB virtual guard gap, executable code at file offset 4096 / vaddr 8192, and a non-executable `PT_GNU_STACK`. Inline syscalls are limited to `write`, `uname`, and `exit_group`.

## Out of scope

- Non-Linux and non-x86-64 hosts
- Dynamic linking
- `UNAME_*` environment overrides

## Trade-offs

Direct syscalls keep the binary small. Diagnostics use the program name `uname`. `--help` and `--version` text identify this implementation rather than copying the GNU wording.
