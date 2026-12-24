# Intent: rmdir

## Purpose

Standalone Linux x86-64 `rmdir` for zerolang-coreutils. The program is a static PIE ELF64 image authored as one instruction-framed hex file, `src/x86_64/rmdir.hex`.

## Behavior and priorities

1. Remove empty directories. Options are `-p`, `-v`, `--parents`, `--verbose`, `--ignore-fail-on-non-empty`, `--help`, and `--version`.
2. Match GNU coreutils 9.4 diagnostics used by `tests/rmdir`, including trailing-slash symlink errors and parent removal.
3. Static PIE layout with a 4 KiB guard gap. Syscalls: `write`, `rmdir`, `newfstatat`, `openat`, `getdents64`, `close`, `exit_group`.

## Out of scope

- Non-Linux hosts
- Dynamic linking
