# Checksum and encoding benchmarks

ZeroLang binaries compared with GNU coreutils 9.4 and Rust uutils/coreutils.
Startup timings use `--version`. Throughput hashes or encodes a 16 MiB binary file, with stdout sent to `/dev/null`.
Digest and encoding output was checked against GNU and uutils before timing. `--help` and `--version` text is implementation-specific and is not part of that check.

ZeroLang `basenc` reads and writes one byte per syscall, so the 16 MiB base64 encode is much slower than GNU and uutils. The hash utilities use a scalar compression loop and are slower than the GNU and uutils implementations on the same 16 MiB file. Startup is faster for every utility in this batch.

- host: Linux 6.12.120+ x86_64
- cpu: Intel(R) Xeon(R) Processor
- cpus: 4
- gnu: sha256sum (GNU coreutils) 9.4
- uutils: sha256sum (uutils coreutils) 0.13.0

| Utility | GNU bytes | ZeroLang bytes |
| --- | ---: | ---: |
| cksum | 104984 | 61208 |
| sum | 35240 | 30165 |
| md5sum | 39336 | 50500 |
| sha1sum | 39336 | 49732 |
| sha224sum | 39336 | 50500 |
| sha256sum | 39336 | 50500 |
| sha384sum | 39336 | 50324 |
| sha512sum | 39336 | 50324 |
| b2sum | 55816 | 51164 |
| basenc | 47624 | 19431 |

uutils `coreutils` multi-call binary: 13681760 bytes.

## Startup

Each command is the utility invoked with `--version`.

### cksum

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 876.5 ± 162.6 |  |  |
| `ZeroLang` | 156.3 ± 67.3 | -82.2% | (5.6x faster) |
| `uutils` | 1247.6 ± 329.1 | +42.3% | (1.4x slower) |

### sum

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 491.2 ± 139.4 |  |  |
| `ZeroLang` | 133.0 ± 70.0 | -72.9% | (3.7x faster) |
| `uutils` | 1123.4 ± 292.9 | +128.7% | (2.3x slower) |

### md5sum

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 840.8 ± 199.7 |  |  |
| `ZeroLang` | 124.9 ± 98.2 | -85.1% | (6.7x faster) |
| `uutils` | 1120.2 ± 241.8 | +33.2% | (1.3x slower) |

### sha1sum

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 842.8 ± 182.8 |  |  |
| `ZeroLang` | 140.0 ± 57.2 | -83.4% | (6.0x faster) |
| `uutils` | 1204.6 ± 250.7 | +42.9% | (1.4x slower) |

### sha224sum

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 839.8 ± 139.6 |  |  |
| `ZeroLang` | 152.0 ± 131.6 | -81.9% | (5.5x faster) |
| `uutils` | 1184.8 ± 235.0 | +41.1% | (1.4x slower) |

### sha256sum

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 844.6 ± 191.4 |  |  |
| `ZeroLang` | 128.7 ± 83.4 | -84.8% | (6.6x faster) |
| `uutils` | 1008.1 ± 241.7 | +19.4% |  |

### sha384sum

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 784.7 ± 143.9 |  |  |
| `ZeroLang` | 132.8 ± 95.3 | -83.1% | (5.9x faster) |
| `uutils` | 1063.0 ± 278.6 | +35.5% | (1.4x slower) |

### sha512sum

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 962.9 ± 238.1 |  |  |
| `ZeroLang` | 132.2 ± 58.2 | -86.3% | (7.3x faster) |
| `uutils` | 1038.8 ± 346.5 | +7.9% |  |

### b2sum

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 518.1 ± 125.1 |  |  |
| `ZeroLang` | 127.5 ± 73.0 | -75.4% | (4.1x faster) |
| `uutils` | 1037.0 ± 169.0 | +100.1% | (2.0x slower) |

### basenc

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 492.0 ± 91.1 |  |  |
| `ZeroLang` | 124.1 ± 49.6 | -74.8% | (4.0x faster) |
| `uutils` | 1093.9 ± 266.2 | +122.3% | (2.2x slower) |

## Throughput, 16 MiB

### cksum

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 5.7 ± 1.1 |  |  |
| `ZeroLang` | 52.2 ± 2.9 | +809.9% | (9.1x slower) |
| `uutils` | 5.8 ± 0.6 | +1.9% |  |

### sum

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 31.6 ± 0.9 |  |  |
| `ZeroLang` | 30.3 ± 0.4 | -4.1% |  |
| `uutils` | 16.1 ± 1.3 | -49.0% | (2.0x faster) |

### md5sum

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 30.5 ± 1.7 |  |  |
| `ZeroLang` | 91.0 ± 13.6 | +198.9% | (3.0x slower) |
| `uutils` | 35.1 ± 1.4 | +15.1% |  |

### sha1sum

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 14.8 ± 1.1 |  |  |
| `ZeroLang` | 118.5 ± 21.3 | +702.2% | (8.0x slower) |
| `uutils` | 15.2 ± 1.5 | +2.9% |  |

### sha224sum

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 15.2 ± 0.7 |  |  |
| `ZeroLang` | 149.5 ± 15.4 | +886.0% | (9.9x slower) |
| `uutils` | 15.7 ± 1.1 | +3.7% |  |

### sha256sum

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 15.1 ± 0.7 |  |  |
| `ZeroLang` | 141.4 ± 6.3 | +836.7% | (9.4x slower) |
| `uutils` | 15.5 ± 0.8 | +2.8% |  |

### sha384sum

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 29.7 ± 2.3 |  |  |
| `ZeroLang` | 80.8 ± 1.7 | +171.9% | (2.7x slower) |
| `uutils` | 39.1 ± 6.6 | +31.6% | (1.3x slower) |

### sha512sum

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 32.7 ± 4.6 |  |  |
| `ZeroLang` | 91.5 ± 9.1 | +179.7% | (2.8x slower) |
| `uutils` | 38.7 ± 5.1 | +18.3% |  |

### b2sum

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 25.0 ± 2.7 |  |  |
| `ZeroLang` | 56.5 ± 9.6 | +126.1% | (2.3x slower) |
| `uutils` | 21.7 ± 1.3 | -13.0% |  |

### basenc

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 21.3 ± 5.7 |  |  |
| `ZeroLang` | 7093.1 ± 266.1 | +33162.0% | (332.6x slower) |
| `uutils` | 22.4 ± 1.8 | +4.8% |  |

