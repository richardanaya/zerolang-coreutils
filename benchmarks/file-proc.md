# File, process, and binary utilities

Benchmarks for `env`, `nice`, `nohup`, `timeout`, `truncate`, `ln`, `mkfifo`, `mknod`, `split`, and `od`.

ZeroLang binaries were compared with GNU coreutils 9.4 and Rust `uutils/coreutils` 0.13.0. The `env` startup and `env-run` rows were re-measured after the final fixes on the second benchmark host (Linux 7.3 x86_64, AMD Ryzen, GNU coreutils 9.12); the other rows remain from the original host.
Startup timings use `--version`. Realistic workloads are listed with each utility.
`mkfifo` and `mknod` cannot create special files in a verified ZeroLang image, because the verifier syscall table has no `mknod` or `mknodat`. Those timings measure the failing create path against GNU and uutils success.
`nice` cannot change niceness, because the verifier syscall table has no `setpriority`. The nice workload runs `nice true` after a requested adjustment is diagnosed.

- host: Linux 6.12.120+ x86_64
- cpu: Intel(R) Xeon(R) Processor
- cpus: 4
- gnu: env (GNU coreutils) 9.4
- uutils: env (uutils coreutils) 0.13.0

| Utility | GNU bytes | ZeroLang bytes |
| --- | ---: | ---: |
| env | 48072 | 18268 |
| nice | 35336 | 7889 |
| nohup | 35240 | 7014 |
| timeout | 39880 | 11388 |
| truncate | 39432 | 24264 |
| ln | 55816 | 25644 |
| mkfifo | 43528 | 5522 |
| mknod | 43528 | 5522 |
| split | 56256 | 30209 |
| od | 72200 | 14414 |

uutils `coreutils` multi-call binary: 13681760 bytes.

## env-startup

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 297.5 ± 51.7 |  |  |
| `ZeroLang` | 120.3 ± 24.6 | -59.6% | (2.5x faster) |
| `uutils` | 506.6 ± 93.7 | +70.2% | (1.7x slower) |

## nice-startup

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 425.9 ± 115.5 |  |  |
| `ZeroLang` | 108.3 ± 37.8 | -74.6% | (3.9x faster) |
| `uutils` | 878.8 ± 124.2 | +106.4% | (2.1x slower) |

## nohup-startup

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 421.1 ± 114.1 |  |  |
| `ZeroLang` | 110.0 ± 46.6 | -73.9% | (3.8x faster) |
| `uutils` | 932.8 ± 231.0 | +121.5% | (2.2x slower) |

## timeout-startup

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 424.6 ± 62.8 |  |  |
| `ZeroLang` | 111.6 ± 63.8 | -73.7% | (3.8x faster) |
| `uutils` | 1066.3 ± 239.9 | +151.2% | (2.5x slower) |

## truncate-startup

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 478.6 ± 109.1 |  |  |
| `ZeroLang` | 113.8 ± 41.2 | -76.2% | (4.2x faster) |
| `uutils` | 988.1 ± 145.8 | +106.5% | (2.1x slower) |

## ln-startup

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 428.6 ± 88.0 |  |  |
| `ZeroLang` | 112.9 ± 53.0 | -73.7% | (3.8x faster) |
| `uutils` | 1035.9 ± 223.0 | +141.7% | (2.4x slower) |

## mkfifo-startup

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 557.8 ± 128.7 |  |  |
| `ZeroLang` | 112.3 ± 53.6 | -79.9% | (5.0x faster) |
| `uutils` | 895.6 ± 141.4 | +60.6% | (1.6x slower) |

## mknod-startup

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 546.6 ± 76.4 |  |  |
| `ZeroLang` | 110.5 ± 43.9 | -79.8% | (4.9x faster) |
| `uutils` | 1018.0 ± 151.1 | +86.2% | (1.9x slower) |

## split-startup

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 435.8 ± 57.4 |  |  |
| `ZeroLang` | 110.7 ± 40.3 | -74.6% | (3.9x faster) |
| `uutils` | 1140.6 ± 232.3 | +161.7% | (2.6x slower) |

## od-startup

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 453.6 ± 92.2 |  |  |
| `ZeroLang` | 113.4 ± 49.8 | -75.0% | (4.0x faster) |
| `uutils` | 1141.1 ± 146.5 | +151.6% | (2.5x slower) |

## env-run

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 411.7 ± 81.6 |  |  |
| `ZeroLang` | 266.9 ± 59.7 | -35.2% | (1.5x faster) |
| `uutils` | 687.9 ± 144.5 | +67.1% | (1.7x slower) |

## nice-run

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 714.1 ± 82.5 |  |  |
| `ZeroLang` | 466.6 ± 86.3 | -34.7% | (1.5x faster) |
| `uutils` | 1418.9 ± 272.1 | +98.7% | (2.0x slower) |

## nohup-run

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 990.6 ± 348.4 |  |  |
| `ZeroLang` | 591.3 ± 152.3 | -40.3% | (1.7x faster) |
| `uutils` | 1494.2 ± 384.2 | +50.8% | (1.5x slower) |

## timeout-run

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 1.0 ± 0.1 |  |  |
| `ZeroLang` | 20.5 ± 0.1 | +1922.3% | (20.2x slower) |
| `uutils` | 1.7 ± 0.2 | +66.6% | (1.7x slower) |

## truncate-run

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 425.1 ± 58.4 |  |  |
| `ZeroLang` | 117.6 ± 42.6 | -72.3% | (3.6x faster) |
| `uutils` | 1092.5 ± 222.8 | +157.0% | (2.6x slower) |

## ln-symlink

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 560.8 ± 144.4 |  |  |
| `ZeroLang` | 174.7 ± 84.4 | -68.8% | (3.2x faster) |
| `uutils` | 1276.8 ± 201.2 | +127.7% | (2.3x slower) |

## mkfifo-create

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 610.1 ± 115.4 |  |  |
| `ZeroLang` | 167.0 ± 42.3 | -72.6% | (3.7x faster) |
| `uutils` | 1032.1 ± 157.3 | +69.2% | (1.7x slower) |

## mknod-fifo

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 588.7 ± 85.7 |  |  |
| `ZeroLang` | 139.4 ± 123.6 | -76.3% | (4.2x faster) |
| `uutils` | 1127.0 ± 156.0 | +91.4% | (1.9x slower) |

## split-8MiB

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 2.8 ± 0.3 |  |  |
| `ZeroLang` | 281.1 ± 22.9 | +9817.3% | (99.2x slower) |
| `uutils` | 3.7 ± 0.3 | +30.3% | (1.3x slower) |

## od-1MiB

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 98.2 ± 2.8 |  |  |
| `ZeroLang` | 420.8 ± 21.6 | +328.5% | (4.3x slower) |
| `uutils` | 232.2 ± 8.3 | +136.4% | (2.4x slower) |

