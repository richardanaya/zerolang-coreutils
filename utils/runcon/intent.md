# Intent: runcon

## Purpose

Standalone Linux x86-64 `runcon` for ZeroLang coreutils. The program is a static PIE ELF64 image authored as one instruction-framed hex file `src/x86_64/runcon.hex` (ELF headers, read-only strings, and `runcon_main`). It is packed with `zero pack` and checked with `zero catalog validate` and `zero verify-elf --layout standalone --require-guard-gaps`.

## Users

- Command-line callers that expect GNU coreutils `runcon` behavior, diagnostics, and exit status
- Reviewers checking the verified ELF layout, syscall allowlist, and GNU coreutils parity tests

## Behavior and priorities

1. Parse context options (`-c`, `-t`, `-u`, `-r`, `-l`, `--help`, `--version`), detect non-SELinux kernels, reject invalid options with exit status 125, and run the requested command under the target SELinux context when SELinux is active.
2. Match GNU coreutils on option validation, `--help`, `--version`, operand checks, and error exits.
3. Static PIE layout: read-only `PT_LOAD` for headers and strings, a 4 KiB virtual guard gap, executable code at file offset 4096 / vaddr 8192, and a non-executable `PT_GNU_STACK`. Inline syscalls are limited to `close`, `execve`, `exit_group`, `openat`, `read`, and `write`.

## SELinux interface

SELinux context inspection and transitions use `/proc/self/attr` interfaces via `openat`, `read`, `write`, `close`, and `execve` within the ZeroLang syscall allowlist. On a kernel whose current context contains no `:`, `runcon` reports that it may be used only on a SELinux kernel and exits 125.

## Out of scope

- Non-Linux and non-x86-64 hosts
- Dynamic linking
- Locale-specific quoting beyond the C locale

## Trade-offs

Direct syscalls and fixed buffers keep the binary small. Diagnostics use the last component of `argv[0]`. `--help` and `--version` text identify this ZeroLang implementation rather than copying GNU wording.
