# Expression, math, and shell-formatting benchmarks

ZeroLang binaries compared with GNU coreutils 9.13 and Rust uutils/coreutils 0.13.0.
Startup timings use `--version`, except `test` (`test x = x`) and `[` (`[ x = x ]`).
Throughput uses one process where the utility reads stdin or a long argument list. `test`, `[`, and `expr` are timed as 3000 or 2000 repeated invocations.

- host: Linux 7.3.10-5-omarchy x86_64
- cpu: AMD RYZEN AI MAX+ PRO 395 w/ Radeon 8060S
- cpus: 32
- gnu: expr (GNU coreutils) 9.13
- uutils: expr (uutils coreutils) 0.13.0

| Utility | GNU bytes | ZeroLang bytes |
| --- | ---: | ---: |
| test | 64288 | 45600 |
| [ | 64288 | 46673 |
| expr | 60192 | 28947 |
| printf | 76600 | 24087 |
| factor | 76768 | 28480 |
| numfmt | 80768 | 39088 |
| tsort | 52000 | 10633 |
| dircolors | 68456 | 14375 |

uutils `coreutils` multi-call binary: 13681760 bytes.

## Startup

Each command is the utility invoked with `--version`, except `test` and `[`, which compare `x = x`.

### test

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 604.1 ± 124.1 |  |  |
| `ZeroLang` | 244.3 ± 76.4 | -59.6% | (2.5x faster) |
| `uutils` | 1032.5 ± 170.8 | +70.9% | (1.7x slower) |

### [

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 552.7 ± 106.4 |  |  |
| `ZeroLang` | 202.5 ± 30.9 | -63.4% | (2.7x faster) |
| `uutils` | 884.7 ± 139.7 | +60.1% | (1.6x slower) |

### expr

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 715.3 ± 117.1 |  |  |
| `ZeroLang` | 172.4 ± 16.3 | -75.9% | (4.1x faster) |
| `uutils` | 887.6 ± 187.4 | +24.1% |  |

### printf

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 594.8 ± 89.0 |  |  |
| `ZeroLang` | 227.0 ± 160.2 | -61.8% | (2.6x faster) |
| `uutils` | 945.3 ± 152.8 | +58.9% | (1.6x slower) |

### factor

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 735.6 ± 84.5 |  |  |
| `ZeroLang` | 241.8 ± 140.5 | -67.1% | (3.0x faster) |
| `uutils` | 844.9 ± 171.7 | +14.9% |  |

### numfmt

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 607.5 ± 107.3 |  |  |
| `ZeroLang` | 204.2 ± 47.9 | -66.4% | (3.0x faster) |
| `uutils` | 1066.2 ± 244.2 | +75.5% | (1.8x slower) |

### tsort

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 584.2 ± 73.2 |  |  |
| `ZeroLang` | 184.7 ± 32.5 | -68.4% | (3.2x faster) |
| `uutils` | 921.7 ± 232.9 | +57.8% | (1.6x slower) |

### dircolors

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 611.7 ± 117.4 |  |  |
| `ZeroLang` | 199.4 ± 24.1 | -67.4% | (3.1x faster) |
| `uutils` | 990.2 ± 224.7 | +61.9% | (1.6x slower) |

## Throughput

`factor` reads 400 integers. `numfmt --to=si` reads 20000 integers. `tsort` reads a 4000-node graph. `printf` formats 4000 integers in one process. `dircolors -b` prints the default database. `test` and `[` run 3000 file checks. `expr` evaluates 2000 arithmetic expressions.

### test

| Command | Mean Wall Time [s] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 1.703 ± 0.072 |  |  |
| `ZeroLang` | 0.813 ± 0.012 | -52.2% | (2.1x faster) |
| `uutils` | 2.791 ± 0.042 | +63.9% | (1.6x slower) |

### [

| Command | Mean Wall Time [s] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 1.800 ± 0.191 |  |  |
| `ZeroLang` | 0.788 ± 0.009 | -56.2% | (2.3x faster) |
| `uutils` | 2.636 ± 0.050 | +46.5% | (1.5x slower) |

### expr

| Command | Mean Wall Time [s] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 1.603 ± 0.021 |  |  |
| `ZeroLang` | 0.653 ± 0.008 | -59.3% | (2.5x faster) |
| `uutils` | 1.932 ± 0.023 | +20.5% |  |

### printf

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 3.8 ± 0.4 |  |  |
| `ZeroLang` | 3.0 ± 0.6 | -20.4% |  |
| `uutils` | 8.8 ± 2.2 | +129.7% | (2.3x slower) |

### factor

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 1.2 ± 0.3 |  |  |
| `ZeroLang` | 0.8 ± 0.2 | -31.8% | (1.5x faster) |
| `uutils` | 2.0 ± 0.3 | +66.6% | (1.7x slower) |

### numfmt

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 7.4 ± 1.1 |  |  |
| `ZeroLang` | 0.7 ± 0.1 | -90.2% | (10.2x faster) |
| `uutils` | 10.7 ± 2.4 | +45.8% | (1.5x slower) |

### tsort

| Command | Mean Wall Time [ms] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 2.4 ± 0.5 |  |  |
| `ZeroLang` | 0.8 ± 0.1 | -66.3% | (3.0x faster) |
| `uutils` | 2.3 ± 0.3 | -3.1% |  |

### dircolors

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 807.9 ± 348.1 |  |  |
| `ZeroLang` | 442.5 ± 93.9 | -45.2% | (1.8x faster) |
| `uutils` | 1085.9 ± 131.0 | +34.4% | (1.3x slower) |
