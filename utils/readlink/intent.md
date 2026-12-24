# Intent: readlink

## Purpose

Standalone Linux x86-64 `readlink` for zerolang-coreutils. The program is a static PIE ELF64 image authored as one instruction-framed hex file, `src/x86_64/readlink.hex`.

## Behavior and priorities

1. Print symbolic-link targets, or canonical names with `-f`, `-e`, and `-m`. Also support `-n`, `-z`, `-v`, `-q`, `--help`, and `--version`.
2. Match GNU coreutils 9.4 canonicalize results used by `tests/readlink`.
3. Static PIE layout with a 4 KiB guard gap. Syscalls: `write`, `readlink`, `getcwd`, `newfstatat`, `exit_group`.

## Out of scope

- Non-Linux hosts
- Dynamic linking
