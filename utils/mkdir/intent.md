# Intent: mkdir

## Purpose

Standalone Linux x86-64 `mkdir` in ZeroLang (`zerolang-coreutils`). The program is a static PIE ELF64 image authored as one instruction-framed hex file, `src/x86_64/mkdir.hex`.

## Behavior and priorities

1. Create directories. Options are `-p`, `-m`, `-v`, `-Z`, `--parents`, `--mode`, `--verbose`, `--context`, `--help`, and `--version`.
2. Match GNU coreutils 9.4 mode adjustment, parent creation, and diagnostics used by `tests/mkdir`. Without `-m`, the final directory is created with mode 0777 and the process umask left in place, so a parent default ACL is inherited.
3. Static PIE layout with a 4 KiB guard gap. Syscalls: `write`, `mkdir`, `umask`, `newfstatat`, `exit_group`.

## Out of scope

- Non-Linux hosts
- Dynamic linking
- Applying an SELinux or SMACK context
