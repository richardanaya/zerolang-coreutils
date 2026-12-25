# Intent: stat

## Purpose

Standalone Linux x86-64 `stat` for ZeroLang coreutils. The program is a static PIE ELF64 image authored as one instruction-framed hex file `src/x86_64/stat.hex` (ELF headers, read-only strings, and `stat_main`). It is packed with `zero pack` and checked with `zero catalog validate` and `zero verify-elf --layout standalone --require-guard-gaps`.

## Users

- Command-line callers that expect GNU coreutils 9.4 `stat` behavior, diagnostics, and exit status
- Reviewers checking the verified ELF layout, syscall allowlist, and GNU tests or parity checks

## Behavior and priorities

1. Print file or filesystem status. Options include `-c`, `--format`, `--printf`, `-f`, `-L`, `-t`, `--help`, and `--version`.
2. Match GNU coreutils 9.4 on the official tests when a dedicated suite exists, including `--help`, `--version`, operand checks, and error exits.
3. Static PIE layout: read-only `PT_LOAD` for headers and strings, a 4 KiB virtual guard gap, executable code at file offset 4096 / vaddr 8192, and a non-executable `PT_GNU_STACK`. Inline syscalls are limited to `close`, `exit_group`, `fstat`, `newfstatat`, `openat`, `read`, `readlink`, `statfs`, `statx`, `write`.

4. Default output follows the GNU coreutils 9.4 layout, including birth time from `statx` when the filesystem reports it. `%m` prints a mount-point path that begins with `/`. `%U` and `%G` print numeric ids; the default listing looks names up in `/etc/passwd` and `/etc/group`. `statfs` is used for `--file-system`.

## Out of scope

- Non-Linux and non-x86-64 hosts
- Dynamic linking
- Locale-specific quoting beyond the C locale used by the GNU tests

## Trade-offs

Direct syscalls and fixed buffers keep the binary small. Diagnostics use the last component of `argv[0]`. `--help` and `--version` text identify this implementation rather than copying the GNU wording.
