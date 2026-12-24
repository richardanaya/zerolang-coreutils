# File and system utilities

Benchmarks for `mkdir`, `rmdir`, `touch`, `sleep`, `uname`, `readlink`, and `mktemp`.

Each ZeroLang binary was checked against GNU coreutils 9.4 before timing. `scripts/bench.sh` records the same comparison against Rust `uutils/coreutils` 0.13.0.

## Method

Machine:

- Linux 6.12.120+ x86_64
- Intel(R) Xeon(R) Processor, 4 CPUs
- 16387336 kB RAM

Versions:

- GNU coreutils 9.4 (`/usr/bin/<util>`)
- Rust `uutils/coreutils` 0.13.0, musl release binary, invoked as `coreutils <util>`
- ZeroLang `zerolang-coreutils` 0.1.0

Timings are hyperfine means with 2 warmup runs and at least 8 measured runs.

Workloads:

- `mkdir -p` on a fresh `a/b/c` path
- `rmdir -p a/b/c` after recreating that chain. The timed command changes into the prepared directory first, because GNU `rmdir -p` on an absolute path keeps removing ancestors and exits 1 when a parent is not empty.
- `touch` of an existing file
- `sleep 0`
- `uname -a`
- `readlink -f` of a symlink
- `mktemp -u` with template `bench.XXXXXX`

ZeroLang output matched GNU for every check. uutils `uname -a` printed `Linux cursor 6.12.120+ #1 SMP PREEMPT_DYNAMIC Wed Dec 23 00:59:52 UTC 2026 x86_64 Linux`, while GNU and ZeroLang printed the processor, hardware platform, and operating system fields as well. uutils was still timed. `mktemp -u` names are random, so the check required a matching template shape and confirmed that `-u` did not create the path.

## Binary size

| Utility | GNU bytes | ZeroLang bytes | uutils bytes |
| --- | ---: | ---: | ---: |
| mkdir | 76,296 | 7,804 | 13,681,760 |
| rmdir | 47,528 | 6,239 | 13,681,760 |
| touch | 96,776 | 11,941 | 13,681,760 |
| sleep | 35,336 | 6,189 | 13,681,760 |
| uname | 35,336 | 6,391 | 13,681,760 |
| readlink | 43,432 | 7,166 | 13,681,760 |
| mktemp | 35,336 | 7,164 | 13,681,760 |

The uutils size is the whole multi-call `coreutils` binary.

## Timings

| Workload | GNU | ZeroLang | uutils |
| --- | ---: | ---: | ---: |
| `mkdir -p a/b/c` | 624.8 ± 170.3 µs | 139.2 ± 75.7 µs | 1070.7 ± 205.7 µs |
| `rmdir -p a/b/c` | 616.3 ± 159.2 µs | 265.8 ± 179.6 µs | 1228.7 ± 316.9 µs |
| `touch` existing file | 442.2 ± 128.9 µs | 116.6 ± 43.0 µs | 1017.0 ± 210.5 µs |
| `sleep 0` | 475.5 ± 71.9 µs | 166.1 ± 61.5 µs | 1050.3 ± 367.3 µs |
| `uname -a` | 483.6 ± 141.6 µs | 125.3 ± 50.3 µs | 1183.9 ± 313.2 µs |
| `readlink -f` | 493.7 ± 147.7 µs | 129.9 ± 51.4 µs | 1263.8 ± 254.7 µs |
| `mktemp -u` | 502.6 ± 110.2 µs | 117.2 ± 50.3 µs | 1056.1 ± 190.0 µs |

On this run, ZeroLang was faster than GNU and uutils for every workload in this batch. The `rmdir` means include the `cd` used to keep `rmdir -p` on a relative path.