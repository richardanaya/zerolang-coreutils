# Disk, permission, and system utilities

ZeroLang binaries compared with GNU coreutils 9.13 and Rust uutils/coreutils 0.13.0.
Startup timings use `--version`. Realistic workloads are listed with each utility.
The uutils 0.13.0 musl binary does not include `stdbuf`, `chcon`, or `runcon`, so those rows compare GNU and ZeroLang only.

- host: Linux 7.3.10-5-omarchy x86_64
- cpu: AMD RYZEN AI MAX+ PRO 395 w/ Radeon 8060S
- cpus: 32
- gnu: du (GNU coreutils) 9.13
- uutils: du (uutils coreutils) 0.13.0

| Utility | GNU bytes | ZeroLang bytes |
| --- | ---: | ---: |
| du | 126144 | 26254 |
| df | 110184 | 31287 |
| chmod | 80840 | 17302 |
| chown | 85000 | 16013 |
| chgrp | 85000 | 16083 |
| chroot | 56192 | 7355 |
| stdbuf | 52000 | 9839 |
| chcon | 80840 | 6776 |
| runcon | 47840 | 6330 |

uutils `coreutils` multi-call binary: 13681760 bytes.

## du-startup

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 1.0 ± 0.3 |  |  |
| `ZeroLang` | 0.4 ± 0.1 | -63.5% | (2.7x faster) |
| `uutils` | 1.7 ± 0.4 | +65.6% | (1.7x slower) |

## df-startup

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 895.9 ± 343.5 |  |  |
| `ZeroLang` | 427.1 ± 93.9 | -52.3% | (2.1x faster) |
| `uutils` | 1247.1 ± 349.4 | +39.2% | (1.4x slower) |

## chmod-startup

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 981.6 ± 275.4 |  |  |
| `ZeroLang` | 473.0 ± 97.1 | -51.8% | (2.1x faster) |
| `uutils` | 1249.2 ± 391.4 | +27.3% |  |

## chown-startup

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 947.0 ± 296.6 |  |  |
| `ZeroLang` | 437.1 ± 94.8 | -53.8% | (2.2x faster) |
| `uutils` | 1300.3 ± 390.3 | +37.3% | (1.4x slower) |

## chgrp-startup

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 776.8 ± 212.2 |  |  |
| `ZeroLang` | 422.5 ± 67.4 | -45.6% | (1.8x faster) |
| `uutils` | 1258.6 ± 425.7 | +62.0% | (1.6x slower) |

## chroot-startup

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 873.7 ± 207.9 |  |  |
| `ZeroLang` | 365.5 ± 147.8 | -58.2% | (2.4x faster) |
| `uutils` | 1235.0 ± 554.4 | +41.3% | (1.4x slower) |

## stdbuf-startup

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 828.0 ± 236.4 |  |  |
| `ZeroLang` | 347.9 ± 173.5 | -58.0% | (2.4x faster) |

## chcon-startup

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 800.0 ± 256.2 |  |  |
| `ZeroLang` | 348.8 ± 43.2 | -56.4% | (2.3x faster) |

## runcon-startup

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 837.9 ± 322.5 |  |  |
| `ZeroLang` | 396.4 ± 109.8 | -52.7% | (2.1x faster) |

## du-tree

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 1.1 ± 0.3 |  |  |
| `ZeroLang` | 0.8 ± 0.1 | -28.1% |  |
| `uutils` | 2.4 ± 0.8 | +117.9% | (2.2x slower) |

## df-root

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 1.1 ± 0.3 |  |  |
| `ZeroLang` | 0.5 ± 0.2 | -54.3% | (2.2x faster) |
| `uutils` | 1.5 ± 0.4 | +38.7% | (1.4x slower) |

## chmod-mode

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 980.0 ± 260.1 |  |  |
| `ZeroLang` | 365.4 ± 69.9 | -62.7% | (2.7x faster) |
| `uutils` | 1362.3 ± 378.4 | +39.0% | (1.4x slower) |

## chown-noop

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 1.2 ± 0.3 |  |  |
| `ZeroLang` | 0.4 ± 0.1 | -62.1% | (2.6x faster) |
| `uutils` | 1.4 ± 0.7 | +17.8% |  |

## chgrp-noop

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 728.0 ± 179.4 |  |  |
| `ZeroLang` | 302.0 ± 116.8 | -58.5% | (2.4x faster) |
| `uutils` | 975.8 ± 334.8 | +34.0% | (1.3x slower) |

## chroot-fail

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 760.7 ± 214.5 |  |  |
| `ZeroLang` | 328.0 ± 97.9 | -56.9% | (2.3x faster) |
| `uutils` | 925.1 ± 172.2 | +21.6% |  |

## stdbuf-true

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 1.0 ± 0.3 |  |  |
| `ZeroLang` | 0.2 ± 0.0 | -78.3% | (4.6x faster) |

## chcon-context

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 732.4 ± 203.9 |  |  |
| `ZeroLang` | 300.5 ± 59.2 | -59.0% | (2.4x faster) |

## runcon-context

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 668.5 ± 164.1 |  |  |
| `ZeroLang` | 255.7 ± 95.5 | -61.7% | (2.6x faster) |
