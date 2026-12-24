# zerolang-coreutils

GNU/POSIX coreutils implemented in [ZeroLang](https://github.com/vercel-labs/zerolang): hand-authored Linux x86-64 static PIE ELF64 programs, packed with `zero pack` and checked with `zero catalog validate` and `zero verify-elf`.

The utilities are `wc`, `true`, `false`, `yes`, `echo`, `basename`, `dirname`, `printenv`, `pwd`, `sync`, `whoami`, `nproc`, `unlink`, `link`, `mkdir`, `rmdir`, `touch`, `sleep`, `uname`, `readlink`, `mktemp`, `cat`, `head`, `tac`, `tr`, `cut`, `uniq`, `nl`, `seq`, `base64`, `base32`, `arch`, `hostid`, `tty`, `logname`, `id`, `groups`, `users`, `uptime`, `realpath`, `pathchk`, `cksum`, `sum`, `md5sum`, `sha1sum`, `sha224sum`, `sha256sum`, `sha384sum`, `sha512sum`, `b2sum`, `basenc`, `env`, `nice`, `nohup`, `timeout`, `truncate`, `ln`, `mkfifo`, `mknod`, `split`, `od`, `tee`, `tail`, `fold`, `expand`, `unexpand`, `paste`, `comm`, `join`, `fmt`, and `shuf`. Each one lives under `utils/<name>/` and is tested against the GNU coreutils 9.4 suite where that suite has tests, then benchmarked against GNU coreutils and Rust `uutils/coreutils`.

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
benchmarks/sys-identity.md
benchmarks/checksum-encoding.md
benchmarks/file-proc.md
benchmarks/text-format.md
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

## System, identity, and path utilities

GNU coreutils 9.4 tests, plus a parity check against GNU coreutils when GNU 9.4 has no dedicated test file:

| Utility | Suite | Pass | Fail | Skip | Notes |
| --- | --- | ---: | ---: | ---: | --- |
| arch | `tests/misc/arch.sh` | 1 | 0 | 0 | |
| hostid | parity with `/usr/bin/hostid` | 1 | 0 | 0 | GNU coreutils 9.4 has no dedicated `hostid` test |
| tty | `tests/tty/tty.sh` | 1 | 0 | 0 | |
| logname | parity with `/usr/bin/logname` | 1 | 0 | 0 | GNU coreutils 9.4 has no dedicated `logname` test. This host has no login record, so both print `no login name` and exit 1 |
| id | `tests/id/uid.sh`, `zero.sh`, `gnu-zero-uids.sh`, `setgid.sh`, `context.sh`, `no-context.sh`, `smack.sh` | 2 | 0 | 5 | Skipped by GNU: `gnu-zero-uids.sh` (not GNU/Hurd), `setgid.sh` (root), `context.sh` and `no-context.sh` (no SELinux), `smack.sh` (no SMACK) |
| groups | `tests/groups/groups-dash.sh`, `groups-process-all.sh`, `groups-version.sh` | 3 | 0 | 0 | |
| users | parity with `/usr/bin/users` | 1 | 0 | 0 | GNU coreutils 9.4 has no dedicated `users` test. This host has no utmp file, so both print nothing and exit 0 |
| uptime | parity with GNU coreutils 9.4 `uptime` | 1 | 0 | 0 | GNU coreutils 9.4 has no dedicated `uptime` test. `/usr/bin/uptime` is procps-ng, so parity uses a GNU coreutils 9.4 build |
| realpath | `tests/misc/realpath.sh` | 1 | 0 | 0 | |
| pathchk | `tests/misc/pathchk.sh` | 1 | 0 | 0 | |

`zero catalog validate` and `zero verify-elf --layout standalone --require-guard-gaps` both passed for every utility in this batch.

Startup is the hyperfine mean of `--version`. Sizes are the packed ZeroLang binary and the GNU single-utility binary. The GNU `uptime` size is a stripped local GNU coreutils 9.4 build, because this host's `/usr/bin/uptime` is procps-ng. Full tables are in `benchmarks/sys-identity.md`.

| Utility | GNU startup | ZeroLang startup | uutils startup | GNU bytes | ZeroLang bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| arch | 467.7 µs | 106.8 µs | 856.3 µs | 35,336 | 5,676 |
| hostid | 462.8 µs | 140.6 µs | 946.5 µs | 35,336 | 6,498 |
| tty | 470.2 µs | 128.7 µs | 896.2 µs | 35,336 | 7,411 |
| logname | 461.1 µs | 122.8 µs | 890.8 µs | 35,336 | 6,529 |
| id | 567.4 µs | 128.3 µs | 1,039.3 µs | 39,432 | 20,016 |
| groups | 563.1 µs | 139.4 µs | 952.3 µs | 35,336 | 9,248 |
| users | 432.8 µs | 123.3 µs | 930.4 µs | 35,336 | 6,366 |
| uptime | 443.6 µs | 122.5 µs | 866.4 µs | 59,768 | 9,601 |
| realpath | 453.7 µs | 109.0 µs | 840.1 µs | 43,432 | 36,336 |
| pathchk | 423.3 µs | 116.7 µs | 933.5 µs | 35,336 | 10,940 |

The uutils size is the 13,681,760-byte multi-call `coreutils` binary. uutils `uptime` uses one space after the clock and one space after `up`, while GNU and ZeroLang use two spaces in both places.

The ZeroLang syscall table has no `getgroups` name, so `id` and `groups` read supplementary groups from `/proc/self/status`.

## Checksum and encoding utilities

GNU coreutils 9.4 tests, run with `scripts/test-gnu.sh <util>`:

| Utility | Suite | Pass | Fail | Skip |
| --- | --- | ---: | ---: | ---: |
| cksum | `cksum.sh`, `cksum-a.sh`, `cksum-c.sh`, `cksum-base64.pl`, `cksum-raw.sh`, `sm3sum.pl` | 6 | 0 | 0 |
| sum | `sum.pl`, `sum-sysv.sh` | 2 | 0 | 0 |
| md5sum | `md5sum.pl`, `md5sum-bsd.sh`, `md5sum-newline.pl`, `md5sum-parallel.sh` | 4 | 0 | 0 |
| sha1sum | `sha1sum.pl`, `sha1sum-vec.pl` | 2 | 0 | 0 |
| sha224sum | `sha224sum.pl` | 1 | 0 | 0 |
| sha256sum | `sha256sum.pl` | 1 | 0 | 0 |
| sha384sum | `sha384sum.pl` | 1 | 0 | 0 |
| sha512sum | `sha512sum.pl` | 1 | 0 | 0 |
| b2sum | `b2sum.sh` | 1 | 0 | 0 |
| basenc | `tests/misc/basenc.pl` | 1 | 0 | 0 |

`zero catalog validate` reported `valid` and `zero verify-elf --layout standalone --require-guard-gaps` reported `verified` for every utility in this batch. The verifier rejects `bswap`, indirect jumps, and `ret` outside a call-only leaf, so these programs byte-swap with shifts and use software calls. `exit_group` is followed by a hang loop because the verifier does not treat it as noreturn.

Startup is the hyperfine mean of `--version`. Throughput is a 16 MiB binary file. Full tables are in `benchmarks/checksum-encoding.md`.

| Utility | GNU startup | ZeroLang startup | uutils startup | GNU 16 MiB | ZeroLang 16 MiB | uutils 16 MiB | GNU bytes | ZeroLang bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| cksum | 876.5 µs | 156.3 µs | 1247.6 µs | 5.7 ms | 52.2 ms | 5.8 ms | 104,984 | 61,208 |
| sum | 491.2 µs | 133.0 µs | 1123.4 µs | 31.6 ms | 30.3 ms | 16.1 ms | 35,240 | 30,165 |
| md5sum | 840.8 µs | 124.9 µs | 1120.2 µs | 30.5 ms | 91.0 ms | 35.1 ms | 39,336 | 50,500 |
| sha1sum | 842.8 µs | 140.0 µs | 1204.6 µs | 14.8 ms | 118.5 ms | 15.2 ms | 39,336 | 49,732 |
| sha224sum | 839.8 µs | 152.0 µs | 1184.8 µs | 15.2 ms | 149.5 ms | 15.7 ms | 39,336 | 50,500 |
| sha256sum | 844.6 µs | 128.7 µs | 1008.1 µs | 15.1 ms | 141.4 ms | 15.5 ms | 39,336 | 50,500 |
| sha384sum | 784.7 µs | 132.8 µs | 1063.0 µs | 29.7 ms | 80.8 ms | 39.1 ms | 39,336 | 50,324 |
| sha512sum | 962.9 µs | 132.2 µs | 1038.8 µs | 32.7 ms | 91.5 ms | 38.7 ms | 39,336 | 50,324 |
| b2sum | 518.1 µs | 127.5 µs | 1037.0 µs | 25.0 ms | 56.5 ms | 21.7 ms | 55,816 | 51,164 |
| basenc | 492.0 µs | 124.1 µs | 1093.9 µs | 21.3 ms | 7093.1 ms | 22.4 ms | 47,624 | 19,431 |

ZeroLang startup was faster than GNU and uutils for every utility in this batch. On the 16 MiB file, ZeroLang `sum` was close to GNU, and the hash utilities were slower than GNU and uutils. ZeroLang `basenc --base64` reads and writes one byte per syscall, which is why that 16 MiB encode took about 7.1 s.

The uutils size is the 13,681,760-byte multi-call `coreutils` binary.

## File, process, and binary utilities

GNU coreutils 9.4 tests, plus a parity check against `/usr/bin/mkfifo` because GNU 9.4 has no dedicated `mkfifo` test file. `tests/misc/mknod.sh` also exercises `mkfifo`.

| Utility | Pass | Fail | Skip | Notes |
| --- | ---: | ---: | ---: | --- |
| env | 4 | 1 | 0 | `env-signal-handler.sh` fails because `--default-signal` must reset SIGPIPE, and the verifier rejects `rt_sigaction` |
| nice | 1 | 1 | 0 | `nice.sh` requires a niceness change. The verifier syscall table has no `setpriority` or `getpriority` |
| nohup | 1 | 0 | 0 | |
| timeout | 4 | 0 | 1 | GNU skipped `timeout-group.sh` (`SIGALRM` not handled). `setpgid` is also absent from the verifier table |
| truncate | 8 | 0 | 1 | Skipped by GNU: `truncate-owned-by-other.sh` (root) |
| ln | 8 | 0 | 0 | |
| mkfifo | 0 | 1 | 0 | Parity failed: verified images cannot call `mknod`/`mknodat`, so FIFO creation returns an error |
| mknod | 0 | 1 | 0 | `mknod.sh` failed for the same verifier limit |
| split | 12 | 0 | 2 | Skipped by GNU: `l-chunk-root.sh` (root), `line-bytes.sh` (no `ulimit`) |
| od | 7 | 0 | 0 | |

Every packed `build/<util>` image passed `zero catalog validate` and `zero verify-elf --layout standalone --require-guard-gaps`.

Measured with `scripts/bench.sh file-proc`. Full tables are in `benchmarks/file-proc.md`. Startup is the hyperfine mean of `--version`.

| Workload | GNU | ZeroLang | uutils |
| --- | ---: | ---: | ---: |
| `env --version` | 439.2 ± 146.3 µs | 112.1 ± 38.2 µs | 1115.4 ± 157.7 µs |
| `env true` | 740.1 ± 105.7 µs | 483.3 ± 95.6 µs | 1512.0 ± 117.8 µs |
| `nice --version` | 425.9 ± 115.5 µs | 108.3 ± 37.8 µs | 878.8 ± 124.2 µs |
| `nice true` | 714.1 ± 82.5 µs | 466.6 ± 86.3 µs | 1418.9 ± 272.1 µs |
| `nohup --version` | 421.1 ± 114.1 µs | 110.0 ± 46.6 µs | 932.8 ± 231.0 µs |
| `nohup true` | 990.6 ± 348.4 µs | 591.3 ± 152.3 µs | 1494.2 ± 384.2 µs |
| `timeout --version` | 424.6 ± 62.8 µs | 111.6 ± 63.8 µs | 1066.3 ± 239.9 µs |
| `timeout 1 true` | 1.0 ± 0.1 ms | 20.5 ± 0.1 ms | 1.7 ± 0.2 ms |
| `truncate --version` | 478.6 ± 109.1 µs | 113.8 ± 41.2 µs | 988.1 ± 145.8 µs |
| `truncate -s 0` | 425.1 ± 58.4 µs | 117.6 ± 42.6 µs | 1092.5 ± 222.8 µs |
| `ln --version` | 428.6 ± 88.0 µs | 112.9 ± 53.0 µs | 1035.9 ± 223.0 µs |
| `ln -sfn` | 560.8 ± 144.4 µs | 174.7 ± 84.4 µs | 1276.8 ± 201.2 µs |
| `mkfifo --version` | 557.8 ± 128.7 µs | 112.3 ± 53.6 µs | 895.6 ± 141.4 µs |
| `mkfifo` create | 610.1 ± 115.4 µs | 167.0 ± 42.3 µs | 1032.1 ± 157.3 µs |
| `mknod --version` | 546.6 ± 76.4 µs | 110.5 ± 43.9 µs | 1018.0 ± 151.1 µs |
| `mknod NAME p` | 588.7 ± 85.7 µs | 139.4 ± 123.6 µs | 1127.0 ± 156.0 µs |
| `split --version` | 435.8 ± 57.4 µs | 110.7 ± 40.3 µs | 1140.6 ± 232.3 µs |
| `split -b 1MiB` of 8 MiB | 2.8 ± 0.3 ms | 281.1 ± 22.9 ms | 3.7 ± 0.3 ms |
| `od --version` | 453.6 ± 92.2 µs | 113.4 ± 49.8 µs | 1141.1 ± 146.5 µs |
| `od -An -tx1` of 1 MiB | 98.2 ± 2.8 ms | 420.8 ± 21.6 ms | 232.2 ± 8.3 ms |

| Utility | GNU bytes | ZeroLang bytes |
| --- | ---: | ---: |
| env | 48,072 | 14,071 |
| nice | 35,336 | 7,889 |
| nohup | 35,240 | 7,014 |
| timeout | 39,880 | 11,388 |
| truncate | 39,432 | 24,264 |
| ln | 55,816 | 25,644 |
| mkfifo | 43,528 | 5,522 |
| mknod | 43,528 | 5,522 |
| split | 56,256 | 30,209 |
| od | 72,200 | 14,414 |

The uutils size is the 13,681,760-byte multi-call `coreutils` binary. ZeroLang `mkfifo` and `mknod` create timings are the failing path: the command exits 1 and does not create the node. ZeroLang `timeout 1 true` returns when `true` exits; the extra time is the wait loop. ZeroLang `split` and `od` matched GNU output on the benchmark inputs and were slower on those larger files.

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
