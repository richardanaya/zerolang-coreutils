# Intent: wc

## Purpose

Standalone Linux x86-64 `wc` in ZeroLang (`zerolang-coreutils`). The program is a static PIE ELF64 image authored as one instruction-framed hex file, `src/x86_64/wc.hex`. It is packed with `zero pack` and checked with `zero catalog validate` and `zero verify-elf --layout standalone --require-guard-gaps`.

## Behavior and priorities

1. Count lines, words, characters, bytes, and maximum line length for file operands, `-`, and standard input. Default output is lines, words, and bytes. Supported options: `-c`, `-m`, `-l`, `-w`, `-L`, `--bytes`, `--chars`, `--lines`, `--words`, `--max-line-length`, `--files0-from`, `--total`, `--help`, `--version`.
2. Match GNU coreutils 9.4 `wc` on all official tests under `tests/wc`: column widths, `total` lines with unsigned 64-bit saturation and overflow diagnostics, files0 lists, filename quoting, UTF-8/ISO-8859-1/KOI8-R NBSP word separators, atomic per-line output, and the `-c` fast path over regular and `/proc`/`/sys` files.
3. Static PIE layout: read-only `PT_LOAD` for headers, strings, and SIMD lookup tables, 4 KiB guard gap, executable code at file offset 4096 / vaddr 8192, non-executable `PT_GNU_STACK`.
4. Line counting uses a 64 B/iter SSE2 `pcmpeqb`+`psubb`+`psadbw` loop; word+line counting uses a 32 B/iter SSE2 whitespace-bitmask + `popcnt8` LUT loop (with ASCII fast-path active in UTF-8 locales) over a lazily `mmap`'d 256 KiB read buffer.
