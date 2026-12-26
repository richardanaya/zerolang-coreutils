# File and directory utilities

Benchmarks for `ls`, `dir`, `vdir`, `cp`, `mv`, `rm`, `install`, `stat`, and `shred`.

ZeroLang binaries were compared with GNU coreutils 9.13 and Rust `uutils/coreutils` 0.13.0.
Startup timings use `--version`. Realistic workloads are listed with each utility.

- host: Linux 7.3.10-5-omarchy x86_64
- cpu: AMD RYZEN AI MAX+ PRO 395 w/ Radeon 8060S
- cpus: 32
- gnu: ls (GNU coreutils) 9.13
- uutils: ls (uutils coreutils) 0.13.0

| Utility | GNU bytes | ZeroLang bytes |
| --- | ---: | ---: |
| ls | 175776 | 57154 |
| dir | 175808 | 57182 |
| vdir | 175808 | 57182 |
| cp | 134504 | 66021 |
| mv | 142760 | 64480 |
| rm | 84968 | 28081 |
| install | 142864 | 69251 |
| stat | 113728 | 62959 |
| shred | 76800 | 15896 |

uutils `coreutils` multi-call binary: 13681760 bytes.

## Startup

Each command is the utility invoked with `--version`.

### ls

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 707.2 ± 214.8 |  |  |
| `ZeroLang` | 200.1 ± 34.6 | -71.7% | (3.5x faster) |
| `uutils` | 1149.1 ± 206.1 | +62.5% | (1.6x slower) |

### dir

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 667.3 ± 134.1 |  |  |
| `ZeroLang` | 221.4 ± 60.6 | -66.8% | (3.0x faster) |
| `uutils` | 1123.6 ± 182.6 | +68.4% | (1.7x slower) |

### vdir

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 737.6 ± 236.0 |  |  |
| `ZeroLang` | 242.1 ± 79.1 | -67.2% | (3.0x faster) |
| `uutils` | 1248.0 ± 209.7 | +69.2% | (1.7x slower) |

### cp

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 770.1 ± 317.0 |  |  |
| `ZeroLang` | 198.3 ± 40.0 | -74.2% | (3.9x faster) |
| `uutils` | 1096.4 ± 235.3 | +42.4% | (1.4x slower) |

### mv

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 706.5 ± 129.3 |  |  |
| `ZeroLang` | 222.0 ± 44.0 | -68.6% | (3.2x faster) |
| `uutils` | 1034.1 ± 189.8 | +46.4% | (1.5x slower) |

### rm

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 632.2 ± 132.0 |  |  |
| `ZeroLang` | 188.5 ± 35.7 | -70.2% | (3.4x faster) |
| `uutils` | 1032.8 ± 207.5 | +63.4% | (1.6x slower) |

### install

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 730.8 ± 127.1 |  |  |
| `ZeroLang` | 214.1 ± 33.6 | -70.7% | (3.4x faster) |
| `uutils` | 976.0 ± 177.8 | +33.6% | (1.3x slower) |

### stat

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 597.5 ± 85.1 |  |  |
| `ZeroLang` | 194.1 ± 47.4 | -67.5% | (3.1x faster) |
| `uutils` | 997.4 ± 136.2 | +66.9% | (1.7x slower) |

### shred

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 625.6 ± 69.9 |  |  |
| `ZeroLang` | 224.1 ± 59.2 | -64.2% | (2.8x faster) |
| `uutils` | 1113.1 ± 173.3 | +77.9% | (1.8x slower) |

## ls-list

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 827.4 ± 92.5 |  |  |
| `ZeroLang` | 280.5 ± 130.3 | -66.1% | (2.9x faster) |
| `uutils` | 1870.0 ± 217.9 | +126.0% | (2.3x slower) |

## dir-list

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 828.3 ± 103.7 |  |  |
| `ZeroLang` | 262.6 ± 117.6 | -68.3% | (3.2x faster) |
| `uutils` | 1967.2 ± 476.9 | +137.5% | (2.4x slower) |

## vdir-list

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 2.2 ± 0.4 |  |  |
| `ZeroLang` | 0.5 ± 0.2 | -79.5% | (4.9x faster) |
| `uutils` | 3.9 ± 0.7 | +77.2% | (1.8x slower) |

## stat-file

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 1.5 ± 0.2 |  |  |
| `ZeroLang` | 0.3 ± 0.1 | -82.4% | (5.7x faster) |
| `uutils` | 2.4 ± 0.4 | +61.9% | (1.6x slower) |

## cp-64k

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 730.0 ± 172.8 |  |  |
| `ZeroLang` | 357.9 ± 61.7 | -51.0% | (2.0x faster) |
| `uutils` | 1384.9 ± 182.3 | +89.7% | (1.9x slower) |

## install-64k

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 822.1 ± 234.0 |  |  |
| `ZeroLang` | 331.1 ± 129.4 | -59.7% | (2.5x faster) |
| `uutils` | 1085.3 ± 304.9 | +32.0% | (1.3x slower) |

## mv-file

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 615.3 ± 249.3 |  |  |
| `ZeroLang` | 251.5 ± 161.7 | -59.1% | (2.4x faster) |
| `uutils` | 1246.4 ± 288.9 | +102.6% | (2.0x slower) |

## rm-file

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 666.8 ± 351.8 |  |  |
| `ZeroLang` | 237.1 ± 191.3 | -64.4% | (2.8x faster) |
| `uutils` | 925.2 ± 594.0 | +38.8% | (1.4x slower) |

## shred-64k

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 13.0 ± 0.3 |  |  |
| `ZeroLang` | 12.9 ± 0.5 | -0.7% |  |
| `uutils` | 13.9 ± 0.6 | +7.5% |  |
