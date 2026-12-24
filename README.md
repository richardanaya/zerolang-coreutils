# zerolang-coreutils

Grok 4.7 wrote 71 verified Linux x86-64 coreutils in [ZeroLang](https://github.com/vercel-labs/zerolang). Each utility is a standalone static PIE ELF assembled from hand-encoded machine code, packed with `zero pack`, and checked with `zero catalog validate` and `zero verify-elf`. On the recorded `--version` runs, those binaries start in 106.8–156.3 µs: 3.3×–7.3× faster than GNU coreutils 9.4 and 6.7×–10.4× faster than Rust uutils 0.13.0. Against the official GNU coreutils 9.4 suite they pass 200 of 204 runnable tests. The four failures mark the ZeroLang 0.17.0 syscall wall.

That combination is the point of the repository. A systems engineer can see how far a verified, libc-free Unix userland can go, and exactly where the verifier, the ISA subset, and unbuffered syscalls stop it.

## Scorecard

| Measure | Result |
| --- | --- |
| Utilities | 71, each under `utils/<name>/` |
| Author | Grok 4.7 wrote the machine code, test harness, benchmarks, and verification pipeline |
| Toolchain | ZeroLang 0.17.0 (`zero pack`, `zero catalog validate`, `zero verify-elf`) |
| GNU coreutils 9.4 tests | 200 pass, 4 fail, 29 skip (200/204 runnable) |
| `--version` startup | ZeroLang 106.8–156.3 µs across 53 utilities |
| Packed size | 4,611–67,457 bytes; 51 images are 5–20 KB |
| Comparison targets | GNU coreutils 9.4 and Rust `uutils/coreutils` 0.13.0 |

![GNU coreutils 9.4 test scorecard](docs/charts/gnu-scorecard.svg)

The four GNU failures are `env-signal-handler.sh`, `nice.sh`, `mknod.sh`, and the `mkfifo` parity check. Each one needs a syscall that ZeroLang 0.17.0 refuses to admit into a verified image. The [wall section](#where-zerolang-hits-the-wall-and-why-its-interesting) names the missing calls and the workarounds that kept other utilities passing.

Reproduce the charts from the recorded tables:

```sh
python3 scripts/generate-charts.py
```

## Performance versus GNU 9.4 and Rust uutils 0.13.0

Timings are hyperfine means from Linux 6.12.120+ x86_64, Intel Xeon, 4 CPUs, 16,387,336 kB RAM. GNU is `/usr/bin/<util>` coreutils 9.4, except `uptime`, which uses a local GNU coreutils 9.4 build because this host’s `/usr/bin/uptime` is procps-ng. uutils is the 0.13.0 musl multi-call binary, invoked as `coreutils <util>`. Full per-batch tables live in [`benchmarks/`](benchmarks/).

### Startup latency

ZeroLang wins startup because each program is a tiny static ELF. The kernel maps the image and jumps to the entry point, skipping the dynamic linker, libc constructors, and multi-call applet dispatch.

![Startup latency for --version](docs/charts/startup-latency.svg)

Across the 53 utilities whose benchmarks time `--version`:

| Implementation | Minimum | Median | Maximum |
| --- | ---: | ---: | ---: |
| ZeroLang | 106.8 µs (`arch`, `expand`) | 122.8 µs | 156.3 µs (`cksum`) |
| GNU coreutils 9.4 | 421.1 µs (`nohup`) | 518.7 µs | 962.9 µs (`sha512sum`) |
| Rust uutils 0.13.0 | 840.1 µs (`realpath`) | 987.1 µs | 1,247.6 µs (`cksum`) |

ZeroLang was faster than both GNU and uutils on every one of those 53 runs. The geometric-mean speedup is 4.4× versus GNU and 8.1× versus uutils. The slowest ZeroLang `--version` relative to GNU is `hostid` at 3.3× (140.6 µs versus 462.8 µs). The fastest is `sha512sum` at 7.3× (132.2 µs versus 962.9 µs). Versus uutils the range is 6.7× (`hostid`) to 10.4× (`fmt`, 113.8 µs versus 1,178.8 µs).

Eighteen utilities used a different startup workload, so they stay out of that chart:

- `wc` timed a two-line file: GNU 625.2 ± 165.1 µs, ZeroLang 160.2 ± 66.3 µs, uutils 1,250.2 ± 208.3 µs.
- The file-sys batch timed real work such as `touch` of an existing file (GNU 442.2 µs, ZeroLang 116.6 µs, uutils 1,017.0 µs) and `rmdir -p a/b/c` (GNU 616.3 µs, ZeroLang 265.8 µs, uutils 1,228.7 µs). See [`benchmarks/file-sys.md`](benchmarks/file-sys.md).
- The text-stream batch wrapped startup in a small shell so quoting stayed exact. Those ZeroLang means sit at 473.6–532.6 µs, still ahead of GNU 747.6–839.4 µs and uutils 1,362.8–1,562.5 µs. See [`benchmarks/text-stream.md`](benchmarks/text-stream.md).

### Binary size

![Packed binary size versus GNU](docs/charts/binary-size.svg)

Packed ZeroLang images run from 4,611 bytes (`true`, `false`) to 67,457 bytes (`fmt`). Fifty-one of the 71 images are between 5,000 and 20,000 bytes. GNU coreutils 9.4 single-utility binaries on this host run from 26,936 bytes (`true`, `false`) to 104,984 bytes (`cksum`) and load glibc at runtime. The uutils comparison binary is the 13,681,760-byte multi-call `coreutils` release, which is how that build ships every applet.

Eight ZeroLang images are larger than the matching GNU binary, because the hash and join/format implementations carry their tables and scalar loops in the ELF itself:

| Utility | ZeroLang bytes | GNU bytes |
| --- | ---: | ---: |
| sha1sum | 49,732 | 39,336 |
| sha384sum | 50,324 | 39,336 |
| sha512sum | 50,324 | 39,336 |
| md5sum | 50,500 | 39,336 |
| sha224sum | 50,500 | 39,336 |
| sha256sum | 50,500 | 39,336 |
| join | 54,088 | 51,760 |
| fmt | 67,457 | 39,432 |

`shuf` packs to 10,929 bytes after the EPIPE fix. [`benchmarks/text-format.md`](benchmarks/text-format.md) recorded 10,679 bytes from the pre-fix image.

### Bulk throughput

Startup and size are the easy wins. Bulk throughput is the tradeoff. Buffered streaming stays close to GNU. Scalar hashing, byte-at-a-time column tracking, and unbuffered writes fall behind.

![Throughput ratio versus GNU coreutils 9.4](docs/charts/throughput-ratio.svg)

Fast zone, same input as GNU:

| Workload | GNU | ZeroLang | uutils | ZeroLang vs GNU |
| --- | ---: | ---: | ---: | --- |
| `wc -c` on 32 MiB text | 586.7 ± 169.7 µs | 153.8 ± 53.0 µs | 1,259.6 ± 232.3 µs | 3.8× faster |
| `truncate -s 0` | 425.1 ± 58.4 µs | 117.6 ± 42.6 µs | 1,092.5 ± 222.8 µs | 3.6× faster |
| `ln -sfn` | 560.8 ± 144.4 µs | 174.7 ± 84.4 µs | 1,276.8 ± 201.2 µs | 3.2× faster |
| `head -c` first 16 MiB | 3.1 ± 0.3 ms | 1.9 ± 0.2 ms | 2.1 ± 0.3 ms | 1.6× faster |
| `env true` | 740.1 ± 105.7 µs | 483.3 ± 95.6 µs | 1,512.0 ± 117.8 µs | 1.5× faster |
| `tee` of 8 MiB text | 13.1 ± 2.8 ms | 11.1 ± 1.2 ms | 11.0 ± 1.5 ms | 15.2% faster |
| `sum` of 16 MiB | 31.6 ± 0.9 ms | 30.3 ± 0.4 ms | 16.1 ± 1.3 ms | 4.1% faster |
| `yes` 64 MiB through `head -c` | 42.9 ± 8.9 ms | 42.0 ± 7.4 ms | 16.5 ± 2.7 ms | 2.3% faster |
| `cat` copy 32 MiB text | 3.4 ± 0.3 ms | 3.7 ± 0.7 ms | 2.8 ± 0.4 ms | close to GNU |

Slow zone, same input as GNU:

| Workload | GNU | ZeroLang | Published factor |
| --- | ---: | ---: | --- |
| `comm` on two 200,000-line files | 82.1 ± 2.1 ms | 143.4 ± 4.6 ms | 1.7× slower |
| `fold` of 8 MiB text | 19.1 ± 2.2 ms | 44.8 ± 4.7 ms | 2.3× slower |
| `sha512sum` of 16 MiB | 32.7 ± 4.6 ms | 91.5 ± 9.1 ms | 2.8× slower |
| `od -An -tx1` of 1 MiB | 98.2 ± 2.8 ms | 420.8 ± 21.6 ms | 4.3× slower |
| `shuf` of 8 MiB text | 15.5 ± 3.8 ms | 65.8 ± 3.5 ms | 4.3× slower |
| `paste` of two 200,000-line files | 21.5 ± 1.3 ms | 111.6 ± 3.1 ms | 5.2× slower |
| `join` of two 200,000-line files | 89.7 ± 6.8 ms | 512.1 ± 32.9 ms | 5.7× slower |
| `fmt` of 8 MiB text | 95.9 ± 14.6 ms | 588.5 ± 25.5 ms | 6.1× slower |
| `sha256sum` of 16 MiB | 15.1 ± 0.7 ms | 141.4 ± 6.3 ms | 9.4× slower |
| `tail` of 8 MiB text | 481.2 ± 168.6 µs | 18,302.9 ± 2,851.1 µs | 38.0× slower |
| `unexpand` of 8 MiB text | 18.5 ± 1.8 ms | 854.8 ± 8.2 ms | 46.2× slower |
| `expand` of 8 MiB text | 18.5 ± 1.5 ms | 890.0 ± 20.9 ms | 48.0× slower |
| `split -b 1MiB` of 8 MiB | 2.8 ± 0.3 ms | 281.1 ± 22.9 ms | 99.2× slower |
| `basenc --base64` of 16 MiB | 21.3 ± 5.7 ms | 7,093.1 ± 266.1 ms | 332.6× slower |

`tee` stays within 15.2% of GNU because it copies buffered chunks. `basenc` takes 7.1 s on the same class of 16 MiB job because it reads and writes one byte per syscall. That 332.6× gap is the clearest measurement in the repository of syscall overhead with no buffer.

`timeout 1 true` is a separate case: GNU 1.0 ± 0.1 ms, ZeroLang 20.5 ± 0.1 ms, uutils 1.7 ± 0.2 ms. ZeroLang returns when `true` exits; the extra time is the `wait4` / `clock_gettime` poll loop. `mkfifo` and `mknod` create timings in [`benchmarks/file-proc.md`](benchmarks/file-proc.md) measure the failing path: the verified image exits 1 and creates no node.

Per-batch sources:

- [`benchmarks/tiny.md`](benchmarks/tiny.md)
- [`benchmarks/file-sys.md`](benchmarks/file-sys.md)
- [`benchmarks/text-stream.md`](benchmarks/text-stream.md)
- [`benchmarks/sys-identity.md`](benchmarks/sys-identity.md)
- [`benchmarks/checksum-encoding.md`](benchmarks/checksum-encoding.md)
- [`benchmarks/file-proc.md`](benchmarks/file-proc.md)
- [`benchmarks/text-format.md`](benchmarks/text-format.md)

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
- **Scalar loops.** Hash and checksum inner loops use general-purpose registers. AVX2 and SHA-NI stay unused. `wc -l` uses an SSE2 newline scan and still trailed GNU on 32 MiB text (10.8 ± 1.0 ms versus 7.1 ± 0.8 ms).

That tax shows up as the hash slowdowns above: `sha256sum` 15.1 ms versus 141.4 ms on 16 MiB, `cksum` 5.7 ms versus 52.2 ms (9.1× slower). `sum` stays close to GNU because its BSD/SysV checksum is a tight scalar add over a buffered read.

`basenc` is the cautionary tale. The 16 MiB `--base64` encode took 7,093.1 ± 266.1 ms against GNU 21.3 ± 5.7 ms, a published 332.6× slowdown. The encoder issues one `read` and one `write` per byte. `base64` and `base32` on 32 MiB show the same pattern at 49×–50× slower than GNU (1,588.3 ms and 1,832.2 ms). Buffering is the difference between `tee` at 11.1 ms and `basenc` at 7.1 s.

`expand` and `unexpand` update the column one byte at a time, which is why an 8 MiB file takes 890.0 ms and 854.8 ms against GNU’s 18.5 ms. `split -b 1MiB` of 8 MiB takes 281.1 ms against GNU’s 2.8 ms.

### War stories from the GNU suite

Three bugs were ordinary Unix bugs, found because the GNU tests actually ran.

- **`cat -v` and `cat-buf.sh`.** The first `cat` wrote processed output one byte at a time. `cat-buf.sh` expects each transformed chunk in one `write`. Buffering the processed output made that test pass. Plain `cat` copy of 32 MiB stays close to GNU (3.7 ms versus 3.4 ms).
- **`shuf --repeat | head`.** `shuf --repeat` without `-n` kept writing after `head` closed the pipe. With `SIGPIPE` ignored, `write` returned `EPIPE` and the loop continued, so GNU `shuf.sh` hung. The fix exits when `write` fails. `shuf.sh` now passes; `shuf-reservoir.sh` is skipped by GNU as expensive.
- **`hostid` rotate width.** The address path reversed four IPv4 bytes with 64-bit shifts, then rotated 16 bits. High bits left by those shifts fell back into the identifier. Clearing bits above bit 31 before the rotate restored parity with GNU `gethostid`.

## The 71 utilities

Each name is a directory under `utils/`.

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

Grok 4.7 wrote all 71 hand-encoded x86-64 utilities, the generators under `scripts/`, the GNU test harness, the hyperfine benchmarks, and this verification pipeline. Every packed image in this repository is checked with ZeroLang 0.17.0 `zero catalog validate` and `zero verify-elf --layout standalone --require-guard-gaps`. Behavior is tested against the official GNU coreutils 9.4 suite, with parity checks where GNU 9.4 has no dedicated test file. Performance numbers in this README are the recorded hyperfine means from those benchmark files, measured against GNU coreutils 9.4 and Rust uutils 0.13.0 on the machine listed above.

`--help` and `--version` text identify this implementation. Output checks against GNU ignore that wording and compare the functional result.
