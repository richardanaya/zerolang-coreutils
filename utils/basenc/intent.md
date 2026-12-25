# Intent: basenc

## Purpose

Standalone Linux x86-64 `basenc` in ZeroLang for zerolang-coreutils. The program is a static PIE ELF64 image authored as one instruction-framed hex file, `src/x86_64/basenc.hex`. It is packed with `zero pack` and checked with `zero catalog validate` and `zero verify-elf --layout standalone --require-guard-gaps`.

## Users

- Command-line callers that expect GNU coreutils 9.4 `basenc` checksum, encoding, diagnostic, and exit-status behavior
- Reviewers checking the verified ELF layout, syscall allowlist, and the GNU coreutils 9.4 tests

## Behavior and priorities

1. Encode or decode base64, base64url, base32, base32hex, base16, base2msbf, base2lsbf, and z85.
2. Wrap encoded output at 76 columns by default, honor `--wrap`, and accept `--decode` with optional `--ignore-garbage`.
3. Match GNU coreutils 9.4 diagnostics used by `tests/misc/basenc.pl`.

Static PIE layout: read-only `PT_LOAD` for headers and strings, a 4 KiB virtual guard gap, executable code at file offset 4096 / vaddr 8192, and a non-executable `PT_GNU_STACK`. Inline syscalls are limited to `read`, `write`, `close`, `openat`, and `exit_group`.

## Out of scope

- Non-Linux and non-x86-64 hosts
- Dynamic linking
- `--help` and `--version` text is implementation-specific

## Trade-offs

Direct syscalls and fixed buffers keep the binary small. Hash constants are built in the stack frame. Diagnostics use the program name from `argv[0]`.
