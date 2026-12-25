# Final ten utilities benchmarks

Benchmarks for `csplit`, `date`, `dd`, `kill`, `pinky`, `pr`, `ptx`, `sort`, `stty`, and `who`.

ZeroLang binaries were compared with host GNU coreutils 9.12 and Rust `uutils/coreutils` 0.13.0.
Startup timings use `--version`. Bulk throughput is measured for `sort`, `dd`, `csplit`, `pr`, and `ptx`.

- host: Linux 7.3.10-5-omarchy x86_64
- cpu: AMD RYZEN AI MAX+ PRO 395 w/ Radeon 8060S
- cpus: 32
- gnu: sort (GNU coreutils) 9.12
- uutils: sort (uutils coreutils) 0.13.0

| Utility | GNU bytes | ZeroLang bytes |
| --- | ---: | ---: |
| csplit | 59704 | 26119 |
| date | 104760 | 43261 |
| dd | 80224 | 37137 |
| kill | 34976 | 27974 |
| pinky | 55608 | 13090 |
| pr | 88440 | 27928 |
| ptx | 67928 | 20577 |
| sort | 129680 | 39339 |
| stty | 71992 | 37276 |
| who | 71992 | 19724 |

uutils `coreutils` multi-call binary: 13681760 bytes.

## Startup

Each command is the utility invoked with `--version`.

### csplit

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 345.4 ± 104.1 |  |  |
| `ZeroLang` | 123.8 ± 57.1 | -64.1% | (2.8x faster) |
| `uutils` | 442.1 ± 79.7 | +28.0% |  |

### date

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 280.6 ± 41.8 |  |  |
| `ZeroLang` | 119.0 ± 22.0 | -57.6% | (2.4x faster) |
| `uutils` | 485.1 ± 74.8 | +72.9% | (1.7x slower) |

### dd

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 277.2 ± 39.6 |  |  |
| `ZeroLang` | 121.5 ± 23.8 | -56.2% | (2.3x faster) |
| `uutils` | 474.6 ± 86.8 | +71.2% | (1.7x slower) |

### kill

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 268.3 ± 40.3 |  |  |
| `ZeroLang` | 115.4 ± 20.1 | -57.0% | (2.3x faster) |
| `uutils` | 416.1 ± 71.7 | +55.1% | (1.6x slower) |

### pinky

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 275.4 ± 33.3 |  |  |
| `ZeroLang` | 115.5 ± 20.7 | -58.0% | (2.4x faster) |
| `uutils` | 428.4 ± 65.8 | +55.6% | (1.6x slower) |

### pr

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 277.1 ± 37.8 |  |  |
| `ZeroLang` | 118.0 ± 20.3 | -57.4% | (2.3x faster) |
| `uutils` | 684.3 ± 92.5 | +147.0% | (2.5x slower) |

### ptx

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 276.6 ± 41.6 |  |  |
| `ZeroLang` | 117.6 ± 21.0 | -57.5% | (2.4x faster) |
| `uutils` | 438.0 ± 69.7 | +58.4% | (1.6x slower) |

### sort

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 296.9 ± 48.0 |  |  |
| `ZeroLang` | 119.5 ± 20.5 | -59.7% | (2.5x faster) |
| `uutils` | 507.0 ± 70.5 | +70.8% | (1.7x slower) |

### stty

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 277.3 ± 43.3 |  |  |
| `ZeroLang` | 115.6 ± 20.6 | -58.3% | (2.4x faster) |
| `uutils` | 419.7 ± 88.8 | +51.4% | (1.5x slower) |

### who

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 276.7 ± 38.7 |  |  |
| `ZeroLang` | 114.8 ± 20.7 | -58.5% | (2.4x faster) |
| `uutils` | 437.8 ± 72.5 | +58.3% | (1.6x slower) |

## Throughput

`sort` sorts 100,000 lines. `dd` copies 16 MiB with `bs=65536`. `csplit` splits 40,000 lines into 4 files. `pr` paginates 10,000 lines. `ptx` generates a permuted index of 1,000 lines.

### sort

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 56.2 ± 2.4 |  |  |
| `ZeroLang` | 85.8 ± 3.0 | +52.7% | (1.5x slower) |
| `uutils` | 57.3 ± 2.7 | +2.0% |  |

### dd

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 514.7 ± 104.5 |  |  |
| `ZeroLang` | 362.5 ± 91.7 | -29.6% |  |
| `uutils` | 1001.6 ± 132.0 | +94.6% | (1.9x slower) |

### csplit

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 1.7 ± 0.3 |  |  |
| `ZeroLang` | 23.6 ± 1.1 | +1258.6% | (13.6x slower) |
| `uutils` | 3.9 ± 0.3 | +121.9% | (2.2x slower) |

### pr

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 2.3 ± 0.3 |  |  |
| `ZeroLang` | 3.2 ± 0.3 | +37.9% | (1.4x slower) |
| `uutils` | 4.1 ± 0.4 | +75.8% | (1.8x slower) |

### ptx

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 1.1 ± 0.2 |  |  |
| `ZeroLang` | 30.0 ± 1.0 | +2753.4% | (28.5x slower) |
| `uutils` | 5.0 ± 0.6 | +372.3% | (4.7x slower) |

