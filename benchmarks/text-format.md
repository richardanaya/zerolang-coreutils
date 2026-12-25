# Text formatting and stream benchmarks

ZeroLang binaries compared with GNU coreutils 9.4 and Rust uutils/coreutils 0.13.0. The `shuf` startup and throughput rows were re-measured after the EPIPE fix on the second benchmark host (Linux 7.3 x86_64, AMD Ryzen, GNU coreutils 9.12); the other rows remain from the original host.
Startup timings use `--version`. Throughput uses multi-MiB text inputs.
Outputs were checked against GNU and uutils before timing, except `shuf`, whose output order is random. `shuf` is checked by sorting both outputs and comparing them with the input.

- host: Linux 6.12.120+ x86_64
- cpu: Intel(R) Xeon(R) Processor
- cpus: 4
- gnu: fold (GNU coreutils) 9.4
- uutils: fold (uutils coreutils) 0.13.0

| Utility | GNU bytes | ZeroLang bytes |
| --- | ---: | ---: |
| tee | 39432 | 7908 |
| tail | 64032 | 46202 |
| fold | 35336 | 8154 |
| expand | 35360 | 10745 |
| unexpand | 39456 | 11401 |
| paste | 39336 | 9396 |
| comm | 39440 | 16501 |
| join | 51760 | 54088 |
| fmt | 39432 | 67457 |
| shuf | 47624 | 10929 |

uutils `coreutils` multi-call binary: 13681760 bytes.

## Startup

Each command is the utility invoked with `--version`.

### tee

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 510.4 ± 75.7 |  |  |
| `ZeroLang` | 109.4 ± 38.2 | -78.6% | (4.7x faster) |
| `uutils` | 920.5 ± 108.7 | +80.3% | (1.8x slower) |

### tail

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 514.6 ± 88.4 |  |  |
| `ZeroLang` | 115.0 ± 191.5 | -77.7% | (4.5x faster) |
| `uutils` | 1093.4 ± 269.2 | +112.5% | (2.1x slower) |

### fold

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 518.7 ± 99.5 |  |  |
| `ZeroLang` | 112.7 ± 66.1 | -78.3% | (4.6x faster) |
| `uutils` | 929.0 ± 141.3 | +79.1% | (1.8x slower) |

### expand

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 486.4 ± 63.3 |  |  |
| `ZeroLang` | 106.8 ± 37.2 | -78.0% | (4.6x faster) |
| `uutils` | 896.3 ± 131.3 | +84.3% | (1.8x slower) |

### unexpand

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 490.8 ± 84.0 |  |  |
| `ZeroLang` | 111.9 ± 92.5 | -77.2% | (4.4x faster) |
| `uutils` | 961.6 ± 225.4 | +95.9% | (2.0x slower) |

### paste

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 587.3 ± 250.2 |  |  |
| `ZeroLang` | 114.3 ± 125.3 | -80.5% | (5.1x faster) |
| `uutils` | 896.8 ± 223.4 | +52.7% | (1.5x slower) |

### comm

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 550.3 ± 118.5 |  |  |
| `ZeroLang` | 116.6 ± 42.4 | -78.8% | (4.7x faster) |
| `uutils` | 953.5 ± 213.7 | +73.3% | (1.7x slower) |

### join

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 524.2 ± 290.7 |  |  |
| `ZeroLang` | 115.8 ± 81.0 | -77.9% | (4.5x faster) |
| `uutils` | 987.1 ± 239.3 | +88.3% | (1.9x slower) |

### fmt

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 512.4 ± 191.0 |  |  |
| `ZeroLang` | 113.8 ± 38.9 | -77.8% | (4.5x faster) |
| `uutils` | 1178.8 ± 306.6 | +130.0% | (2.3x slower) |

### shuf

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 293.4 ± 49.6 |  |  |
| `ZeroLang` | 118.8 ± 27.0 | -59.5% | (2.5x faster) |
| `uutils` | 462.5 ± 93.1 | +57.7% | (1.6x slower) |


## Throughput

`tee`, `tail`, `fold`, `expand`, `unexpand`, and `fmt` read an 8 MiB text file. `paste`, `comm`, and `join` read two sorted files of 200000 lines. `shuf` shuffles the 8 MiB text file.

### tee

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 13.1 ± 2.8 |  |  |
| `ZeroLang` | 11.1 ± 1.2 | -15.2% |  |
| `uutils` | 11.0 ± 1.5 | -16.4% |  |

### tail

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 481.2 ± 168.6 |  |  |
| `ZeroLang` | 18302.9 ± 2851.1 | +3703.5% | (38.0x slower) |
| `uutils` | 1232.7 ± 196.9 | +156.2% | (2.6x slower) |

### fold

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 19.1 ± 2.2 |  |  |
| `ZeroLang` | 44.8 ± 4.7 | +134.5% | (2.3x slower) |
| `uutils` | 21.5 ± 2.0 | +12.6% |  |

### expand

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 18.5 ± 1.5 |  |  |
| `ZeroLang` | 890.0 ± 20.9 | +4700.9% | (48.0x slower) |
| `uutils` | 7.4 ± 1.4 | -60.1% | (2.5x faster) |

### unexpand

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 18.5 ± 1.8 |  |  |
| `ZeroLang` | 854.8 ± 8.2 | +4518.6% | (46.2x slower) |
| `uutils` | 11.0 ± 2.1 | -40.4% | (1.7x faster) |

### paste

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 21.5 ± 1.3 |  |  |
| `ZeroLang` | 111.6 ± 3.1 | +419.8% | (5.2x slower) |
| `uutils` | 81.4 ± 5.2 | +278.9% | (3.8x slower) |

### comm

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 82.1 ± 2.1 |  |  |
| `ZeroLang` | 143.4 ± 4.6 | +74.7% | (1.7x slower) |
| `uutils` | 137.1 ± 2.5 | +67.0% | (1.7x slower) |

### join

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 89.7 ± 6.8 |  |  |
| `ZeroLang` | 512.1 ± 32.9 | +471.1% | (5.7x slower) |
| `uutils` | 181.2 ± 24.0 | +102.1% | (2.0x slower) |

### fmt

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 95.9 ± 14.6 |  |  |
| `ZeroLang` | 588.5 ± 25.5 | +513.4% | (6.1x slower) |
| `uutils` | 265.6 ± 25.3 | +176.9% | (2.8x slower) |

### shuf

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 6.8 ± 1.3 |  |  |
| `ZeroLang` | 41.4 ± 2.7 | +511.9% | (6.1x slower) |
| `uutils` | 8.7 ± 1.6 | +29.4% |  |
