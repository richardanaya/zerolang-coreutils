# Expression, math, and shell-formatting benchmarks

ZeroLang binaries compared with GNU coreutils 9.4 and Rust uutils/coreutils 0.13.0.
Startup timings use `--version`, except `test`, which treats `--version` as a nonempty string. `test` startup uses `test x = x`.
Throughput uses one process where the utility reads stdin or a long argument list. `test`, `[`, and `expr` are timed as 3000 or 2000 repeated invocations, so those rows include the same shell loop for every implementation.
Outputs were checked against GNU and uutils before timing. uutils `numfmt --to=si` prints lowercase SI suffixes such as `1.0k`; GNU and ZeroLang print `1.0K`. The check accepts that suffix-case difference.

- host: Linux 6.12.120+ x86_64
- cpu: Intel(R) Xeon(R) Processor
- cpus: 4
- gnu: expr (GNU coreutils) 9.4
- uutils: expr (uutils coreutils) 0.13.0

| Utility | GNU bytes | ZeroLang bytes |
| --- | ---: | ---: |
| test | 47552 | 45573 |
| [ | 55744 | 46646 |
| expr | 43432 | 67326 |
| printf | 55744 | 53174 |
| factor | 64008 | 67528 |
| numfmt | 59944 | 60798 |
| tsort | 47624 | 23488 |
| dircolors | 47632 | 51776 |

uutils `coreutils` multi-call binary: 13681760 bytes.

## Startup

Each command is the utility invoked with `--version`, except `test`, which is invoked as `test x = x`.

### test

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 778.9 ± 65.9 |  |  |
| `ZeroLang` | 538.6 ± 76.9 | -30.9% | (1.4x faster) |
| `uutils` | 1482.1 ± 212.2 | +90.3% | (1.9x slower) |

### [

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 836.6 ± 111.3 |  |  |
| `ZeroLang` | 521.2 ± 70.9 | -37.7% | (1.6x faster) |
| `uutils` | 1359.1 ± 105.0 | +62.5% | (1.6x slower) |

### expr

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 808.5 ± 76.6 |  |  |
| `ZeroLang` | 495.0 ± 61.1 | -38.8% | (1.6x faster) |
| `uutils` | 1214.3 ± 146.6 | +50.2% | (1.5x slower) |

### printf

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 800.0 ± 94.0 |  |  |
| `ZeroLang` | 519.3 ± 61.8 | -35.1% | (1.5x faster) |
| `uutils` | 1342.1 ± 77.5 | +67.8% | (1.7x slower) |

### factor

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 834.5 ± 117.9 |  |  |
| `ZeroLang` | 499.5 ± 68.3 | -40.1% | (1.7x faster) |
| `uutils` | 1183.2 ± 134.1 | +41.8% | (1.4x slower) |

### numfmt

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 777.3 ± 101.7 |  |  |
| `ZeroLang` | 508.2 ± 92.1 | -34.6% | (1.5x faster) |
| `uutils` | 1336.1 ± 127.0 | +71.9% | (1.7x slower) |

### tsort

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 823.7 ± 119.6 |  |  |
| `ZeroLang` | 551.0 ± 92.7 | -33.1% | (1.5x faster) |
| `uutils` | 1336.1 ± 180.2 | +62.2% | (1.6x slower) |

### dircolors

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 819.5 ± 114.0 |  |  |
| `ZeroLang` | 540.0 ± 81.2 | -34.1% | (1.5x faster) |
| `uutils` | 1339.5 ± 128.0 | +63.4% | (1.6x slower) |

## Throughput

`factor` reads 400 integers. `numfmt --to=si` reads 20000 integers. `tsort` reads a 4000-node graph. `printf` formats 4000 integers in one process. `dircolors -b` prints the default database. `test` and `[` run 3000 file checks. `expr` evaluates 2000 arithmetic expressions.

### test

| Command | Mean Wall Time [s] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 1.104 ± 0.034 |  |  |
| `ZeroLang` | 0.317 ± 0.006 | -71.2% | (3.5x faster) |
| `uutils` | 2.560 ± 0.051 | +132.0% | (2.3x slower) |

### [

| Command | Mean Wall Time [s] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 1.088 ± 0.014 |  |  |
| `ZeroLang` | 0.333 ± 0.023 | -69.4% | (3.3x faster) |
| `uutils` | 2.412 ± 0.114 | +121.7% | (2.2x slower) |

### expr

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 849.5 ± 21.3 |  |  |
| `ZeroLang` | 210.9 ± 8.1 | -75.2% | (4.0x faster) |
| `uutils` | 1531.2 ± 36.6 | +80.3% | (1.8x slower) |

### printf

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 2.5 ± 0.3 |  |  |
| `ZeroLang` | 8.7 ± 0.6 | +244.2% | (3.4x slower) |
| `uutils` | 9.5 ± 0.6 | +275.1% | (3.8x slower) |

### factor

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 918.9 ± 76.8 |  |  |
| `ZeroLang` | 9920.2 ± 742.4 | +979.6% | (10.8x slower) |
| `uutils` | 2003.8 ± 210.2 | +118.1% | (2.2x slower) |

### numfmt

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 6.8 ± 1.4 |  |  |
| `ZeroLang` | 33.5 ± 4.9 | +393.9% | (4.9x slower) |
| `uutils` | 16.6 ± 2.2 | +145.2% | (2.5x slower) |

### tsort

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 2.8 ± 0.2 |  |  |
| `ZeroLang` | 7.1 ± 0.5 | +156.3% | (2.6x slower) |
| `uutils` | 3.3 ± 0.4 | +20.6% |  |

### dircolors

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 859.5 ± 121.1 |  |  |
| `ZeroLang` | 1160.9 ± 72.6 | +35.1% | (1.4x slower) |
| `uutils` | 1305.7 ± 136.9 | +51.9% | (1.5x slower) |
