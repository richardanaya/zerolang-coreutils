# Final ten utilities benchmarks

Benchmarks for `csplit`, `date`, `dd`, `kill`, `pinky`, `pr`, `ptx`, `sort`, `stty`, and `who`.

ZeroLang binaries were compared with GNU coreutils 9.13 and Rust `uutils/coreutils` 0.13.0.
Startup timings use `--version`. Bulk throughput is measured for `sort`, `dd`, `csplit`, `pr`, and `ptx`.

- host: Linux 7.3.10-5-omarchy x86_64
- cpu: AMD RYZEN AI MAX+ PRO 395 w/ Radeon 8060S
- cpus: 32
- gnu: sort (GNU coreutils) 9.13
- uutils: sort (uutils coreutils) 0.13.0

| Utility | GNU bytes | ZeroLang bytes |
| --- | ---: | ---: |
| csplit | 64448 | 24020 |
| date | 121824 | 53146 |
| dd | 80872 | 67237 |
| kill | 52456 | 46606 |
| pinky | 60384 | 13090 |
| pr | 101376 | 35162 |
| ptx | 72640 | 33920 |
| sort | 139096 | 51089 |
| stty | 80736 | 50308 |
| who | 76768 | 19724 |

uutils `coreutils` multi-call binary: 13681760 bytes.

## Startup

Each command is the utility invoked with `--version`.

### csplit

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 510.1 ± 56.7 |  |  |
| `ZeroLang` | 167.9 ± 20.8 | -67.1% | (3.0x faster) |
| `uutils` | 919.1 ± 174.7 | +80.2% | (1.8x slower) |

### date

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 569.0 ± 139.4 |  |  |
| `ZeroLang` | 182.9 ± 30.6 | -67.9% | (3.1x faster) |
| `uutils` | 961.7 ± 105.3 | +69.0% | (1.7x slower) |

### dd

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 575.6 ± 153.0 |  |  |
| `ZeroLang` | 172.4 ± 23.5 | -70.0% | (3.3x faster) |
| `uutils` | 889.4 ± 87.7 | +54.5% | (1.5x slower) |

### kill

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 569.8 ± 75.5 |  |  |
| `ZeroLang` | 213.3 ± 68.1 | -62.6% | (2.7x faster) |
| `uutils` | 852.7 ± 132.1 | +49.7% | (1.5x slower) |

### pinky

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 604.6 ± 55.4 |  |  |
| `ZeroLang` | 193.5 ± 32.1 | -68.0% | (3.1x faster) |
| `uutils` | 852.7 ± 141.8 | +41.0% | (1.4x slower) |

### pr

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 594.4 ± 84.2 |  |  |
| `ZeroLang` | 180.3 ± 23.2 | -69.7% | (3.3x faster) |
| `uutils` | 1402.3 ± 213.9 | +135.9% | (2.4x slower) |

### ptx

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 602.2 ± 104.4 |  |  |
| `ZeroLang` | 189.7 ± 22.2 | -68.5% | (3.2x faster) |
| `uutils` | 938.8 ± 110.9 | +55.9% | (1.6x slower) |

### sort

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 564.0 ± 76.8 |  |  |
| `ZeroLang` | 267.9 ± 84.1 | -52.5% | (2.1x faster) |
| `uutils` | 1114.6 ± 220.6 | +97.6% | (2.0x slower) |

### stty

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 640.9 ± 60.1 |  |  |
| `ZeroLang` | 201.5 ± 35.0 | -68.6% | (3.2x faster) |
| `uutils` | 879.4 ± 247.7 | +37.2% | (1.4x slower) |

### who

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 600.3 ± 105.0 |  |  |
| `ZeroLang` | 190.0 ± 32.9 | -68.3% | (3.2x faster) |
| `uutils` | 869.1 ± 122.1 | +44.8% | (1.4x slower) |

## Throughput

`sort` sorts 100,000 lines. `dd` copies 16 MiB with `bs=65536`. `csplit` splits 40,000 lines into 4 files. `pr` paginates 10,000 lines. `ptx` generates a permuted index of 1,000 lines.

### sort

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 12.7 ± 4.1 |  |  |
| `ZeroLang` | 3.9 ± 1.2 | -69.6% | (3.3x faster) |
| `uutils` | 12.3 ± 1.0 | -3.1% |  |

### dd

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 944.9 ± 184.9 |  |  |
| `ZeroLang` | 837.2 ± 197.6 | -11.4% |  |
| `uutils` | 1917.4 ± 469.1 | +102.9% | (2.0x slower) |

### csplit

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 3.6 ± 0.6 |  |  |
| `ZeroLang` | 2.1 ± 0.2 | -40.9% | (1.7x faster) |
| `uutils` | 5.4 ± 0.8 | +48.6% | (1.5x slower) |

### pr

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 3.3 ± 0.6 |  |  |
| `ZeroLang` | 0.9 ± 0.1 | -71.9% | (3.6x faster) |
| `uutils` | 6.6 ± 1.5 | +97.9% | (2.0x slower) |

### ptx

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 1.9 ± 0.3 |  |  |
| `ZeroLang` | 1.1 ± 0.1 | -40.9% | (1.7x faster) |
| `uutils` | 7.2 ± 1.8 | +274.5% | (3.7x slower) |
