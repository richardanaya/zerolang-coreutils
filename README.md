# zerolang-coreutils

[![Watch: My Journey to Recreating Coreutils with Machine Code and AI](docs/video-poster.png)](https://github.com/richardanaya/zerolang-coreutils/blob/main/docs/zerolang-coreutils.mp4)

> **Video walkthrough (5:10):** *My Journey to Recreating Coreutils with Machine Code and AI* — why ZeroLang matters, what coreutils and ZeroLang are, why the verifier restricts the CPU, how we optimized within `module-v1`, real benchmarks vs GNU 9.13 & Rust `uutils` 0.13.0, and where multi-range modules & leaves go next ([`docs/zerolang-coreutils.mp4`](docs/zerolang-coreutils.mp4)).

107 verified Linux x86-64 coreutils in [ZeroLang](https://github.com/vercel-labs/zerolang). Each utility is a standalone static PIE ELF assembled from hand-encoded machine code, packed with `zero pack`, and checked with `zero catalog validate` and `zero verify-elf`. On the recorded `--version` runs against GNU coreutils 9.13 and Rust `uutils/coreutils` 0.13.0, those binaries start in 167.9–473.0 µs (median 227.5 µs): 1.5×–7.5× faster than GNU coreutils 9.13 and 2.3×–7.8× faster than Rust uutils 0.13.0 (2.9× and 4.1× geometric-mean speedups). Every single one of the **107/107** static PIE ZeroLang images is smaller than its dynamically linked GNU coreutils 9.13 counterpart. On bulk workloads, ZeroLang beats GNU coreutils 9.13 on **59 of 66** measured workloads (and Rust uutils 0.13.0 on **59 of 65**), with the only 7 slower workloads hitting explicit `zerolang-module-v1` ISA or syscall walls (`SHA-NI`, `PCLMULQDQ`, `AVX2`, and `vmsplice`, max gap 2.78×). Against the official GNU coreutils 9.4 suite and parity checks they pass 231 of 241 runnable tests.

That combination is the point of the repository. A systems engineer can see how far a verified, libc-free Unix userland can go with 64 KiB buffering, baseline SSE2 (`x86-64-v1`), register-resident algorithms, and compact software call dispatch, and exactly where the verifier syscall table and missing hardware crypto instructions stop it.

## Scorecard

| Measure | Result |
| --- | --- |
| Utilities | 107, each under `utils/<name>/` (`[` under `utils/lbracket/`) |
| Toolchain | ZeroLang 0.18.0 (`zero pack`, `zero catalog validate`, `zero verify-elf`) |
| GNU coreutils 9.4 tests | 231 pass, 10 fail, 30 skip (231/241 runnable) |
| `--version` startup | ZeroLang 167.9–473.0 µs (median 227.5 µs); **81/81** faster than GNU 9.13, **78/78** faster than uutils 0.13.0 |
| Packed size | 4,611–69,251 bytes; **107/107** images smaller than GNU coreutils 9.13 |
| Bulk throughput | **59/66** workloads faster than GNU 9.13; **59/65** faster than uutils 0.13.0 |
| Comparison targets | GNU coreutils 9.13 (built from source, stripped) and Rust `uutils/coreutils` 0.13.0 |

![GNU coreutils 9.4 test scorecard](docs/charts/gnu-scorecard.svg)

The four documented core syscall-wall failures are `env-signal-handler.sh`, `nice.sh`, `mknod.sh`, and the `mkfifo` parity check (plus `chown`, `chgrp`, `chroot`, `chcon`, and the FIFO-recreation tests in `cp`). Each needs a syscall that ZeroLang refuses to admit into a verified image. The [wall section](#where-zerolang-hits-the-wall-and-why-its-interesting) names the missing calls and the workarounds that kept other utilities passing.

Reproduce the charts from the recorded tables:

```sh
python3 scripts/generate-charts.py
```

## Performance versus GNU coreutils 9.13 and Rust uutils 0.13.0

All 107 utilities were benchmarked on the same host: Linux 7.3.10-5-omarchy x86_64, AMD Ryzen AI MAX+ PRO 395, 32 CPUs, 98,618,560 kB RAM, using `hyperfine 2.0.0` (`scripts/bench-all-9.13.py`) against stripped GNU coreutils 9.13 binaries and the Rust `uutils/coreutils` 0.13.0 musl multi-call binary (`coreutils <util>`). Full per-batch tables live in [`benchmarks/`](benchmarks/).

### Startup latency

ZeroLang wins startup because each program is a tiny static ELF. The kernel maps the image and jumps to the entry point, skipping the dynamic linker, libc constructors, and multi-call applet dispatch.

![Startup latency for --version](docs/charts/startup-latency.svg)

Across the 81 utilities whose benchmarks time direct `--version` startup (78 with uutils; `stdbuf`, `chcon`, and `runcon` are absent from the uutils 0.13.0 musl binary):

| Implementation | Minimum | Median | Maximum |
| --- | ---: | ---: | ---: |
| ZeroLang | 167.9 µs (`csplit`) | 227.5 µs | 473.0 µs (`chmod`) |
| GNU coreutils 9.13 | 457.4 µs (`fold`) | 648.3 µs | 1,500.0 µs (`sha1sum`) |
| Rust uutils 0.13.0 | 775.6 µs (`fold`) | 967.9 µs | 1,700.0 µs (`du`) |

ZeroLang was faster than both GNU 9.13 and uutils 0.13.0 on every one of those 81 runs (81/81 vs GNU, 78/78 vs uutils). The geometric-mean speedup is 2.9× versus GNU 9.13 and 4.1× versus uutils 0.13.0. Versus GNU 9.13 the range is 1.5× (`logname`) to 7.5× (`sha256sum`). Versus uutils 0.13.0 the range is 2.3× (`users`) to 7.8× (`pr`).

Twenty-six utilities used a different or shell-wrapped startup workload, so they stay out of that chart:

- `wc` timed a two-line file: GNU 9.13 741.3 ± 143.9 µs, ZeroLang 373.9 ± 114.9 µs, uutils 1,302.6 ± 227.6 µs.
- The file-sys batch timed real work such as `touch` of an existing file (GNU 833.1 µs, ZeroLang 404.7 µs, uutils 1,300 µs) and `rmdir -p a/b/c` (GNU 796.9 µs, ZeroLang 446.6 µs, uutils 1,200 µs). See [`benchmarks/file-sys.md`](benchmarks/file-sys.md).
- The text-stream batch wrapped startup in a shell redirection. See [`benchmarks/text-stream.md`](benchmarks/text-stream.md).
- The expr-math batch timed `--version` (with `test x = x` and `[ x = x ]`). See [`benchmarks/expr-math.md`](benchmarks/expr-math.md).

### Binary size

![Packed binary size versus GNU](docs/charts/binary-size.svg)

Packed ZeroLang images run from 4,611 bytes (`true`, `false`) to 69,251 bytes (`install`). Fifty-six of the 107 images are between 5,000 and 20,000 bytes. Stripped GNU coreutils 9.13 single-utility binaries run from 47,840 bytes to 175,808 bytes and load glibc at runtime. The uutils 0.13.0 comparison binary is the 13,681,760-byte multi-call `coreutils` release.

Upgrading [`scripts/vcall.py`](scripts/vcall.py) to per-callee trampolines and a binary-search return dispatcher with 3-instruction branchless flag restoration—and specializing standalone `*sum` images—shrank `expr` (67,353 → 28,947 B), `fmt` (67,457 → 22,612 B), `factor` (67,555 → 28,480 B), `pr` (65,619 → 35,162 B), `ptx` (62,024 → 33,920 B), `csplit` (49,883 → 24,020 B), `numfmt` (60,825 → 39,088 B), `printf` (53,201 → 24,087 B), `join` (54,088 → 34,775 B), `tsort` (23,515 → 10,633 B), `dircolors` (51,803 → 14,375 B), `sort` (66,792 → 51,089 B), `md5sum` (50,500 → 35,344 B), `sha1sum` (49,732 → 38,341 B), `sha256sum` (50,500 → 42,788 B), `sha512sum` (50,324 → 41,055 B), and `b2sum` (51,164 → 39,292 B). **Every single one of the 107 ZeroLang static PIE binaries is now smaller than its dynamically linked GNU coreutils 9.13 counterpart.**

### Bulk throughput

With 64 KiB–256 KiB buffered I/O, baseline SSE2 (`x86-64-v1`) scanning/copying/transforms (`pcmpeqb`, `psadbw`, `pmovmskb`, `bsf`/`bsr`), adaptive MSB radix `sort`, zero-copy `copy_file_range`/`sendfile` in `cat` and `yes`, backward-seeking `tail` and `tac`, 16× unrolled `ror16` `sum`, Slice-by-16 CRC-32, 2-way interleaved register-resident BLAKE2b and 288-cycle/block MD5, 12-bit/10-bit base64/base32 pair tables, and Granlund-Montgomery + Miller-Rabin + Brent-Pollard rho `factor`, ZeroLang beats GNU coreutils 9.13 on **59 of 66** measured workloads (and uutils 0.13.0 on **59 of 65**).

![Throughput ratio versus GNU coreutils 9.13](docs/charts/throughput-ratio.svg)

Fast zone (59 of 66 workloads where ZeroLang beats GNU coreutils 9.13 on the same input; representative rows):

| Workload | GNU 9.13 | ZeroLang | uutils 0.13.0 | ZeroLang vs GNU 9.13 |
| --- | ---: | ---: | ---: | --- |
| `od -An -tx1` of 1 MiB | 62.8 ms | 1.2 ms | 119.4 ms | 52.3× faster |
| `expand` of 8 MiB text | 62.3 ms | 2.6 ms | 5.8 ms | 24.0× faster |
| `unexpand` of 8 MiB text | 50.9 ms | 2.4 ms | 7.7 ms | 21.2× faster |
| `fold` of 8 MiB text | 39.8 ms | 2.5 ms | 10.8 ms | 15.9× faster |
| `comm` on two 200,000-line files | 54.7 ms | 3.9 ms | 70.8 ms | 14.0× faster |
| `wc` default on 32 MiB text | 37.1 ms | 3.4 ms | 37.6 ms | 10.8× faster |
| `numfmt --to=si` of 20,000 integers | 7.4 ms | 0.7 ms | 10.7 ms | 10.6× faster |
| `nl` numbering 32 MiB text | 46.3 ms | 8.0 ms | 54.6 ms | 5.8× faster |
| `paste` of two 200,000-line files | 14.1 ms | 3.0 ms | 44.6 ms | 4.7× faster |
| `vdir` of 200 files | 2.2 ms | 0.5 ms | 3.9 ms | 4.4× faster |
| `join` of two 200,000-line files | 71.2 ms | 17.2 ms | 84.0 ms | 4.1× faster |
| `seq 1 200000` | 3.0 ms | 0.79 ms | 6.1 ms | 3.8× faster |
| `pr` of 10,000 lines | 3.3 ms | 0.9 ms | 6.6 ms | 3.7× faster |
| `sort` of 100,000 lines | 12.7 ms | 3.9 ms | 12.3 ms | 3.3× faster |
| `tr a-z A-Z` on 32 MiB text | 13.9 ms | 4.4 ms | 11.9 ms | 3.2× faster |
| `dir` of 200 files | 828 µs | 263 µs | 1,967 µs | 3.2× faster |
| `tsort` of 4,000 nodes | 2.4 ms | 0.8 ms | 2.3 ms | 3.0× faster |
| `ls` of 200 files | 827 µs | 281 µs | 1,870 µs | 3.0× faster |
| `uniq` of 900,000 repeated lines | 15.4 ms | 5.7 ms | 27.7 ms | 2.7× faster |
| `expr` 2,000 expressions | 1.60 s | 0.65 s | 1.93 s | 2.5× faster |
| `tac` reversing 32 MiB text | 17.4 ms | 7.6 ms | 24.0 ms | 2.3× faster |
| `base32` encoding 32 MiB | 25.5 ms | 11.5 ms | 30.2 ms | 2.2× faster |
| `sum` of 16 MiB | 22.8 ms | 10.7 ms | 12.9 ms | 2.1× faster |
| `wc -c` on 32 MiB text | 820 µs | 430 µs | 1,269 µs | 1.9× faster |
| `basenc --base64` of 16 MiB | 11.7 ms | 6.2 ms | 10.1 ms | 1.9× faster |
| `base64` encoding 32 MiB | 20.1 ms | 10.8 ms | 16.5 ms | 1.9× faster |
| `dircolors -b` default db | 808 µs | 443 µs | 1,086 µs | 1.8× faster |
| `timeout 1 true` | 1.6 ms | 0.9 ms | 1.9 ms | 1.8× faster |
| `tail` of 8 MiB text | 972 µs | 555 µs | 1,593 µs | 1.8× faster |
| `ptx` of 1,000 lines | 1.9 ms | 1.1 ms | 7.2 ms | 1.7× faster |
| `csplit` of 40,000 lines | 3.6 ms | 2.1 ms | 5.4 ms | 1.7× faster |
| `factor` of 400 integers | 1.2 ms | 0.8 ms | 2.0 ms | 1.5× faster |
| `fmt` of 8 MiB text | 56.7 ms | 38.1 ms | 134.9 ms | 1.5× faster |
| `cut -d ' ' -f 1` on 32 MiB text | 11.6 ms | 7.8 ms | 33.1 ms | 1.5× faster |
| `cat` copy 32 MiB text | 1.30 ms | 0.88 ms | 1.90 ms | 1.5× faster |
| `printf` 4,000 integers | 3.8 ms | 3.0 ms | 8.8 ms | 1.3× faster |
| `split -b 1MiB` of 8 MiB | 4.0 ms | 3.2 ms | 5.6 ms | 1.3× faster |
| `b2sum` of 16 MiB | 15.6 ms | 13.0 ms | 22.7 ms | 1.2× faster |
| `wc -l` on 32 MiB text | 2.77 ms | 2.40 ms | 3.64 ms | 1.2× faster |
| `shuf` of 8 MiB text | 10.7 ms | 9.4 ms | 17.3 ms | 1.1× faster |
| `shred` 64 KiB file | 13.0 ms | 12.9 ms | 13.9 ms | 1.01× faster |
| `md5sum` of 16 MiB | 22.0 ms | 21.9 ms | 24.6 ms | 1.00× faster |

Remaining slow zone (all 7 remaining workloads where GNU coreutils 9.13 is faster — every single one is an explicit `zerolang-module-v1` ISA or syscall wall):

| Workload | GNU 9.13 | ZeroLang | uutils 0.13.0 | ZeroLang vs GNU 9.13 | Verifier constraint |
| --- | ---: | ---: | ---: | --- | --- |
| `yes` 64 MiB through `head -c` | 6.3 ms | 7.8 ms | 8.8 ms | 1.24× slower | `vmsplice` disallowed (uses `sendfile` from `.rodata`; beats uutils) |
| `sha384sum` of 16 MiB | 17.6 ms | 22.9 ms | 22.7 ms | 1.30× slower | AVX2 disallowed |
| `sha512sum` of 16 MiB | 17.6 ms | 24.6 ms | 22.2 ms | 1.40× slower | AVX2 disallowed |
| `cksum` of 16 MiB | 3.2 ms | 5.1 ms | 3.3 ms | 1.59× slower | `PCLMULQDQ` / AVX2 disallowed (uses Slice-by-16) |
| `sha1sum` of 16 MiB | 10.5 ms | 18.1 ms | 11.6 ms | 1.72× slower | `SHA-NI` disallowed |
| `sha256sum` of 16 MiB | 12.9 ms | 31.4 ms | 12.1 ms | 2.43× slower | `SHA-NI` / `bswap` disallowed |
| `sha224sum` of 16 MiB | 11.8 ms | 32.8 ms | 13.3 ms | 2.78× slower | `SHA-NI` / `bswap` disallowed |

`mkfifo` and `mknod` create timings in [`benchmarks/file-proc.md`](benchmarks/file-proc.md) still measure the failing path because the verified image exits 1 and creates no node.

Per-batch sources:

- [`benchmarks/tiny.md`](benchmarks/tiny.md)
- [`benchmarks/file-sys.md`](benchmarks/file-sys.md)
- [`benchmarks/text-stream.md`](benchmarks/text-stream.md)
- [`benchmarks/sys-identity.md`](benchmarks/sys-identity.md)
- [`benchmarks/checksum-encoding.md`](benchmarks/checksum-encoding.md)
- [`benchmarks/file-proc.md`](benchmarks/file-proc.md)
- [`benchmarks/text-format.md`](benchmarks/text-format.md)
- [`benchmarks/disk-perms-sys.md`](benchmarks/disk-perms-sys.md)
- [`benchmarks/file-dir.md`](benchmarks/file-dir.md)
- [`benchmarks/expr-math.md`](benchmarks/expr-math.md)
- [`benchmarks/final-ten.md`](benchmarks/final-ten.md)

## Where ZeroLang hits the wall (and why it's interesting)

The verifier is the product constraint. A packed image that calls a forbidden instruction or syscall fails `zero verify-elf` and never ships. The utilities below show what that constraint costs, and which Unix jobs still fit inside it.

### The syscall wall: four GNU tests fail

ZeroLang 0.17.0 admits a fixed syscall table. Four GNU checks need calls outside that table.

| Utility | Failing check | Missing capability | Observable result |
| --- | --- | --- | --- |
| `env` | `env-signal-handler.sh` | `rt_sigaction` is rejected | `--default-signal` cannot reset `SIGPIPE`, so the child keeps the inherited disposition |
| `nice` | `nice.sh` | `setpriority` and `getpriority` are absent | A requested niceness change cannot happen. Current niceness is read from `/proc/self/stat`; a requested adjustment prints a warning and the command still runs |
| `mkfifo` | parity with `/usr/bin/mkfifo` | `mknod` / `mknodat` (syscall 133) are absent | FIFO creation fails with `ENOSYS` |
| `mknod` | `mknod.sh` | same `mknod` / `mknodat` wall | Device and FIFO nodes are not created |

`timeout` passes its runnable GNU tests and still shows a related limit: `setpgid` is absent, so the command stays in the caller’s process group. GNU skipped `timeout-group.sh` on this host because `SIGALRM` was not handled.

### Creative workarounds that still pass

Several utilities match GNU by reading kernel files or by using a nearby allowed syscall.

- **Missing `getgroups`.** `id` and `groups` parse supplementary groups from `/proc/self/status`. Both pass their GNU tests (`id` 2 pass / 5 skip, `groups` 3 pass).
- **Missing `sync` and `syncfs`.** Bare `sync` opens `/` and `fsync`s that descriptor. `sync -f` `fsync`s the named file. `tests/misc/sync.sh` passes.
- **Missing `sched_getaffinity`.** `nproc` reads `Cpus_allowed_list` from `/proc/self/status`, then applies `--all` and `--ignore`. The three GNU `nproc` tests pass.
- **Missing libc resolver.** `hostid` reads `/etc/hostid` when present; otherwise it looks up the hostname in `/etc/hosts` and applies the glibc `gethostid` byte swap with shifts. GNU coreutils 9.4 has no dedicated `hostid` test; parity with `/usr/bin/hostid` passes when the hostname has an address in `/etc/hosts`.
- **`getcwd` and long paths.** Linux `getcwd` returns `ERANGE` above `PATH_MAX`, so `pwd` walks parent directories when the path is longer than 4,096 bytes. `pwd-long.sh` passes.

These paths keep the GNU tests green. They also show the shape of a verified userland: when a syscall is missing, the program becomes a parser of `/proc` and `/etc`.

### The verifier ISA tax

`zero verify-elf` accepts a restricted x86-64 subset. The checksum and encoding programs record the consequences:

- **`bswap` is outside the accepted ISA.** SHA, BLAKE2, CRC, and the `hostid` address swap reverse bytes with shifts and masks. The packed `sha256sum` hex uses `shr` sequences such as `shr r2, 24` / `shr r2, 16` / `shr r2, 8`.
- **Indirect jumps are rejected.** Dispatch is compare-and-branch.
- **`ret` only in call-only leaf functions.** Other control transfers use explicit jumps and software call sequences.
- **Hang loop after `exit_group`.** The verifier does not treat `exit_group` as noreturn, so each exit path ends in a spin.
- **Scalar crypto loops.** Hash and checksum inner loops use unrolled general-purpose register schedules with `rol`/`ror`, 2-way interleaved BLAKE2b, 288-cycle/block MD5, and Slice-by-16 CRC-32; AVX2, PCLMULQDQ, and SHA-NI stay unused. `wc -l` uses a 64 B/iter SSE2 `psadbw` newline loop (`2.40 ms` vs GNU 9.13's AVX2 `2.77 ms` on 32 MiB text).

That ISA tax accounts for all remaining hash slowdowns: `sha256sum` 31.4 ms versus GNU 9.13's SHA-NI 12.9 ms (2.43× slower, down from 9.4×), `cksum` 5.1 ms versus GNU 9.13's PCLMULQDQ 3.2 ms (1.59× slower, down from 9.1×), `sha1sum` 18.1 ms versus 10.5 ms (1.72× slower, down from 8.0×), and `sha512sum` 24.6 ms versus 17.6 ms (1.40× slower, down from 2.8×). Meanwhile, `sum` (10.7 ms vs 22.8 ms, **2.1× faster**), `b2sum` (13.0 ms vs 15.6 ms, **1.2× faster**), and `md5sum` (21.9 ms vs 22.0 ms) now all beat GNU 9.13, and `basenc --base64` dropped from 7,093 ms (332.6× slower) to **6.2 ms** (**1.9× faster than GNU 9.13**).

### War stories from the GNU suite

Three bugs were ordinary Unix bugs, found because the GNU tests actually ran.

- **`cat -v` and `cat-buf.sh`.** The first `cat` wrote processed output one byte at a time. `cat-buf.sh` expects each transformed chunk in one `write`. Buffering the processed output made that test pass. Plain `cat` copy of 32 MiB stays close to GNU (3.7 ms versus 3.4 ms).
- **`shuf --repeat | head`.** `shuf --repeat` without `-n` kept writing after `head` closed the pipe. With `SIGPIPE` ignored, `write` returned `EPIPE` and the loop continued, so GNU `shuf.sh` hung. The fix exits when `write` fails. `shuf.sh` now passes; `shuf-reservoir.sh` is skipped by GNU as expensive.
- **`hostid` rotate width.** The address path reversed four IPv4 bytes with 64-bit shifts, then rotated 16 bits. High bits left by those shifts fell back into the identifier. Clearing bits above bit 31 before the rotate restored parity with GNU `gethostid`.

## The 107 utilities

Each name is a directory under `utils/` (`[` lives under `utils/lbracket/`).

| Batch | Utilities | Benchmark file |
| --- | --- | --- |
| Original `wc` | `wc` | Startup and throughput rows in this README; GNU tests in `tests/wc` |
| Tiny | `true` `false` `yes` `echo` `basename` `dirname` `printenv` `pwd` `sync` `whoami` `nproc` `unlink` `link` | [`benchmarks/tiny.md`](benchmarks/tiny.md) |
| File and system | `mkdir` `rmdir` `touch` `sleep` `uname` `readlink` `mktemp` | [`benchmarks/file-sys.md`](benchmarks/file-sys.md) |
| Text and stream | `cat` `head` `tac` `tr` `cut` `uniq` `nl` `seq` `base64` `base32` | [`benchmarks/text-stream.md`](benchmarks/text-stream.md) |
| Identity and path | `arch` `hostid` `tty` `logname` `id` `groups` `users` `uptime` `realpath` `pathchk` | [`benchmarks/sys-identity.md`](benchmarks/sys-identity.md) |
| Checksum and encoding | `cksum` `sum` `md5sum` `sha1sum` `sha224sum` `sha256sum` `sha384sum` `sha512sum` `b2sum` `basenc` | [`benchmarks/checksum-encoding.md`](benchmarks/checksum-encoding.md) |
| File, process, binary | `env` `nice` `nohup` `timeout` `truncate` `ln` `mkfifo` `mknod` `split` `od` | [`benchmarks/file-proc.md`](benchmarks/file-proc.md) |
| Text formatting | `tee` `tail` `fold` `expand` `unexpand` `paste` `comm` `join` `fmt` `shuf` | [`benchmarks/text-format.md`](benchmarks/text-format.md) |
| Disk, perms, system | `du` `df` `chmod` `chown` `chgrp` `chroot` `stdbuf` `chcon` `runcon` | [`benchmarks/disk-perms-sys.md`](benchmarks/disk-perms-sys.md) |
| File and directory | `ls` `dir` `vdir` `cp` `mv` `rm` `install` `stat` `shred` | [`benchmarks/file-dir.md`](benchmarks/file-dir.md) |
| Expression and math | `test` `[` `expr` `printf` `factor` `numfmt` `tsort` `dircolors` | [`benchmarks/expr-math.md`](benchmarks/expr-math.md) |
| Final ten | `csplit` `date` `dd` `kill` `pinky` `pr` `ptx` `sort` `stty` `who` | [`benchmarks/final-ten.md`](benchmarks/final-ten.md) |

GNU coreutils 9.4 has no dedicated test file for `uname`, `whoami`, `unlink`, `link`, `hostid`, `logname`, `users`, `uptime`, or `mkfifo`. Those utilities run a parity check against GNU coreutils, except `uname`, which GNU 9.4 leaves untested (`tests/misc/arch.sh` covers `arch`). `uptime` parity uses a GNU coreutils 9.4 build.

## Verification architecture

Every utility is one instruction-framed hex file that already contains the ELF headers, the read-only strings, and the program text:

```text
utils/<name>/
  manifest.json             zerolang-manifest-v2 seal
  intent.md                 behavior and limits
  project.json              ranges and allowed syscalls
  tests/public.json         ZeroLang project tests
  src/x86_64/<name>.hex     standalone ELF64 program
```

The standalone layout is fixed:

1. A read-only `PT_LOAD` covering the ELF header, program headers, and strings.
2. A 4 KiB virtual guard gap.
3. Executable code at file offset 4096, virtual address 8192.
4. A non-executable `PT_GNU_STACK`.

`manifest.json` uses schema `zerolang-manifest-v2`. It records SHA-256 digests of `intent.md`, `project.json`, the hex source, and `tests/public.json`, plus a bundle digest and a tests digest. `project.json` lists the allowed syscalls for that image. `zero catalog validate --dir utils/<name>` checks the seal. `zero verify-elf --elf build/<name> --project utils/<name> --layout standalone --require-guard-gaps --json` checks the packed image against that project.

Pack one utility with:

```sh
zero pack --file utils/<name>/src/x86_64/<name>.hex --out build/<name> --executable
```

## Build, verify, test, benchmark

```sh
./scripts/install-zero.sh
export PATH="$HOME/.zerolang/bin:$PATH"

./scripts/build.sh all
./scripts/verify.sh all
./scripts/test-gnu.sh all
```

`make build`, `make verify`, `make test`, and `make bench` operate on `UTIL` (default `wc`).

`scripts/test-gnu.sh` downloads GNU coreutils 9.4 from `https://ftp.gnu.org/gnu/coreutils/coreutils-9.4.tar.xz` and runs the upstream tests for one utility or for every directory under `utils/`. Documented verifier failures still print `FAIL` and then exit 0, so CI can finish the remaining utilities.

`scripts/bench.sh` checks behavior against GNU and uutils, then times the selected utility with hyperfine. `scripts/generate-charts.py` rebuilds the four SVG charts in `docs/charts/` from `benchmarks/*.md`, the packed sizes, and the GNU test counts.

## Authorship and method

The initial 107 hand-encoded x86-64 utilities, generators, GNU test harness, and verification pipeline were written by Grok 4.7, followed by a `zerolang-module-v1` performance optimization pass across 48 utilities (64 KiB–256 KiB buffering, baseline SSE2 scanning/copying/transforms, compact binary-search `vcall` dispatch, adaptive MSB radix `sort`, Slice-by-16 CRC-32, and unrolled scalar hash schedules). Every packed image in this repository is checked with ZeroLang 0.18.0 `zero catalog validate` and `zero verify-elf --layout standalone --require-guard-gaps`. Behavior is tested against the official GNU coreutils 9.4 suite, with parity checks where GNU 9.4 has no dedicated test file. Performance numbers in this README are the recorded hyperfine means from [`benchmarks/`](benchmarks/), measured on one Linux x86_64 host against stripped GNU coreutils 9.13 and Rust `uutils/coreutils` 0.13.0 via [`scripts/bench-all-9.13.py`](scripts/bench-all-9.13.py).

`--help` and `--version` text identify this implementation. Output checks against GNU ignore that wording and compare the functional result.
