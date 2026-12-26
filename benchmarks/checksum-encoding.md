# Checksum and encoding benchmarks

ZeroLang binaries compared with GNU coreutils 9.13 and Rust uutils/coreutils 0.13.0.
Startup timings use `--version`. Throughput hashes or encodes a 16 MiB binary file, with stdout sent to `/dev/null`.
Digest and encoding output was checked against GNU 9.13 before timing. `--help` and `--version` text is implementation-specific and is not part of that check.

- host: Linux 7.3.10-5-omarchy x86_64
- cpu: AMD RYZEN AI MAX+ PRO 395 w/ Radeon 8060S
- cpus: 32
- gnu: sha256sum (GNU coreutils) 9.13
- uutils: sha256sum (uutils coreutils) 0.13.0

| Utility | GNU bytes | ZeroLang bytes |
| --- | ---: | ---: |
| cksum | 154784 | 63342 |
| sum | 60256 | 16952 |
| md5sum | 60256 | 35344 |
| sha1sum | 60256 | 38341 |
| sha224sum | 60288 | 42788 |
| sha256sum | 60288 | 42788 |
| sha384sum | 60288 | 41065 |
| sha512sum | 60288 | 41055 |
| b2sum | 72544 | 39292 |
| basenc | 68480 | 22613 |

uutils `coreutils` multi-call binary: 13681760 bytes.

## Startup

Each command is the utility invoked with `--version`.

### cksum

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 1.4 ± 0.2 |  |  |
| `ZeroLang` | 0.2 ± 0.0 | -85.4% | (6.9x faster) |
| `uutils` | 1.2 ± 0.2 | -19.4% |  |

### sum

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 632.7 ± 114.2 |  |  |
| `ZeroLang` | 226.7 ± 71.6 | -64.2% | (2.8x faster) |
| `uutils` | 969.0 ± 176.6 | +53.2% | (1.5x slower) |

### md5sum

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 1.3 ± 0.2 |  |  |
| `ZeroLang` | 0.2 ± 0.1 | -85.1% | (6.7x faster) |
| `uutils` | 1.0 ± 0.2 | -26.8% |  |

### sha1sum

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 1.5 ± 0.3 |  |  |
| `ZeroLang` | 0.2 ± 0.1 | -84.2% | (6.3x faster) |
| `uutils` | 1.0 ± 0.1 | -34.6% | (1.5x faster) |

### sha224sum

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 1.4 ± 0.2 |  |  |
| `ZeroLang` | 0.2 ± 0.1 | -83.3% | (6.0x faster) |
| `uutils` | 1.0 ± 0.2 | -30.4% | (1.4x faster) |

### sha256sum

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 1.5 ± 0.3 |  |  |
| `ZeroLang` | 0.2 ± 0.1 | -86.0% | (7.1x faster) |
| `uutils` | 1.1 ± 0.3 | -25.6% |  |

### sha384sum

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 1.3 ± 0.2 |  |  |
| `ZeroLang` | 0.2 ± 0.1 | -82.4% | (5.7x faster) |
| `uutils` | 1.1 ± 0.3 | -19.3% |  |

### sha512sum

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 1.3 ± 0.2 |  |  |
| `ZeroLang` | 0.2 ± 0.0 | -83.3% | (6.0x faster) |
| `uutils` | 0.9 ± 0.2 | -29.2% |  |

### b2sum

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 627.3 ± 84.8 |  |  |
| `ZeroLang` | 211.5 ± 48.1 | -66.3% | (3.0x faster) |
| `uutils` | 955.1 ± 139.0 | +52.3% | (1.5x slower) |

### basenc

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 781.6 ± 186.1 |  |  |
| `ZeroLang` | 246.7 ± 62.3 | -68.4% | (3.2x faster) |
| `uutils` | 1066.4 ± 172.6 | +36.4% | (1.4x slower) |

## Throughput, 16 MiB

### cksum

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 3.2 ± 0.5 |  |  |
| `ZeroLang` | 5.1 ± 0.9 | +58.5% | (1.6x slower) |
| `uutils` | 3.3 ± 0.9 | +0.5% |  |

### sum

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 22.8 ± 2.8 |  |  |
| `ZeroLang` | 10.7 ± 2.6 | -52.9% | (2.1x faster) |
| `uutils` | 12.9 ± 2.6 | -43.5% | (1.8x faster) |

### md5sum

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 22.0 ± 2.6 |  |  |
| `ZeroLang` | 21.9 ± 3.9 | -0.8% |  |
| `uutils` | 24.6 ± 2.4 | +11.5% |  |

### sha1sum

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 10.5 ± 0.9 |  |  |
| `ZeroLang` | 18.1 ± 1.9 | +72.0% | (1.7x slower) |
| `uutils` | 11.6 ± 2.9 | +9.8% |  |

### sha224sum

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 11.8 ± 2.3 |  |  |
| `ZeroLang` | 32.8 ± 2.3 | +176.9% | (2.8x slower) |
| `uutils` | 13.3 ± 3.0 | +12.7% |  |

### sha256sum

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 12.9 ± 2.1 |  |  |
| `ZeroLang` | 31.4 ± 1.8 | +144.2% | (2.4x slower) |
| `uutils` | 12.1 ± 1.4 | -6.2% |  |

### sha384sum

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 17.6 ± 1.3 |  |  |
| `ZeroLang` | 22.9 ± 1.2 | +30.0% | (1.3x slower) |
| `uutils` | 22.7 ± 1.8 | +28.7% |  |

### sha512sum

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 17.6 ± 0.8 |  |  |
| `ZeroLang` | 24.6 ± 1.8 | +39.7% | (1.4x slower) |
| `uutils` | 22.2 ± 1.4 | +26.2% |  |

### b2sum

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 15.6 ± 2.7 |  |  |
| `ZeroLang` | 13.0 ± 1.5 | -16.8% |  |
| `uutils` | 22.7 ± 2.5 | +45.4% | (1.5x slower) |

### basenc

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 11.7 ± 1.4 |  |  |
| `ZeroLang` | 6.2 ± 1.1 | -47.3% | (1.9x faster) |
| `uutils` | 10.1 ± 1.5 | -13.6% |  |
