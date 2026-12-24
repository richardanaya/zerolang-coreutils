# zerolang-coreutils

GNU/POSIX coreutils implemented in [ZeroLang](https://github.com/vercel-labs/zerolang): hand-authored Linux x86-64 static PIE ELF64 programs, packed with `zero pack` and checked with `zero verify-elf`.

The MVP is `wc`. It is tested against the GNU coreutils 9.4 `wc` suite and benchmarked against GNU coreutils `wc` and Rust `uutils/coreutils` `wc`.

The tiny batch adds `true`, `false`, `yes`, `echo`, `basename`, `dirname`, `printenv`, `pwd`, `sync`, `whoami`, `nproc`, `unlink`, and `link`. Each utility lives under `utils/<name>/` with the same hex, project, and intent files.

## Layout

```text
utils/wc/
  manifest.json             zerolang-manifest-v2 seal
  intent.md                 behavior and limits
  project.json              ranges and allowed syscalls
  tests/public.json         ZeroLang project tests
  src/x86_64/wc.hex         standalone ELF64 program
scripts/
  install-zero.sh
  build.sh
  verify.sh
  test-gnu.sh
  bench.sh
```

More utilities can be added under `utils/<name>/` with the same files. Each utility is one instruction-framed hex file, packed directly:

```sh
zero pack --file utils/wc/src/x86_64/wc.hex --out build/wc --executable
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

`make test` downloads GNU coreutils 9.4 and runs `tests/wc/wc.pl`, `wc-files0-from.pl`, `wc-files0.sh`, `wc-nbsp.sh`, `wc-parallel.sh`, `wc-proc.sh`, and `wc-total.sh` against `build/wc`.

`make bench` checks that ZeroLang, GNU, and uutils print the same counts, then times them with hyperfine.

## Official test suite

Suite: GNU coreutils 9.4, `tests/wc` from `https://ftp.gnu.org/gnu/coreutils/coreutils-9.4.tar.xz`.

| Result | Count |
| --- | ---: |
| Pass | 7 |
| Fail | 0 |
| Skip | 0 |

Passing tests: `wc.pl`, `wc-files0-from.pl`, `wc-files0.sh`, `wc-nbsp.sh`, `wc-parallel.sh`, `wc-proc.sh`, `wc-total.sh`.

`zero catalog validate --dir utils/wc` reported `valid`. `zero verify-elf --layout standalone --require-guard-gaps` reported `verified` for the packed `build/wc` image.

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
