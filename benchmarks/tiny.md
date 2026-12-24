# Tiny coreutils benchmarks

ZeroLang binaries compared with GNU coreutils 9.4 and Rust uutils/coreutils.
Startup timings use `--version`. `yes` throughput writes 64 MiB through `head -c` to `/dev/null`.
Representative outputs were checked against GNU and uutils before timing. `--help` and `--version` text is implementation-specific and is not part of that check.

- host: Linux 6.12.120+ x86_64
- cpu: Intel(R) Xeon(R) Processor
- cpus: 4
- gnu: basename (GNU coreutils) 9.4
- uutils: basename (uutils coreutils) 0.13.0

| Utility | GNU bytes | ZeroLang bytes |
| --- | ---: | ---: |
| true | 26936 | 4611 |
| false | 26936 | 4611 |
| yes | 35208 | 5449 |
| echo | 35208 | 6463 |
| basename | 35336 | 9709 |
| dirname | 35208 | 7026 |
| printenv | 35208 | 6586 |
| pwd | 35336 | 7164 |
| sync | 35240 | 9052 |
| whoami | 35336 | 6499 |
| nproc | 35336 | 7754 |
| unlink | 35336 | 7602 |
| link | 35336 | 8691 |

uutils `coreutils` multi-call binary: 13681760 bytes.

## Startup

Each command is the utility invoked with `--version`, redirected to `/dev/null`.

### true

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 565.2 ± 176.9 |  |  |
| `ZeroLang` | 136.8 ± 100.1 | -75.8% | (4.1x faster) |
| `uutils` | 934.1 ± 179.4 | +65.3% | (1.7x slower) |

### false

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 563.8 ± 134.7 |  |  |
| `ZeroLang` | 125.9 ± 51.8 | -77.7% | (4.5x faster) |
| `uutils` | 911.8 ± 152.9 | +61.7% | (1.6x slower) |

### yes

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 574.5 ± 146.3 |  |  |
| `ZeroLang` | 130.8 ± 58.6 | -77.2% | (4.4x faster) |
| `uutils` | 1045.6 ± 228.1 | +82.0% | (1.8x slower) |

### echo

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 572.2 ± 109.7 |  |  |
| `ZeroLang` | 140.7 ± 85.4 | -75.4% | (4.1x faster) |
| `uutils` | 993.1 ± 265.8 | +73.6% | (1.7x slower) |

### basename

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 555.7 ± 151.6 |  |  |
| `ZeroLang` | 129.7 ± 65.1 | -76.7% | (4.3x faster) |
| `uutils` | 1042.6 ± 176.0 | +87.6% | (1.9x slower) |

### dirname

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 551.6 ± 150.5 |  |  |
| `ZeroLang` | 129.8 ± 59.2 | -76.5% | (4.3x faster) |
| `uutils` | 916.0 ± 201.8 | +66.1% | (1.7x slower) |

### printenv

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 490.2 ± 68.6 |  |  |
| `ZeroLang` | 118.2 ± 45.0 | -75.9% | (4.1x faster) |
| `uutils` | 844.9 ± 112.4 | +72.4% | (1.7x slower) |

### pwd

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 519.3 ± 93.1 |  |  |
| `ZeroLang` | 126.0 ± 47.4 | -75.7% | (4.1x faster) |
| `uutils` | 932.2 ± 206.3 | +79.5% | (1.8x slower) |

### sync

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 522.5 ± 114.1 |  |  |
| `ZeroLang` | 123.4 ± 51.2 | -76.4% | (4.2x faster) |
| `uutils` | 879.9 ± 143.8 | +68.4% | (1.7x slower) |

### whoami

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 487.2 ± 77.7 |  |  |
| `ZeroLang` | 113.4 ± 41.3 | -76.7% | (4.3x faster) |
| `uutils` | 882.3 ± 130.2 | +81.1% | (1.8x slower) |

### nproc

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 556.7 ± 122.5 |  |  |
| `ZeroLang` | 132.0 ± 47.8 | -76.3% | (4.2x faster) |
| `uutils` | 1085.9 ± 243.4 | +95.1% | (2.0x slower) |

### unlink

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 563.8 ± 121.4 |  |  |
| `ZeroLang` | 128.0 ± 73.2 | -77.3% | (4.4x faster) |
| `uutils` | 924.3 ± 204.5 | +63.9% | (1.6x slower) |

### link

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 520.1 ± 84.9 |  |  |
| `ZeroLang` | 126.3 ± 54.8 | -75.7% | (4.1x faster) |
| `uutils` | 1001.2 ± 192.1 | +92.5% | (1.9x slower) |

## yes throughput, 64 MiB

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 42.9 ± 8.9 |  |  |
| `ZeroLang` | 42.0 ± 7.4 | -2.3% |  |
| `uutils` | 16.5 ± 2.7 | -61.6% | (2.6x faster) |

