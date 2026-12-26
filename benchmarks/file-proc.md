# File, process, and binary utilities

Benchmarks for `env`, `nice`, `nohup`, `timeout`, `truncate`, `ln`, `mkfifo`, `mknod`, `split`, and `od`.

ZeroLang binaries were compared with GNU coreutils 9.13 and Rust `uutils/coreutils` 0.13.0.
Startup timings use `--version`. Realistic workloads are listed with each utility.
`mkfifo` and `mknod` cannot create special files in a verified ZeroLang image, because the verifier syscall table has no `mknod` or `mknodat`. Those timings measure the failing create path against GNU and uutils success.
`nice` cannot change niceness, because the verifier syscall table has no `setpriority`. The nice workload runs `nice true`.

- host: Linux 7.3.10-5-omarchy x86_64
- cpu: AMD RYZEN AI MAX+ PRO 395 w/ Radeon 8060S
- cpus: 32
- gnu: env (GNU coreutils) 9.13
- uutils: env (uutils coreutils) 0.13.0

| Utility | GNU bytes | ZeroLang bytes |
| --- | ---: | ---: |
| env | 77224 | 18268 |
| nice | 51968 | 7889 |
| nohup | 52000 | 7014 |
| timeout | 56680 | 11553 |
| truncate | 52000 | 24264 |
| ln | 84968 | 25644 |
| mkfifo | 52000 | 5522 |
| mknod | 56096 | 5522 |
| split | 77384 | 30903 |
| od | 93152 | 23186 |

uutils `coreutils` multi-call binary: 13681760 bytes.

## env-startup

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 749.4 ± 215.1 |  |  |
| `ZeroLang` | 337.7 ± 76.6 | -54.9% | (2.2x faster) |
| `uutils` | 1125.1 ± 280.0 | +50.1% | (1.5x slower) |

## nice-startup

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 698.0 ± 215.8 |  |  |
| `ZeroLang` | 263.1 ± 95.0 | -62.3% | (2.7x faster) |
| `uutils` | 869.6 ± 205.4 | +24.6% |  |

## nohup-startup

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 707.3 ± 229.7 |  |  |
| `ZeroLang` | 300.0 ± 141.2 | -57.6% | (2.4x faster) |
| `uutils` | 938.4 ± 356.0 | +32.7% | (1.3x slower) |

## timeout-startup

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 773.4 ± 255.0 |  |  |
| `ZeroLang` | 240.7 ± 82.3 | -68.9% | (3.2x faster) |
| `uutils` | 952.9 ± 265.3 | +23.2% |  |

## truncate-startup

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 640.0 ± 207.2 |  |  |
| `ZeroLang` | 242.3 ± 85.9 | -62.1% | (2.6x faster) |
| `uutils` | 876.4 ± 242.4 | +36.9% | (1.4x slower) |

## ln-startup

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 648.1 ± 234.3 |  |  |
| `ZeroLang` | 275.7 ± 73.9 | -57.5% | (2.4x faster) |
| `uutils` | 1092.4 ± 357.1 | +68.5% | (1.7x slower) |

## mkfifo-startup

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 719.5 ± 224.3 |  |  |
| `ZeroLang` | 285.5 ± 87.5 | -60.3% | (2.5x faster) |
| `uutils` | 984.6 ± 243.7 | +36.9% | (1.4x slower) |

## mknod-startup

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 533.4 ± 180.6 |  |  |
| `ZeroLang` | 277.2 ± 53.0 | -48.0% | (1.9x faster) |
| `uutils` | 935.8 ± 320.8 | +75.4% | (1.8x slower) |

## split-startup

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 614.8 ± 223.1 |  |  |
| `ZeroLang` | 210.9 ± 63.4 | -65.7% | (2.9x faster) |
| `uutils` | 1019.0 ± 281.1 | +65.8% | (1.7x slower) |

## od-startup

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 577.8 ± 161.3 |  |  |
| `ZeroLang` | 229.0 ± 38.1 | -60.4% | (2.5x faster) |
| `uutils` | 1000.5 ± 331.1 | +73.1% | (1.7x slower) |

## env-run

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 961.2 ± 316.2 |  |  |
| `ZeroLang` | 498.7 ± 151.7 | -48.1% | (1.9x faster) |
| `uutils` | 1506.6 ± 322.5 | +56.7% | (1.6x slower) |

## nice-run

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 987.7 ± 254.2 |  |  |
| `ZeroLang` | 565.3 ± 204.8 | -42.8% | (1.7x faster) |
| `uutils` | 1044.2 ± 250.4 | +5.7% |  |

## nohup-run

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 1.6 ± 0.7 |  |  |
| `ZeroLang` | 1.1 ± 0.4 | -33.4% | (1.5x faster) |
| `uutils` | 2.0 ± 0.3 | +27.4% |  |

## timeout-run

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 1.6 ± 0.4 |  |  |
| `ZeroLang` | 0.9 ± 0.2 | -39.5% | (1.7x faster) |
| `uutils` | 1.9 ± 0.4 | +21.9% |  |

## truncate-run

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 700.0 ± 202.8 |  |  |
| `ZeroLang` | 265.2 ± 57.2 | -62.1% | (2.6x faster) |
| `uutils` | 1116.3 ± 236.3 | +59.5% | (1.6x slower) |

## ln-symlink

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 842.9 ± 376.0 |  |  |
| `ZeroLang` | 440.4 ± 121.3 | -47.7% | (1.9x faster) |
| `uutils` | 1344.3 ± 394.8 | +59.5% | (1.6x slower) |

## mkfifo-create

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 443.9 ± 473.0 |  |  |
| `ZeroLang` | 121.9 ± 141.0 | -72.5% | (3.6x faster) |
| `uutils` | 871.5 ± 435.0 | +96.3% | (2.0x slower) |

## mknod-fifo

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 230.9 ± 215.0 |  |  |
| `ZeroLang` | 162.8 ± 289.5 | -29.5% |  |
| `uutils` | 1034.1 ± 393.4 | +347.8% | (4.5x slower) |

## split-8MiB

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 4.0 ± 0.7 |  |  |
| `ZeroLang` | 3.2 ± 0.6 | -20.6% |  |
| `uutils` | 5.6 ± 0.9 | +41.0% | (1.4x slower) |

## od-1MiB

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 62.8 ± 2.8 |  |  |
| `ZeroLang` | 1.2 ± 0.3 | -98.0% | (51.1x faster) |
| `uutils` | 119.4 ± 9.2 | +90.2% | (1.9x slower) |
