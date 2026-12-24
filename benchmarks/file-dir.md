# File and directory utilities

Benchmarks for `ls`, `dir`, `vdir`, `cp`, `mv`, `rm`, `install`, `stat`, and `shred`.

ZeroLang binaries were compared with GNU coreutils 9.4 and Rust `uutils/coreutils` 0.13.0.
Startup timings use `--version`. Realistic workloads are listed with each utility.
`dir` is `ls -C -b` and `vdir` is `ls -l -b` by default.

The ZeroLang 0.17.0 verifier syscall table has no `mknod` or `mknodat`, so `cp`, `mv`, and `install` cannot recreate a FIFO or device node. The copy fails with a diagnostic. The same verifier has no `chown`, `fchown`, `lchown`, or `fchownat`, so copied files keep the ownership of the creating process. Those two GNU `cp` tests, `preserve-mode.sh` and `special-f.sh`, fail only when they try to recreate a FIFO.

- host: Linux 6.12.120+ x86_64
- cpu: Intel(R) Xeon(R) Processor
- cpus: 4
- gnu: ls (GNU coreutils) 9.4
- uutils: ls (uutils coreutils) 0.13.0

| Utility | GNU bytes | ZeroLang bytes |
| --- | ---: | ---: |
| ls | 142312 | 59350 |
| dir | 142312 | 59378 |
| vdir | 142312 | 59378 |
| cp | 141848 | 66021 |
| mv | 137752 | 64480 |
| rm | 59912 | 28081 |
| install | 145944 | 69251 |
| stat | 88592 | 62959 |
| shred | 55816 | 15678 |

uutils `coreutils` multi-call binary: 13681760 bytes.

## Startup

Each command is the utility invoked with `--version`.

### ls

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 561.4 ± 74.5 |  |  |
| `ZeroLang` | 127.2 ± 44.2 | -77.3% | (4.4x faster) |
| `uutils` | 1291.9 ± 228.4 | +130.1% | (2.3x slower) |

### dir

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 574.7 ± 74.4 |  |  |
| `ZeroLang` | 104.4 ± 30.2 | -81.8% | (5.5x faster) |
| `uutils` | 1166.3 ± 150.3 | +102.9% | (2.0x slower) |

### vdir

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 569.2 ± 95.6 |  |  |
| `ZeroLang` | 110.4 ± 35.6 | -80.6% | (5.2x faster) |
| `uutils` | 1123.8 ± 130.0 | +97.4% | (2.0x slower) |

### cp

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 656.7 ± 98.1 |  |  |
| `ZeroLang` | 128.0 ± 45.9 | -80.5% | (5.1x faster) |
| `uutils` | 1136.3 ± 143.9 | +73.0% | (1.7x slower) |

### mv

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 664.6 ± 110.1 |  |  |
| `ZeroLang` | 123.2 ± 39.5 | -81.5% | (5.4x faster) |
| `uutils` | 1090.8 ± 175.4 | +64.1% | (1.6x slower) |

### rm

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 442.6 ± 70.6 |  |  |
| `ZeroLang` | 126.8 ± 47.3 | -71.3% | (3.5x faster) |
| `uutils` | 1038.5 ± 123.1 | +134.6% | (2.3x slower) |

### install

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 682.8 ± 130.2 |  |  |
| `ZeroLang` | 108.7 ± 34.0 | -84.1% | (6.3x faster) |
| `uutils` | 1018.4 ± 142.5 | +49.1% | (1.5x slower) |

### stat

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 555.9 ± 77.5 |  |  |
| `ZeroLang` | 132.4 ± 45.4 | -76.2% | (4.2x faster) |
| `uutils` | 981.1 ± 122.3 | +76.5% | (1.8x slower) |

### shred

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 443.0 ± 81.9 |  |  |
| `ZeroLang` | 127.3 ± 48.2 | -71.3% | (3.5x faster) |
| `uutils` | 1212.7 ± 194.1 | +173.8% | (2.7x slower) |

## ls-list

List a directory of 200 files.

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 724.3 ± 108.3 |  |  |
| `ZeroLang` | 596.3 ± 59.5 | -17.7% | (1.2x faster) |
| `uutils` | 1837.3 ± 198.9 | +153.7% | (2.5x slower) |

## dir-list

List the same directory with `dir`.

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 782.5 ± 108.7 |  |  |
| `ZeroLang` | 2524.5 ± 399.4 | +222.6% | (3.2x slower) |
| `uutils` | 2191.3 ± 356.3 | +180.0% | (2.8x slower) |

## vdir-list

List the same directory with `vdir`.

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 1335.5 ± 175.2 |  |  |
| `ZeroLang` | 2660.0 ± 519.7 | +99.2% | (2.0x slower) |
| `uutils` | 3707.9 ± 436.0 | +177.6% | (2.8x slower) |

## stat-file

Print status for a 64 KiB file.

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 681.6 ± 103.9 |  |  |
| `ZeroLang` | 162.5 ± 43.7 | -76.2% | (4.2x faster) |
| `uutils` | 2360.5 ± 348.5 | +246.3% | (3.5x slower) |

## cp-64k

Copy a 64 KiB file.

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 758.9 ± 131.0 |  |  |
| `ZeroLang` | 227.7 ± 40.2 | -70.0% | (3.3x faster) |
| `uutils` | 1401.9 ± 196.9 | +84.7% | (1.8x slower) |

## install-64k

Install a 64 KiB file with mode 644.

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 729.5 ± 98.9 |  |  |
| `ZeroLang` | 214.6 ± 39.5 | -70.6% | (3.4x faster) |
| `uutils` | 1182.6 ± 164.5 | +62.1% | (1.6x slower) |

## mv-file

Rename one file in the same directory.

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 686.8 ± 146.9 |  |  |
| `ZeroLang` | 189.0 ± 43.3 | -72.5% | (3.6x faster) |
| `uutils` | 1187.7 ± 143.9 | +72.9% | (1.7x slower) |

## rm-file

Remove one file.

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 525.4 ± 110.2 |  |  |
| `ZeroLang` | 177.3 ± 49.4 | -66.2% | (3.0x faster) |
| `uutils` | 1233.2 ± 224.1 | +134.7% | (2.3x slower) |

## shred-64k

Overwrite a 64 KiB file with one pass and a final zero pass.

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 896.0 ± 139.3 |  |  |
| `ZeroLang` | 1727.3 ± 247.4 | +92.8% | (1.9x slower) |
| `uutils` | 1490.1 ± 229.1 | +66.3% | (1.7x slower) |

On this run, ZeroLang startup was faster than GNU and uutils for every utility in this batch. The `ls`, `stat`, `cp`, `install`, `mv`, and `rm` workloads were also faster than GNU. `dir` and `vdir` column and long listings, and `shred`, were slower than GNU.
