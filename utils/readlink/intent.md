# Intent: readlink

## Purpose

Standalone Linux x86-64 `readlink` for zerolang-coreutils. The program is a static PIE ELF64 image authored as hex in `src/x86_64/readlink.hex` and `src/x86_64/code.hex`.

## Behavior and priorities

1. Print symbolic-link targets, or canonical names with `-f`, `-e`, and `-m`. Also support `-n`, `-z`, `-v`, `-q`, `--help`, and `--version`.
2. Match GNU coreutils 9.4 canonicalize results used by `tests/readlink`.
3. Static PIE layout with a 4 KiB guard gap. Syscalls: `write`, `readlink`, `getcwd`, `newfstatat`, `exit_group`.

## Out of scope

- Non-Linux hosts
- Dynamic linking
