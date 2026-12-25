# Intent: timeout

## Purpose

Standalone Linux x86-64 `timeout` in ZeroLang (`zerolang-coreutils`). The program is a static PIE ELF64 image authored as one instruction-framed hex file `src/x86_64/timeout.hex` (ELF headers, read-only strings, and `timeout_main`). It is packed with `zero pack` and checked with `zero catalog validate` and `zero verify-elf --layout standalone --require-guard-gaps`.

## Users

- Command-line callers that expect GNU coreutils 9.4 `timeout` behavior, diagnostics, and exit status
- Reviewers checking the verified ELF layout, syscall allowlist, and GNU tests or parity checks

## Behavior and priorities

1. Run a command and stop it after a duration, with `-k`, `-s`, `--preserve-status`, and `--verbose`.
2. Match GNU coreutils 9.4 on the official tests when a dedicated suite exists, including `--help`, `--version`, operand checks, and error exits.
3. Static PIE layout: read-only `PT_LOAD` for headers and strings, a 4 KiB virtual guard gap, executable code at file offset 4096 / vaddr 8192, and a non-executable `PT_GNU_STACK`. Inline syscalls are limited to `clock_gettime`, `execve`, `exit_group`, `fork`, `kill`, `nanosleep`, `wait4`, `write`.

The timer polls `wait4` and `clock_gettime` so a blocked SIGALRM cannot hide the deadline. `setpgid` is not in the verifier syscall table, so the command stays in the caller's process group.

## Out of scope

- Non-Linux and non-x86-64 hosts
- Dynamic linking
- Locale-specific quoting beyond the C locale used by the GNU tests

## Trade-offs

Direct syscalls and fixed buffers keep the binary small. Diagnostics use the last component of `argv[0]`. `--help` and `--version` text identify this implementation rather than copying the GNU wording.
