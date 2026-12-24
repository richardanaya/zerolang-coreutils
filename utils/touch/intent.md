# Intent: touch

## Purpose

Standalone Linux x86-64 `touch` for zerolang-coreutils. The program is a static PIE ELF64 image authored as one instruction-framed hex file, `src/x86_64/touch.hex`.

## Behavior and priorities

1. Create missing files and update access and modification times. Options: `-a`, `-c`, `-d`, `-f`, `-h`, `-m`, `-r`, `-t`, `--time`, `--help`, and `--version`.
2. Match GNU coreutils 9.4 on `tests/touch`, including `-t` leap seconds, `--date` forms used by those tests, `-h`, trailing slashes, and obsolescent stamps when `_POSIX2_VERSION` is older than 200112.
3. Static PIE layout with a 4 KiB guard gap. Syscalls: `write`, `openat`, `close`, `newfstatat`, `utimensat`, `clock_gettime`, `exit_group`.

## Out of scope

- The full gnulib parse-datetime grammar
- Non-Linux hosts
- Dynamic linking
