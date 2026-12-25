# Expression, math, and shell-formatting benchmarks

ZeroLang binaries compared with GNU coreutils 9.12 and Rust uutils/coreutils 0.13.0. These rows were re-measured after the final binary fixes on the second benchmark host.
Startup timings use `--version`, except `test`, which treats `--version` as a nonempty string. `test` startup uses `test x = x` and `[` startup uses `[ x = x ]`.
Throughput uses one process where the utility reads stdin or a long argument list. `test`, `[`, and `expr` are timed as 3000 or 2000 repeated invocations, so those rows include the same shell loop for every implementation.
Outputs were checked against GNU and uutils before timing. GNU 9.12 now prints lowercase SI suffixes for `numfmt --to=si` such as `1.0k`; uutils also prints lowercase, while ZeroLang prints `1.0K`. The check normalizes suffix case.

- host: Linux 7.3.10-5-omarchy x86_64
- cpu: AMD RYZEN AI MAX+ PRO 395 w/ Radeon 8060S
- cpus: 32
- gnu: expr (GNU coreutils) 9.12
- uutils: expr (uutils coreutils) 0.13.0

| Utility | GNU bytes | ZeroLang bytes |
| --- | ---: | ---: |
| test | 47552 | 45600 |
| [ | 55744 | 46673 |
| expr | 43432 | 67353 |
| printf | 55744 | 53201 |
| factor | 64008 | 67555 |
| numfmt | 59944 | 60825 |
| tsort | 47624 | 23515 |
| dircolors | 47632 | 51803 |

uutils `coreutils` multi-call binary: 13681760 bytes.

## Startup

Each command is the utility invoked with `--version`, except `test` and `[`, which compare `x = x`.

### test

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 265.0 ± 51.4 |  |  |
| `ZeroLang` | 124.4 ± 31.7 | -53.1% | (2.1x faster) |
| `uutils` | 461.0 ± 94.2 | +74.0% | (1.7x slower) |

### [

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 257.1 ± 46.7 |  |  |
| `ZeroLang` | 125.1 ± 27.9 | -51.4% | (2.1x faster) |
| `uutils` | 428.6 ± 84.0 | +66.7% | (1.7x slower) |

### expr

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 357.5 ± 65.9 |  |  |
| `ZeroLang` | 123.8 ± 28.1 | -65.4% | (2.9x faster) |
| `uutils` | 410.3 ± 79.4 | +14.8% |  |

### printf

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 296.7 ± 55.5 |  |  |
| `ZeroLang` | 122.8 ± 28.4 | -58.6% | (2.4x faster) |
| `uutils` | 468.0 ± 89.3 | +57.8% | (1.6x slower) |

### factor

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 350.3 ± 58.9 |  |  |
| `ZeroLang` | 125.1 ± 26.4 | -64.3% | (2.8x faster) |
| `uutils` | 430.8 ± 85.0 | +23.0% |  |

### numfmt

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 296.3 ± 51.0 |  |  |
| `ZeroLang` | 123.1 ± 27.7 | -58.4% | (2.4x faster) |
| `uutils` | 500.2 ± 94.5 | +68.8% | (1.7x slower) |

### tsort

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 293.2 ± 59.8 |  |  |
| `ZeroLang` | 123.1 ± 27.6 | -58.0% | (2.4x faster) |
| `uutils` | 433.5 ± 85.9 | +47.9% | (1.5x slower) |

### dircolors

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 294.0 ± 52.7 |  |  |
| `ZeroLang` | 124.0 ± 28.5 | -57.8% | (2.4x faster) |
| `uutils` | 455.5 ± 100.0 | +54.9% | (1.5x slower) |

## Throughput

`factor` reads 400 integers. `numfmt --to=si` reads 20000 integers. `tsort` reads a 4000-node graph. `printf` formats 4000 integers in one process. `dircolors -b` prints the default database. `test` and `[` run 3000 file checks. `expr` evaluates 2000 arithmetic expressions.

### test

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 932.4 ± 9.7 |  |  |
| `ZeroLang` | 515.6 ± 8.2 | -44.7% | (1.8x faster) |
| `uutils` | 1536.7 ± 21.3 | +64.8% | (1.6x slower) |

### [

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 939.4 ± 27.9 |  |  |
| `ZeroLang` | 524.2 ± 18.2 | -44.2% | (1.8x faster) |
| `uutils` | 1488.3 ± 59.7 | +58.4% | (1.6x slower) |

### expr

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 860.3 ± 20.3 |  |  |
| `ZeroLang` | 432.9 ± 15.6 | -49.7% | (2.0x faster) |
| `uutils` | 1018.4 ± 94.8 | +18.4% |  |

### printf

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 2.6 ± 0.3 |  |  |
| `ZeroLang` | 5.7 ± 0.4 | +120.1% | (2.2x slower) |
| `uutils` | 6.3 ± 0.4 | +143.2% | (2.4x slower) |

### factor

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 610.7 ± 160.5 |  |  |
| `ZeroLang` | 3678.7 ± 355.3 | +502.4% | (6.0x slower) |
| `uutils` | 1083.5 ± 202.7 | +77.4% | (1.8x slower) |

### numfmt

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 5.1 ± 0.4 |  |  |
| `ZeroLang` | 24.3 ± 1.9 | +371.6% | (4.7x slower) |
| `uutils` | 8.0 ± 0.6 | +55.0% | (1.6x slower) |

### tsort

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 1.2 ± 0.2 |  |  |
| `ZeroLang` | 3.0 ± 0.3 | +146.5% | (2.5x slower) |
| `uutils` | 1.3 ± 0.3 | +10.5% |  |

### dircolors

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 459.6 ± 130.4 |  |  |
| `ZeroLang` | 610.7 ± 145.8 | +32.9% | (1.3x slower) |
| `uutils` | 665.8 ± 170.4 | +44.9% | (1.4x slower) |
