# Intent: cp

## Purpose

Standalone Linux x86-64 `cp` for zerolang-coreutils. The program is a static PIE ELF64 image authored as one instruction-framed hex file `src/x86_64/cp.hex` (ELF headers, read-only strings, and `cp_main`). It is packed with `zero pack` and checked with `zero catalog validate` and `zero verify-elf --layout standalone --require-guard-gaps`.

## Users

- Command-line callers that expect GNU coreutils 9.4 `cp` behavior, diagnostics, and exit status
- Reviewers checking the verified ELF layout, syscall allowlist, and GNU tests or parity checks

## Behavior and priorities

1. Copy files and directories. Options include `-a`, `-r`, `-d`, `-f`, `-i`, `-n`, `-p`, `-l`, `-s`, `-b`, `-t`, `-T`, `--parents`, `--help`, and `--version`.
2. Match GNU coreutils 9.4 on the official tests when a dedicated suite exists, including `--help`, `--version`, operand checks, and error exits.
3. Static PIE layout: read-only `PT_LOAD` for headers and strings, a 4 KiB virtual guard gap, executable code at file offset 4096 / vaddr 8192, and a non-executable `PT_GNU_STACK`. Inline syscalls are limited to `chmod`, `close`, `exit_group`, `fchmod`, `getdents64`, `linkat`, `mkdir`, `newfstatat`, `openat`, `read`, `readlink`, `rename`, `symlink`, `umask`, `unlinkat`, `utimensat`, `write`.

4. File contents are copied with `read` and `write`. The ZeroLang 0.17.0 verifier has no `chown` family syscall, so ownership is left as created. The verifier also has no `mknod` or `mknodat`, so a FIFO or device node cannot be recreated; that copy fails with a diagnostic. Cross-device moves copy and then remove the source. Hard links among copied files are preserved with `linkat`.

## Out of scope

- Non-Linux and non-x86-64 hosts
- Dynamic linking
- Locale-specific quoting beyond the C locale used by the GNU tests

## Trade-offs

Direct syscalls and fixed buffers keep the binary small. Diagnostics use the last component of `argv[0]`. `--help` and `--version` text identify this implementation rather than copying the GNU wording.
