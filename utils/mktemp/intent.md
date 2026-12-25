# Intent: mktemp

## Purpose

Standalone Linux x86-64 `mktemp` in ZeroLang (`zerolang-coreutils`). The program is a static PIE ELF64 image authored as one instruction-framed hex file, `src/x86_64/mktemp.hex`.

## Behavior and priorities

1. Create a temporary file or directory and print its name. Options include `-d`, `-u`, `-q`, `-p`, `-t`, `--tmpdir`, `--suffix`, `--help`, and `--version`.
2. Match GNU coreutils 9.4 template rules and diagnostics used by `tests/misc/mktemp.pl`.
3. Static PIE layout with a 4 KiB guard gap. Syscalls: `write`, `open`, `close`, `mkdir`, `getrandom`, `exit_group`.

## Out of scope

- Non-Linux hosts
- Dynamic linking
