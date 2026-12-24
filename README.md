# zerolang-coreutils

GNU/POSIX coreutils implemented in [ZeroLang](https://github.com/vercel-labs/zerolang): hand-authored Linux x86-64 static PIE ELF64 programs, packed with `zero pack` and checked with `zero catalog validate` and `zero verify-elf`.

The utilities are `wc`, `true`, `false`, `yes`, `echo`, `basename`, `dirname`, `printenv`, `pwd`, `sync`, `whoami`, `nproc`, `unlink`, `link`, `mkdir`, `rmdir`, `touch`, `sleep`, `uname`, `readlink`, `mktemp`, `tee`, `tail`, `fold`, `expand`, `unexpand`, `paste`, `comm`, `join`, `fmt`, and `shuf`. Each one lives under `utils/<name>/` and is tested against the GNU coreutils 9.4 suite where that suite has tests, then benchmarked against GNU coreutils and Rust `uutils/coreutils`.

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
benchmarks/text-format.md
benchmarks/tiny.md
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

## Text formatting and stream utilities

GNU coreutils 9.4 tests, run with `scripts/test-gnu.sh <util>`:

| Utility | Pass | Fail | Skip | Notes |
| --- | ---: | ---: | ---: | --- |
| tee | 1 | 0 | 0 | `tests/misc/tee.sh` |
| tail | 24 | 0 | 9 | Skipped by GNU: `append-only.sh` and `end-of-device.sh` (root), `big-4gb.sh` and `inotify-rotate.sh` (expensive), and five inotify tests because the dummy `config.h` does not define `HAVE_INOTIFY`. Follow uses polling. |
| fold | 1 | 0 | 0 | `tests/misc/fold.pl` |
| expand | 1 | 0 | 0 | `tests/misc/expand.pl` |
| unexpand | 1 | 0 | 0 | `tests/misc/unexpand.pl` |
| paste | 1 | 0 | 0 | `tests/misc/paste.pl` |
| comm | 1 | 0 | 0 | `tests/misc/comm.pl` |
| join | 1 | 0 | 0 | `tests/misc/join.pl` |
| fmt | 4 | 0 | 0 | `tests/fmt` |
| shuf | 1 | 0 | 1 | Skipped by GNU: `shuf-reservoir.sh` (expensive) |

Every packed `build/<util>` image passed `zero catalog validate` and `zero verify-elf --layout standalone --require-guard-gaps`.

Measured with `scripts/bench.sh text`. Full tables are in `benchmarks/text-format.md`. Startup is `--version`. Throughput reads an 8 MiB text file, except `paste`, `comm`, and `join`, which read two sorted files of 200000 lines.

| Utility | GNU startup | ZeroLang startup | uutils startup | GNU throughput | ZeroLang throughput | uutils throughput | GNU bytes | ZeroLang bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| tee | 510.4 µs | 109.4 µs | 920.5 µs | 13.1 ms | 11.1 ms | 11.0 ms | 39,432 | 7,908 |
| tail | 514.6 µs | 115.0 µs | 1,093.4 µs | 481.2 µs | 18.3 ms | 1.2 ms | 64,032 | 46,202 |
| fold | 518.7 µs | 112.7 µs | 929.0 µs | 19.1 ms | 44.8 ms | 21.5 ms | 35,336 | 8,154 |
| expand | 486.4 µs | 106.8 µs | 896.3 µs | 18.5 ms | 890.0 ms | 7.4 ms | 35,360 | 10,745 |
| unexpand | 490.8 µs | 111.9 µs | 961.6 µs | 18.5 ms | 854.8 ms | 11.0 ms | 39,456 | 11,401 |
| paste | 587.3 µs | 114.3 µs | 896.8 µs | 21.5 ms | 111.6 ms | 81.4 ms | 39,336 | 9,396 |
| comm | 550.3 µs | 116.6 µs | 953.5 µs | 82.1 ms | 143.4 ms | 137.1 ms | 39,440 | 16,501 |
| join | 524.2 µs | 115.8 µs | 987.1 µs | 89.7 ms | 512.1 ms | 181.2 ms | 51,760 | 54,088 |
| fmt | 512.4 µs | 113.8 µs | 1,178.8 µs | 95.9 ms | 588.5 ms | 265.6 ms | 39,432 | 67,457 |
| shuf | 544.1 µs | 117.9 µs | 1,087.6 µs | 15.5 ms | 65.8 ms | 23.1 ms | 47,624 | 10,679 |

ZeroLang startup was faster than GNU and uutils for every utility in this batch. ZeroLang `tee` throughput was close to GNU and uutils. The other throughput runs were slower than GNU, and `expand` and `unexpand` were the slowest because they update the column one byte at a time. `join` and `fmt` packed images are larger than the GNU single-utility binaries.
