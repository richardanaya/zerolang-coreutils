# Text formatting and stream benchmarks

ZeroLang binaries compared with GNU coreutils 9.13 and Rust uutils/coreutils 0.13.0.
Startup timings use `--version`. Throughput uses multi-MiB text inputs.
Outputs were checked against GNU 9.13 before timing, except `shuf`, whose output order is random.

- host: Linux 7.3.10-5-omarchy x86_64
- cpu: AMD RYZEN AI MAX+ PRO 395 w/ Radeon 8060S
- cpus: 32
- gnu: fold (GNU coreutils) 9.13
- uutils: fold (uutils coreutils) 0.13.0

| Utility | GNU bytes | ZeroLang bytes |
| --- | ---: | ---: |
| tee | 52032 | 7908 |
| tail | 93184 | 52009 |
| fold | 56160 | 13973 |
| expand | 56128 | 12621 |
| unexpand | 56128 | 14091 |
| paste | 52000 | 23164 |
| comm | 52000 | 27024 |
| join | 68448 | 34775 |
| fmt | 56128 | 22612 |
| shuf | 68584 | 12815 |

uutils `coreutils` multi-call binary: 13681760 bytes.

## Startup

Each command is the utility invoked with `--version`.

### tee

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 626.0 ± 197.2 |  |  |
| `ZeroLang` | 294.6 ± 118.7 | -52.9% | (2.1x faster) |
| `uutils` | 833.2 ± 273.2 | +33.1% | (1.3x slower) |

### tail

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 722.3 ± 240.4 |  |  |
| `ZeroLang` | 305.1 ± 92.7 | -57.8% | (2.4x faster) |
| `uutils` | 966.7 ± 304.1 | +33.8% | (1.3x slower) |

### fold

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 457.4 ± 39.0 |  |  |
| `ZeroLang` | 176.2 ± 23.3 | -61.5% | (2.6x faster) |
| `uutils` | 775.6 ± 209.9 | +69.6% | (1.7x slower) |

### expand

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 608.2 ± 196.0 |  |  |
| `ZeroLang` | 248.6 ± 46.9 | -59.1% | (2.4x faster) |
| `uutils` | 922.6 ± 250.0 | +51.7% | (1.5x slower) |

### unexpand

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 638.0 ± 219.9 |  |  |
| `ZeroLang` | 224.7 ± 57.1 | -64.8% | (2.8x faster) |
| `uutils` | 956.9 ± 286.0 | +50.0% | (1.5x slower) |

### paste

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 536.6 ± 192.5 |  |  |
| `ZeroLang` | 202.9 ± 52.7 | -62.2% | (2.6x faster) |
| `uutils` | 940.3 ± 304.1 | +75.2% | (1.8x slower) |

### comm

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 758.0 ± 224.7 |  |  |
| `ZeroLang` | 303.6 ± 81.9 | -59.9% | (2.5x faster) |
| `uutils` | 864.2 ± 286.1 | +14.0% |  |

### join

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 628.8 ± 182.5 |  |  |
| `ZeroLang` | 274.0 ± 113.5 | -56.4% | (2.3x faster) |
| `uutils` | 948.3 ± 301.0 | +50.8% | (1.5x slower) |

### fmt

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 645.7 ± 206.0 |  |  |
| `ZeroLang` | 255.3 ± 44.1 | -60.5% | (2.5x faster) |
| `uutils` | 1049.4 ± 303.3 | +62.5% | (1.6x slower) |

### shuf

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 611.6 ± 136.7 |  |  |
| `ZeroLang` | 242.0 ± 61.5 | -60.4% | (2.5x faster) |
| `uutils` | 962.4 ± 384.0 | +57.4% | (1.6x slower) |

## Throughput

`tee`, `tail`, `fold`, `expand`, `unexpand`, and `fmt` read an 8 MiB text file. `paste`, `comm`, and `join` read two sorted files of 200000 lines. `shuf` shuffles the 8 MiB text file.

### tee

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 4.2 ± 0.6 |  |  |
| `ZeroLang` | 3.4 ± 0.6 | -18.9% |  |
| `uutils` | 4.0 ± 0.5 | -3.3% |  |

### tail

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 971.7 ± 367.4 |  |  |
| `ZeroLang` | 555.2 ± 362.9 | -42.9% | (1.8x faster) |
| `uutils` | 1593.4 ± 333.5 | +64.0% | (1.6x slower) |

### fold

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 39.8 ± 1.7 |  |  |
| `ZeroLang` | 2.5 ± 0.3 | -93.8% | (16.0x faster) |
| `uutils` | 10.8 ± 1.1 | -72.8% | (3.7x faster) |

### expand

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 62.3 ± 2.6 |  |  |
| `ZeroLang` | 2.6 ± 0.4 | -95.8% | (23.7x faster) |
| `uutils` | 5.8 ± 0.9 | -90.7% | (10.8x faster) |

### unexpand

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 50.9 ± 8.2 |  |  |
| `ZeroLang` | 2.4 ± 0.3 | -95.3% | (21.4x faster) |
| `uutils` | 7.7 ± 0.3 | -84.9% | (6.6x faster) |

### paste

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 14.1 ± 1.4 |  |  |
| `ZeroLang` | 3.0 ± 0.3 | -78.7% | (4.7x faster) |
| `uutils` | 44.6 ± 1.7 | +216.7% | (3.2x slower) |

### comm

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 54.7 ± 3.6 |  |  |
| `ZeroLang` | 3.9 ± 0.5 | -92.9% | (14.2x faster) |
| `uutils` | 70.8 ± 3.0 | +29.4% |  |

### join

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 71.2 ± 2.5 |  |  |
| `ZeroLang` | 17.2 ± 1.1 | -75.8% | (4.1x faster) |
| `uutils` | 84.0 ± 3.3 | +18.0% |  |

### fmt

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 56.7 ± 2.2 |  |  |
| `ZeroLang` | 38.1 ± 2.4 | -32.9% | (1.5x faster) |
| `uutils` | 134.9 ± 9.7 | +137.7% | (2.4x slower) |

### shuf

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 10.7 ± 2.8 |  |  |
| `ZeroLang` | 9.4 ± 1.1 | -12.5% |  |
| `uutils` | 17.3 ± 2.2 | +61.1% | (1.6x slower) |
