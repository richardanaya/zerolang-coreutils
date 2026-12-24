# Intent: wc

## Purpose

Standalone Linux x86-64 `wc` for the zerolang-coreutils MVP. The program is a static PIE ELF64 image authored as one instruction-framed hex file `src/x86_64/wc.hex` (ELF headers, read-only strings, and `wc_main`). It is packed with `zero pack` and checked with `zero catalog validate` and `zero verify-elf --layout standalone --require-guard-gaps`.

## Users

- Command-line callers that expect GNU coreutils `wc` counts, spacing, diagnostics, and exit status
- Reviewers checking the verified ELF layout, syscall allowlist, and the GNU coreutils 9.4 `wc` tests

## Behavior and priorities

1. Count lines, words, characters, bytes, and maximum line length for file operands, `-`, and standard input. Default output is lines, words, and bytes. Supported options are `-c`, `-m`, `-l`, `-w`, `-L`, `--bytes`, `--chars`, `--lines`, `--words`, `--max-line-length`, `--files0-from`, `--total`, `--help`, and `--version`.
2. Match GNU coreutils 9.4 `wc` on the official tests under `tests/wc`: column width, `total` lines, files0 name lists, quoting of unusual names, UTF-8 word separators used by those tests, and the `-c` fast path that seeks regular files and still advances the file offset.
3. Static PIE layout: read-only `PT_LOAD` for headers and strings, a 4 KiB virtual guard gap, executable code at file offset 4096 / vaddr 8192, and a non-executable `PT_GNU_STACK`. Inline syscalls are limited to `read`, `write`, `close`, `fstat`, `lseek`, `openat`, and `exit_group`.
4. Line counting uses an SSE2 scan. Other counts use a scalar scan over a 256 KiB read buffer.

## Out of scope

- Non-Linux and non-x86-64 hosts
- Dynamic linking
- Locales that are not installed on the test host

## Trade-offs

Direct syscalls and fixed buffers keep the binary small. Diagnostics use the program name from `argv[0]`. `--help` and `--version` text identify this implementation rather than copying the GNU wording.
