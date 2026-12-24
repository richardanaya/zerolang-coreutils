# Disk, permission, and system utilities

ZeroLang binaries compared with GNU coreutils 9.4 and Rust uutils/coreutils.
Startup timings use `--version`. Realistic workloads are listed with each utility.
`chown` and `chgrp` cannot change ownership in a verified ZeroLang image, because the ZeroLang 0.17.0 verifier syscall table has no `chown`, `fchown`, `lchown`, or `fchownat`. The timed ownership workloads request the ids the file already has, which both implementations accept as a no-op.
`chroot` is absent from that syscall table, so a verified image cannot change the root directory. On this non-root host, GNU `chroot / true` and the ZeroLang binary both exit 125.
`chcon` cannot change SELinux contexts, because `setxattr`, `lsetxattr`, and `fsetxattr` are absent from the verifier table. `runcon` reports that it may be used only on a SELinux kernel; this host is not running SELinux, and the GNU `runcon` test skips for the same reason.
`stdbuf` sets `LD_PRELOAD` to the host `libstdbuf.so` and then execs the requested command.
The uutils 0.13.0 musl binary used here does not include `stdbuf`, `chcon`, or `runcon`, so those rows compare GNU and ZeroLang only.

- host: Linux 6.12.120+ x86_64
- cpu: Intel(R) Xeon(R) Processor
- cpus: 4
- gnu: du (GNU coreutils) 9.4
- uutils: du (uutils coreutils) 0.13.0

| Utility | GNU bytes | ZeroLang bytes |
| --- | ---: | ---: |
| du | 100872 | 26254 |
| df | 89168 | 31287 |
| chmod | 55816 | 17302 |
| chown | 59912 | 16013 |
| chgrp | 59912 | 16083 |
| chroot | 39432 | 7355 |
| stdbuf | 51720 | 9839 |
| chcon | 59912 | 6776 |
| runcon | 35336 | 6330 |

uutils `coreutils` multi-call binary: 13681760 bytes.

## du-startup

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 518.4 ± 84.1 |  |  |
| `ZeroLang` | 131.2 ± 46.6 | -74.7% | (4.0x faster) |
| `uutils` | 1206.2 ± 222.3 | +132.7% | (2.3x slower) |

## df-startup

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 494.9 ± 81.5 |  |  |
| `ZeroLang` | 123.6 ± 44.9 | -75.0% | (4.0x faster) |
| `uutils` | 1011.0 ± 148.9 | +104.3% | (2.0x slower) |

## chmod-startup

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 515.1 ± 87.0 |  |  |
| `ZeroLang` | 125.2 ± 40.6 | -75.7% | (4.1x faster) |
| `uutils` | 972.1 ± 147.7 | +88.7% | (1.9x slower) |

## chown-startup

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 505.3 ± 76.6 |  |  |
| `ZeroLang` | 127.2 ± 44.5 | -74.8% | (4.0x faster) |
| `uutils` | 973.7 ± 159.1 | +92.7% | (1.9x slower) |

## chgrp-startup

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 511.3 ± 79.1 |  |  |
| `ZeroLang` | 123.2 ± 40.9 | -75.9% | (4.2x faster) |
| `uutils` | 941.3 ± 123.0 | +84.1% | (1.8x slower) |

## chroot-startup

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 503.9 ± 84.2 |  |  |
| `ZeroLang` | 121.0 ± 42.4 | -76.0% | (4.2x faster) |
| `uutils` | 851.7 ± 127.8 | +69.0% | (1.7x slower) |

## stdbuf-startup

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 489.1 ± 75.5 |  |  |
| `ZeroLang` | 118.1 ± 43.4 | -75.9% | (4.1x faster) |

## chcon-startup

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 642.9 ± 96.0 |  |  |
| `ZeroLang` | 122.9 ± 44.4 | -80.9% | (5.2x faster) |

## runcon-startup

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 591.3 ± 80.5 |  |  |
| `ZeroLang` | 116.2 ± 41.7 | -80.4% | (5.1x faster) |

## du-tree

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 1426.3 ± 223.4 |  |  |
| `ZeroLang` | 1530.3 ± 275.4 | +7.3% | (1.1x slower) |
| `uutils` | 3037.8 ± 343.0 | +113.0% | (2.1x slower) |

## df-root

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 597.2 ± 93.1 |  |  |
| `ZeroLang` | 182.7 ± 50.5 | -69.4% | (3.3x faster) |
| `uutils` | 1147.7 ± 113.9 | +92.2% | (1.9x slower) |

## chmod-mode

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 425.4 ± 64.2 |  |  |
| `ZeroLang` | 127.7 ± 45.6 | -70.0% | (3.3x faster) |
| `uutils` | 1027.6 ± 136.1 | +141.6% | (2.4x slower) |

## chown-noop

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 551.8 ± 103.6 |  |  |
| `ZeroLang` | 119.4 ± 40.6 | -78.4% | (4.6x faster) |
| `uutils` | 1085.2 ± 163.6 | +96.6% | (2.0x slower) |

## chgrp-noop

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 507.0 ± 83.5 |  |  |
| `ZeroLang` | 139.0 ± 50.5 | -72.6% | (3.6x faster) |
| `uutils` | 1126.3 ± 205.8 | +122.2% | (2.2x slower) |

## chroot-fail

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 518.1 ± 87.4 |  |  |
| `ZeroLang` | 132.1 ± 54.0 | -74.5% | (3.9x faster) |
| `uutils` | 1043.4 ± 179.4 | +101.4% | (2.0x slower) |

## stdbuf-true

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 814.2 ± 101.2 |  |  |
| `ZeroLang` | 500.0 ± 92.1 | -38.6% | (1.6x faster) |

## chcon-context

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 609.3 ± 103.8 |  |  |
| `ZeroLang` | 126.5 ± 47.8 | -79.2% | (4.8x faster) |

## runcon-context

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 660.6 ± 122.1 |  |  |
| `ZeroLang` | 145.6 ± 56.3 | -78.0% | (4.5x faster) |

