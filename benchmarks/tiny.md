# Tiny coreutils benchmarks

ZeroLang binaries compared with GNU coreutils 9.13 and Rust uutils/coreutils 0.13.0.
Startup timings use `--version`. `yes` throughput writes 64 MiB through `head -c` to `/dev/null`.
Representative outputs were checked against GNU and uutils before timing. `--help` and `--version` text is implementation-specific and is not part of that check.

- host: Linux 7.3.10-5-omarchy x86_64
- cpu: AMD RYZEN AI MAX+ PRO 395 w/ Radeon 8060S
- cpus: 32
- gnu: basename (GNU coreutils) 9.13
- uutils: basename (uutils coreutils) 0.13.0

| Utility | GNU bytes | ZeroLang bytes |
| --- | ---: | ---: |
| true | 47840 | 4611 |
| false | 47840 | 4611 |
| yes | 52000 | 5677 |
| echo | 51936 | 6463 |
| basename | 51936 | 9709 |
| dirname | 51936 | 7026 |
| printenv | 51936 | 6586 |
| pwd | 52032 | 7164 |
| sync | 52000 | 9052 |
| whoami | 47872 | 6499 |
| nproc | 52064 | 7754 |
| unlink | 47840 | 7602 |
| link | 47840 | 8691 |

uutils `coreutils` multi-call binary: 13681760 bytes.

## Startup

Each command is the utility invoked with `--version`.

### true

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 617.5 ± 125.1 |  |  |
| `ZeroLang` | 242.3 ± 55.8 | -60.8% | (2.5x faster) |
| `uutils` | 779.9 ± 170.0 | +26.3% |  |

### false

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 619.2 ± 203.6 |  |  |
| `ZeroLang` | 188.3 ± 22.4 | -69.6% | (3.3x faster) |
| `uutils` | 873.7 ± 197.5 | +41.1% | (1.4x slower) |

### yes

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 667.7 ± 111.9 |  |  |
| `ZeroLang` | 205.9 ± 44.9 | -69.2% | (3.2x faster) |
| `uutils` | 894.8 ± 178.0 | +34.0% | (1.3x slower) |

### echo

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 636.7 ± 123.2 |  |  |
| `ZeroLang` | 215.8 ± 60.0 | -66.1% | (3.0x faster) |
| `uutils` | 803.9 ± 126.3 | +26.3% |  |

### basename

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 562.3 ± 93.7 |  |  |
| `ZeroLang` | 257.9 ± 69.1 | -54.1% | (2.2x faster) |
| `uutils` | 906.8 ± 139.4 | +61.3% | (1.6x slower) |

### dirname

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 627.5 ± 202.8 |  |  |
| `ZeroLang` | 192.6 ± 38.2 | -69.3% | (3.3x faster) |
| `uutils` | 917.0 ± 234.5 | +46.1% | (1.5x slower) |

### printenv

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 638.8 ± 112.2 |  |  |
| `ZeroLang` | 172.9 ± 23.9 | -72.9% | (3.7x faster) |
| `uutils` | 922.8 ± 142.4 | +44.5% | (1.4x slower) |

### pwd

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 637.1 ± 85.2 |  |  |
| `ZeroLang` | 215.5 ± 65.0 | -66.2% | (3.0x faster) |
| `uutils` | 862.5 ± 123.5 | +35.4% | (1.4x slower) |

### sync

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 616.7 ± 63.1 |  |  |
| `ZeroLang` | 227.2 ± 59.5 | -63.2% | (2.7x faster) |
| `uutils` | 906.2 ± 163.5 | +47.0% | (1.5x slower) |

### whoami

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 621.6 ± 209.0 |  |  |
| `ZeroLang` | 241.6 ± 57.2 | -61.1% | (2.6x faster) |
| `uutils` | 870.8 ± 177.4 | +40.1% | (1.4x slower) |

### nproc

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 648.3 ± 113.9 |  |  |
| `ZeroLang` | 209.8 ± 45.5 | -67.6% | (3.1x faster) |
| `uutils` | 859.9 ± 149.3 | +32.6% | (1.3x slower) |

### unlink

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 621.7 ± 122.3 |  |  |
| `ZeroLang` | 210.7 ± 41.5 | -66.1% | (3.0x faster) |
| `uutils` | 931.4 ± 208.1 | +49.8% | (1.5x slower) |

### link

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 635.6 ± 212.2 |  |  |
| `ZeroLang` | 172.9 ± 30.7 | -72.8% | (3.7x faster) |
| `uutils` | 958.2 ± 258.8 | +50.8% | (1.5x slower) |

## yes throughput, 64 MiB

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 6.3 ± 1.2 |  |  |
| `ZeroLang` | 7.8 ± 2.5 | +23.5% |  |
| `uutils` | 8.8 ± 2.3 | +38.3% | (1.4x slower) |
