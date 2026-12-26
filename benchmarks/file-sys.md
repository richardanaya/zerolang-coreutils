# File and system utilities

Benchmarks for `mkdir`, `rmdir`, `touch`, `sleep`, `uname`, `readlink`, and `mktemp`.

## Method

- Linux 7.3.10-5-omarchy x86_64
- AMD RYZEN AI MAX+ PRO 395 w/ Radeon 8060S, 32 CPUs
- 98618560 kB RAM
- GNU coreutils 9.13 (`mkdir (GNU coreutils) 9.13`)
- Rust `uutils/coreutils` 0.13.0 (`13,681,760` bytes multi-call musl binary)

## Binary size

| Utility | GNU bytes | ZeroLang bytes | uutils bytes |
| --- | ---: | ---: | ---: |
| mkdir | 56,192 | 7,804 | 13,681,760 |
| rmdir | 52,000 | 6,239 | 13,681,760 |
| touch | 93,120 | 11,941 | 13,681,760 |
| sleep | 51,968 | 6,189 | 13,681,760 |
| uname | 51,936 | 6,391 | 13,681,760 |
| readlink | 64,288 | 7,166 | 13,681,760 |
| mktemp | 52,000 | 7,164 | 13,681,760 |

## Timings

| Utility | Workload | GNU | ZeroLang | uutils |
| --- | --- | ---: | ---: | ---: |
| mkdir | `mkdir -p a/b/c` | 463.7 ± 418.6 µs | 243.9 ± 257.6 µs | 1.2 ± 0.3 ms |
| rmdir | `rmdir -p a/b/c` | 796.9 ± 407.8 µs | 446.6 ± 409.6 µs | 1.2 ± 0.6 ms |
| touch | `touch` existing file | 833.1 ± 185.8 µs | 404.7 ± 39.5 µs | 1.3 ± 0.3 ms |
| sleep | `sleep 0` | 912.9 ± 177.8 µs | 328.3 ± 79.3 µs | 1.7 ± 0.3 ms |
| uname | `uname -a` | 842.9 ± 267.0 µs | 380.0 ± 118.6 µs | 1.3 ± 0.4 ms |
| readlink | `readlink -f` symlink | 867.5 ± 178.8 µs | 432.8 ± 51.1 µs | 979.3 ± 180.3 µs |
| mktemp | `mktemp -u` | 831.4 ± 230.2 µs | 424.0 ± 74.4 µs | 1.1 ± 0.3 ms |
