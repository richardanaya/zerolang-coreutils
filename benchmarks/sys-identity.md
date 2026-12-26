# System, identity, and path utilities

ZeroLang binaries compared with GNU coreutils 9.13 and Rust uutils/coreutils 0.13.0.
Startup timings use `--version`.

- host: Linux 7.3.10-5-omarchy x86_64
- cpu: AMD RYZEN AI MAX+ PRO 395 w/ Radeon 8060S
- cpus: 32
- gnu: id (GNU coreutils) 9.13
- uutils: id (uutils coreutils) 0.13.0

| Utility | GNU bytes | ZeroLang bytes |
| --- | ---: | ---: |
| arch | 51936 | 5676 |
| hostid | 47840 | 6500 |
| tty | 47872 | 7411 |
| logname | 47872 | 6529 |
| id | 56160 | 20016 |
| groups | 52032 | 9248 |
| users | 52064 | 6366 |
| uptime | 76768 | 9601 |
| realpath | 64288 | 36336 |
| pathchk | 51968 | 10940 |

uutils `coreutils` multi-call binary: 13681760 bytes.

## Startup

Each command is the utility invoked with `--version`.

### arch

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 869.7 ± 227.9 |  |  |
| `ZeroLang` | 401.3 ± 85.1 | -53.9% | (2.2x faster) |
| `uutils` | 1190.2 ± 404.3 | +36.8% | (1.4x slower) |

### hostid

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 1.0 ± 0.4 |  |  |
| `ZeroLang` | 0.4 ± 0.1 | -64.1% | (2.8x faster) |
| `uutils` | 1.3 ± 0.4 | +22.0% |  |

### tty

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 649.3 ± 232.3 |  |  |
| `ZeroLang` | 292.4 ± 75.4 | -55.0% | (2.2x faster) |
| `uutils` | 874.8 ± 240.6 | +34.7% | (1.3x slower) |

### logname

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 641.8 ± 156.7 |  |  |
| `ZeroLang` | 417.8 ± 69.3 | -34.9% | (1.5x faster) |
| `uutils` | 1314.0 ± 482.9 | +104.7% | (2.0x slower) |

### id

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 872.4 ± 201.8 |  |  |
| `ZeroLang` | 417.5 ± 97.8 | -52.1% | (2.1x faster) |
| `uutils` | 1419.1 ± 430.8 | +62.7% | (1.6x slower) |

### groups

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 838.6 ± 174.4 |  |  |
| `ZeroLang` | 337.9 ± 45.7 | -59.7% | (2.5x faster) |
| `uutils` | 1066.9 ± 276.9 | +27.2% |  |

### users

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 859.6 ± 285.1 |  |  |
| `ZeroLang` | 399.6 ± 61.8 | -53.5% | (2.2x faster) |
| `uutils` | 902.2 ± 192.5 | +5.0% |  |

### uptime

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 966.2 ± 309.2 |  |  |
| `ZeroLang` | 227.5 ± 60.2 | -76.4% | (4.2x faster) |
| `uutils` | 1382.2 ± 385.9 | +43.1% | (1.4x slower) |

### realpath

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 874.9 ± 169.4 |  |  |
| `ZeroLang` | 434.7 ± 101.5 | -50.3% | (2.0x faster) |
| `uutils` | 1136.3 ± 319.9 | +29.9% |  |

### pathchk

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 883.7 ± 182.1 |  |  |
| `ZeroLang` | 351.0 ± 115.6 | -60.3% | (2.5x faster) |
| `uutils` | 1103.9 ± 279.0 | +24.9% |  |
