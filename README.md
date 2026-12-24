# zerolang-coreutils

GNU/POSIX coreutils implemented in [ZeroLang](https://github.com/vercel-labs/zerolang): hand-authored Linux x86-64 static PIE ELF64 programs, packed with `zero pack` and checked with `zero catalog validate` and `zero verify-elf`.

The MVP is `wc`. This branch also includes `mkdir`, `rmdir`, `touch`, `sleep`, `uname`, `readlink`, and `mktemp`. Each utility is tested against the GNU coreutils 9.4 suite where that suite has tests, and benchmarked against GNU coreutils and Rust `uutils/coreutils`.

## Layout

```text
utils/<name>/
  manifest.json             zerolang-manifest-v2 seal
  intent.md                 behavior and limits
  project.json              ranges and allowed syscalls
  tests/public.json         ZeroLang project tests
  src/x86_64/<name>.hex     standalone ELF64 program
scripts/
  install-zero.sh
  build.sh
  verify.sh
  test-gnu.sh
  bench.sh
benchmarks/file-sys.md
```

More utilities can be added under `utils/<name>/` with the same files. Each utility is one instruction-framed hex file, packed directly:

```sh
zero pack --file utils/<name>/src/x86_64/<name>.hex --out build/<name> --executable
```

## Build, verify, test, benchmark

```sh
./scripts/install-zero.sh
export PATH="$HOME/.zerolang/bin:$PATH"

make build
make verify
make test
make bench
```

`make verify` runs:

```sh
zero catalog validate --dir utils/wc
zero verify-elf --elf build/wc --project utils/wc --layout standalone --require-guard-gaps --json
```

`make test` downloads GNU coreutils 9.4 and runs the upstream tests for `UTIL` (default `wc`). `scripts/test-gnu.sh` accepts any utility in this repository.

`make bench` checks behavior against GNU and uutils, then times the selected utility with hyperfine.

## Official test suite

Suite: GNU coreutils 9.4, `tests/wc` from `https://ftp.gnu.org/gnu/coreutils/coreutils-9.4.tar.xz`.

| Result | Count |
| --- | ---: |
| Pass | 7 |
| Fail | 0 |
| Skip | 0 |

Passing tests: `wc.pl`, `wc-files0-from.pl`, `wc-files0.sh`, `wc-nbsp.sh`, `wc-parallel.sh`, `wc-proc.sh`, `wc-total.sh`.

`zero catalog validate --dir utils/wc` reported `valid`. `zero verify-elf --layout standalone --require-guard-gaps` reported `verified` for the packed `build/wc` image.

## File and system utilities

GNU coreutils 9.4 tests, run with `scripts/test-gnu.sh <util>`:

| Utility | Pass | Fail | Skip | Notes |
| --- | ---: | ---: | ---: | --- |
| mkdir | 10 | 0 | 6 | Skipped by GNU: `p-acl.sh` (setfacl), `restorecon.sh` and `selinux.sh` (no SELinux), `smack-no-root.sh` and `smack-root.sh` (no SMACK), `writable-under-readonly.sh` (root) |
| rmdir | 4 | 0 | 0 | |
| touch | 14 | 0 | 1 | Skipped by GNU: `now-owned-by-other.sh` (root) |
| sleep | 1 | 0 | 0 | `tests/misc/sleep.sh` |
| uname | 0 | 0 | 0 | GNU coreutils 9.4 has no dedicated `uname` test. `tests/misc/arch.sh` tests `arch`. |
| readlink | 7 | 0 | 0 | |
| mktemp | 1 | 0 | 0 | `tests/misc/mktemp.pl` |

Every packed `build/<util>` image passed `zero catalog validate` and `zero verify-elf --layout standalone --require-guard-gaps`.

## File and system benchmarks

Measured with `scripts/bench.sh`. Full tables are in `benchmarks/file-sys.md`. ZeroLang matched GNU on each behavior check. uutils `uname -a` omitted the processor, hardware platform, and operating system fields that GNU prints.

| Workload | GNU | ZeroLang | uutils |
| --- | ---: | ---: | ---: |
| `mkdir -p a/b/c` | 575.8 ± 128.8 µs | 131.0 ± 76.3 µs | 973.6 ± 167.8 µs |
| `rmdir -p a/b/c` | 616.3 ± 159.2 µs | 265.8 ± 179.6 µs | 1228.7 ± 316.9 µs |
| `touch` existing file | 442.2 ± 128.9 µs | 116.6 ± 43.0 µs | 1017.0 ± 210.5 µs |
| `sleep 0` | 475.5 ± 71.9 µs | 166.1 ± 61.5 µs | 1050.3 ± 367.3 µs |
| `uname -a` | 483.6 ± 141.6 µs | 125.3 ± 50.3 µs | 1183.9 ± 313.2 µs |
| `readlink -f` | 493.7 ± 147.7 µs | 129.9 ± 51.4 µs | 1263.8 ± 254.7 µs |
| `mktemp -u` | 502.6 ± 110.2 µs | 117.2 ± 50.3 µs | 1056.1 ± 190.0 µs |

| Utility | GNU bytes | ZeroLang bytes |
| --- | ---: | ---: |
| mkdir | 76,296 | 7,779 |
| rmdir | 47,528 | 6,239 |
| touch | 96,776 | 11,941 |
| sleep | 35,336 | 6,189 |
| uname | 35,336 | 6,391 |
| readlink | 43,432 | 7,166 |
| mktemp | 35,336 | 7,164 |

The uutils comparison binary is the 13,681,760-byte multi-call `coreutils` release.

## Performance and binary size

Measured on this machine after `./scripts/bench.sh wc`. Each timing is the hyperfine mean. Outputs of all three programs matched before timing.

Machine:

- Linux 6.12.120+ x86_64
- Intel(R) Xeon(R) Processor, 4 CPUs
- 16387336 kB RAM

Versions:

- GNU: `wc (GNU coreutils) 9.4` (`/usr/bin/wc`)
- Rust: `wc (uutils coreutils) 0.13.0` (musl release binary, invoked as `coreutils wc`)
- ZeroLang: `wc (zerolang-coreutils) 0.1.0`

Workload files: `small.txt` is two short lines. `large.txt` is 32 MiB of newline-terminated words. `large.bin` is 32 MiB of binary bytes.

| Workload | GNU wc | ZeroLang wc | uutils wc |
| --- | ---: | ---: | ---: |
| startup, `small.txt` | 625.2 ± 165.1 µs | 160.2 ± 66.3 µs | 1250.2 ± 208.3 µs |
| `-l` on 32 MiB text | 7.1 ± 0.8 ms | 10.8 ± 1.0 ms | 7.5 ± 1.0 ms |
| `-c` on 32 MiB text | 586.7 ± 169.7 µs | 153.8 ± 53.0 µs | 1259.6 ± 232.3 µs |
| `-w` on 32 MiB text | 397.9 ± 18.0 ms | 87.5 ± 11.4 ms | 54.6 ± 3.4 ms |
| default `-lwc` on 32 MiB text | 414.6 ± 48.1 ms | 89.4 ± 8.3 ms | 90.1 ± 16.8 ms |
| `-c` on 32 MiB binary | 561.8 ± 142.9 µs | 147.7 ± 53.4 µs | 1153.0 ± 186.9 µs |

| Binary | Size |
| --- | ---: |
| GNU `/usr/bin/wc` | 55,824 bytes |
| ZeroLang `build/wc` | 11,095 bytes |
| uutils `coreutils` multi-call binary | 13,681,760 bytes |

The uutils size is the whole multi-call release binary, which is how that build ships `wc`.

On this run, ZeroLang `wc` was faster than GNU and uutils for startup, `-c`, and default `-lwc`. uutils was fastest for `-w`. GNU was fastest for `-l`. ZeroLang `-l` uses an SSE2 newline scan and was slower than both GNU and uutils on the 32 MiB text file.
