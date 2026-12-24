# zerolang-coreutils

GNU/POSIX coreutils implemented in [ZeroLang](https://github.com/vercel-labs/zerolang): hand-authored Linux x86-64 static PIE ELF64 programs, packed with `zero pack` and checked with `zero catalog validate` and `zero verify-elf`.

The utilities are `wc`, `true`, `false`, `yes`, `echo`, `basename`, `dirname`, `printenv`, `pwd`, `sync`, `whoami`, `nproc`, `unlink`, `link`, `mkdir`, `rmdir`, `touch`, `sleep`, `uname`, `readlink`, `mktemp`, `cat`, `head`, `tac`, `tr`, `cut`, `uniq`, `nl`, `seq`, `base64`, and `base32`. Each one lives under `utils/<name>/` and is tested against the GNU coreutils 9.4 suite where that suite has tests, then benchmarked against GNU coreutils and Rust `uutils/coreutils`.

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
benchmarks/tiny.md
benchmarks/text-stream.md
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
| mkdir | 11 | 0 | 5 | Skipped by GNU: `restorecon.sh` and `selinux.sh` (no SELinux), `smack-no-root.sh` and `smack-root.sh` (no SMACK), `writable-under-readonly.sh` (root) |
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
| `mkdir -p a/b/c` | 624.8 ± 170.3 µs | 139.2 ± 75.7 µs | 1070.7 ± 205.7 µs |
| `rmdir -p a/b/c` | 616.3 ± 159.2 µs | 265.8 ± 179.6 µs | 1228.7 ± 316.9 µs |
| `touch` existing file | 442.2 ± 128.9 µs | 116.6 ± 43.0 µs | 1017.0 ± 210.5 µs |
| `sleep 0` | 475.5 ± 71.9 µs | 166.1 ± 61.5 µs | 1050.3 ± 367.3 µs |
| `uname -a` | 483.6 ± 141.6 µs | 125.3 ± 50.3 µs | 1183.9 ± 313.2 µs |
| `readlink -f` | 493.7 ± 147.7 µs | 129.9 ± 51.4 µs | 1263.8 ± 254.7 µs |
| `mktemp -u` | 502.6 ± 110.2 µs | 117.2 ± 50.3 µs | 1056.1 ± 190.0 µs |

| Utility | GNU bytes | ZeroLang bytes |
| --- | ---: | ---: |
| mkdir | 76,296 | 7,804 |
| rmdir | 47,528 | 6,239 |
| touch | 96,776 | 11,941 |
| sleep | 35,336 | 6,189 |
| uname | 35,336 | 6,391 |
| readlink | 43,432 | 7,166 |
| mktemp | 35,336 | 7,164 |

The uutils comparison binary is the 13,681,760-byte multi-call `coreutils` release.

## Text and stream GNU tests

| Utility | Pass | Fail | Skip |
| --- | ---: | ---: | ---: |
| cat | 4 | 0 | 0 |
| head | 4 | 0 | 1 |
| tac | 2 | 0 | 1 |
| tr | 2 | 0 | 0 |
| cut | 1 | 0 | 1 |
| uniq | 3 | 0 | 0 |
| nl | 1 | 0 | 0 |
| seq | 6 | 0 | 1 |
| base64 | 1 | 0 | 0 |
| base32 | 1 | 0 | 0 |

Skipped tests: `head-c.sh`, `tac-continue.sh`, `cut-huge-range.sh`, `seq-long-double.sh`.

Bulk timings, binary sizes, and the startup cases are in `benchmarks/text-stream.md`. ZeroLang startup was faster than GNU and uutils for each of these utilities. `head -c` on 16 MiB was faster than both. `cat` on 32 MiB was close to GNU. `tac`, `cut`, `uniq`, `nl`, `seq`, `base64`, and `base32` were slower than GNU on the bulk workloads.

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

## Tiny batch

GNU coreutils 9.4 tests, plus a parity check against `/usr/bin/<name>` when GNU 9.4 has no dedicated test file:

| Utility | Suite | Pass | Fail | Skip |
| --- | --- | ---: | ---: | ---: |
| true | `tests/misc/false-status.sh` | 1 | 0 | 0 |
| false | `tests/misc/false-status.sh` | 1 | 0 | 0 |
| yes | `tests/misc/yes.sh` | 1 | 0 | 0 |
| echo | `tests/misc/echo.sh` | 1 | 0 | 0 |
| basename | `tests/misc/basename.pl` | 1 | 0 | 0 |
| dirname | `tests/misc/dirname.pl` | 1 | 0 | 0 |
| printenv | `tests/misc/printenv.sh` | 1 | 0 | 0 |
| pwd | `tests/pwd/pwd-option.sh`, `pwd-long.sh` | 2 | 0 | 0 |
| sync | `tests/misc/sync.sh` | 1 | 0 | 0 |
| nproc | `tests/nproc/nproc-avail.sh`, `nproc-override.sh`, `nproc-positive.sh` | 3 | 0 | 0 |
| whoami | parity with `/usr/bin/whoami` | 1 | 0 | 0 |
| unlink | parity with `/usr/bin/unlink` | 1 | 0 | 0 |
| link | parity with `/usr/bin/link` | 1 | 0 | 0 |

`zero catalog validate` and `zero verify-elf --layout standalone --require-guard-gaps` both passed for every utility in this batch.

Startup is the hyperfine mean of `--version`. Sizes are the packed ZeroLang binary and the GNU single-utility binary. Full tables are in `benchmarks/tiny.md`.

| Utility | GNU startup | ZeroLang startup | uutils startup | GNU bytes | ZeroLang bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| true | 565.2 µs | 136.8 µs | 934.1 µs | 26,936 | 4,611 |
| false | 563.8 µs | 125.9 µs | 911.8 µs | 26,936 | 4,611 |
| yes | 574.5 µs | 130.8 µs | 1,045.6 µs | 35,208 | 5,449 |
| echo | 572.2 µs | 140.7 µs | 993.1 µs | 35,208 | 6,463 |
| basename | 555.7 µs | 129.7 µs | 1,042.6 µs | 35,336 | 9,709 |
| dirname | 551.6 µs | 129.8 µs | 916.0 µs | 35,208 | 7,026 |
| printenv | 490.2 µs | 118.2 µs | 844.9 µs | 35,208 | 6,586 |
| pwd | 519.3 µs | 126.0 µs | 932.2 µs | 35,336 | 7,164 |
| sync | 522.5 µs | 123.4 µs | 879.9 µs | 35,240 | 9,052 |
| whoami | 487.2 µs | 113.4 µs | 882.3 µs | 35,336 | 6,499 |
| nproc | 556.7 µs | 132.0 µs | 1,085.9 µs | 35,336 | 7,754 |
| unlink | 563.8 µs | 128.0 µs | 924.3 µs | 35,336 | 7,602 |
| link | 520.1 µs | 126.3 µs | 1,001.2 µs | 35,336 | 8,691 |

`yes` throughput for 64 MiB through `head -c` to `/dev/null`: GNU 42.9 ± 8.9 ms, ZeroLang 42.0 ± 7.4 ms, uutils 16.5 ± 2.7 ms. ZeroLang `yes` tiles output through a 128 KiB buffer.

The uutils size is the 13,681,760-byte multi-call `coreutils` binary.

Two verifier limits affect this batch. The ZeroLang syscall table has no `sync`, `syncfs`, or `sched_getaffinity` names, so bare `sync` fsyncs `/`, `sync -f` fsyncs the opened file, and `nproc` reads `Cpus_allowed_list` from `/proc/self/status`. Linux `getcwd` returns `ERANGE` above `PATH_MAX`, so `pwd` walks parent directories when the path is longer than 4096 bytes.
