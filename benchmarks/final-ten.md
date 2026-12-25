# Final ten utilities benchmarks

Benchmarks for `csplit`, `date`, `dd`, `kill`, `pinky`, `pr`, `ptx`, `sort`, `stty`, and `who`.

ZeroLang binaries were compared with host GNU coreutils 9.12 and Rust `uutils/coreutils` 0.13.0. `kill` uses the host `/usr/bin/kill`, which is util-linux 2.42.4 on this host, under the same `GNU` label as the benchmark harness.
Startup timings use `--version`. Bulk throughput is measured for `sort`, `dd`, `csplit`, `pr`, and `ptx`.

- host: Linux 7.3.10-5-omarchy x86_64
- cpu: AMD RYZEN AI MAX+ PRO 395 w/ Radeon 8060S
- cpus: 32
- gnu: sort (GNU coreutils) 9.12
- uutils: sort (uutils coreutils) 0.13.0

| Utility | GNU bytes | ZeroLang bytes |
| --- | ---: | ---: |
| csplit | 59704 | 49883 |
| date | 104760 | 53146 |
| dd | 80224 | 67237 |
| kill | 34976 | 46606 |
| pinky | 55608 | 13090 |
| pr | 88440 | 65619 |
| ptx | 67928 | 62024 |
| sort | 129680 | 66792 |
| stty | 71992 | 50308 |
| who | 71992 | 19724 |

uutils `coreutils` multi-call binary: 13681760 bytes.

## Startup

Each command is the utility invoked with `--version`.

### csplit

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 304.1 ± 57.8 |  |  |
| `ZeroLang` | 128.1 ± 35.8 | -57.9% | (2.4x faster) |
| `uutils` | 483.2 ± 118.3 | +58.9% | (1.6x slower) |

### date

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 307.7 ± 65.8 |  |  |
| `ZeroLang` | 125.0 ± 30.5 | -59.4% | (2.5x faster) |
| `uutils` | 531.3 ± 107.9 | +72.7% | (1.7x slower) |

### dd

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 323.2 ± 74.9 |  |  |
| `ZeroLang` | 122.5 ± 27.4 | -62.1% | (2.6x faster) |
| `uutils` | 500.7 ± 106.0 | +54.9% | (1.5x slower) |

### kill

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 281.3 ± 51.2 |  |  |
| `ZeroLang` | 116.7 ± 27.2 | -58.5% | (2.4x faster) |
| `uutils` | 460.9 ± 103.7 | +63.8% | (1.6x slower) |

### pinky

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 310.8 ± 64.5 |  |  |
| `ZeroLang` | 127.5 ± 40.3 | -59.0% | (2.4x faster) |
| `uutils` | 446.0 ± 93.6 | +43.5% | (1.4x slower) |

### pr

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 305.3 ± 64.9 |  |  |
| `ZeroLang` | 134.3 ± 42.8 | -56.0% | (2.3x faster) |
| `uutils` | 780.9 ± 148.9 | +155.7% | (2.6x slower) |

### ptx

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 304.3 ± 64.6 |  |  |
| `ZeroLang` | 134.5 ± 41.0 | -55.8% | (2.3x faster) |
| `uutils` | 499.6 ± 107.0 | +64.2% | (1.6x slower) |

### sort

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 341.8 ± 74.2 |  |  |
| `ZeroLang` | 124.2 ± 32.6 | -63.7% | (2.8x faster) |
| `uutils` | 568.1 ± 119.7 | +66.2% | (1.7x slower) |

### stty

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 296.2 ± 55.3 |  |  |
| `ZeroLang` | 118.6 ± 26.8 | -60.0% | (2.5x faster) |
| `uutils` | 445.6 ± 101.8 | +50.4% | (1.5x slower) |

### who

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 295.4 ± 59.4 |  |  |
| `ZeroLang` | 118.9 ± 29.2 | -59.7% | (2.5x faster) |
| `uutils` | 464.9 ± 90.2 | +57.3% | (1.6x slower) |

## Throughput

`sort` sorts 100,000 lines. `dd` copies 16 MiB with `bs=65536`. `csplit` splits 40,000 lines into 4 files. `pr` paginates 10,000 lines. `ptx` generates a permuted index of 1,000 lines.

### sort

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 58.2 ± 2.0 |  |  |
| `ZeroLang` | 26.2 ± 1.4 | -54.9% | (2.2x faster) |
| `uutils` | 60.6 ± 4.0 | +4.2% |  |

### dd

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 618.8 ± 209.1 |  |  |
| `ZeroLang` | 460.2 ± 206.0 | -25.6% |  |
| `uutils` | 1131.3 ± 248.2 | +82.8% | (1.8x slower) |

### csplit

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 898.6 ± 185.4 |  |  |
| `ZeroLang` | 3185.1 ± 240.1 | +254.5% | (3.5x slower) |
| `uutils` | 2886.7 ± 252.4 | +221.3% | (3.2x slower) |

### pr

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 2.5 ± 0.3 |  |  |
| `ZeroLang` | 55.1 ± 1.6 | +2113.2% | (22.1x slower) |
| `uutils` | 4.4 ± 0.4 | +78.3% | (1.8x slower) |

### ptx

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 1.1 ± 0.2 |  |  |
| `ZeroLang` | 18.3 ± 0.9 | +1538.9% | (16.4x slower) |
| `uutils` | 5.4 ± 0.7 | +384.3% | (4.8x slower) |
