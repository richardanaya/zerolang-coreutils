# Text and stream benchmarks

Measured on Linux 7.3.10-5-omarchy x86_64, AMD RYZEN AI MAX+ PRO 395 w/ Radeon 8060S, 32 CPUs, 98618560 kB RAM.

Each workload was checked so ZeroLang and GNU coreutils 9.13 produced identical output before timing. Timings are hyperfine means (`--warmup 2 --min-runs 8`).

GNU binaries are GNU coreutils 9.13 (`cat (GNU coreutils) 9.13`). uutils is the 0.13.0 musl multi-call binary, invoked as `coreutils <util>`.

| Utility | Workload | GNU | ZeroLang | uutils | ZeroLang size |
| --- | --- | ---: | ---: | ---: | ---: |
| cat | startup | 862.0 ± 256.2 µs | 472.8 ± 148.5 µs | 1.3 ± 0.4 ms | 9678 bytes |
| cat | copy 32 MiB text | 1.3 ± 0.3 ms | 877.0 ± 158.6 µs | 1.9 ± 0.4 ms | 9678 bytes |
| head | startup | 773.5 ± 273.7 µs | 476.5 ± 338.6 µs | 1.3 ± 0.2 ms | 10896 bytes |
| head | first 16 MiB | 3.3 ± 0.6 ms | 1.4 ± 0.2 ms | 1.6 ± 0.3 ms | 10896 bytes |
| tac | startup | 766.1 ± 229.6 µs | 410.7 ± 127.4 µs | 1.3 ± 0.3 ms | 18671 bytes |
| tac | reverse 32 MiB text | 17.4 ± 3.2 ms | 7.6 ± 1.0 ms | 24.0 ± 1.7 ms | 18671 bytes |
| tr | startup | 756.8 ± 272.5 µs | 284.0 ± 228.9 µs | 1.2 ± 0.7 ms | 22202 bytes |
| tr | `a-z` to `A-Z`, 32 MiB | 13.9 ± 1.0 ms | 4.4 ± 0.9 ms | 11.9 ± 1.1 ms | 22202 bytes |
| cut | startup | 875.2 ± 327.0 µs | 402.2 ± 173.2 µs | 1.5 ± 0.3 ms | 21561 bytes |
| cut | first space field, 32 MiB | 11.6 ± 1.5 ms | 7.8 ± 1.7 ms | 33.1 ± 2.4 ms | 21561 bytes |
| uniq | startup | 797.8 ± 234.9 µs | 411.6 ± 133.3 µs | 1.4 ± 0.3 ms | 19197 bytes |
| uniq | 900000 repeated lines | 15.4 ± 2.6 ms | 5.7 ± 1.2 ms | 27.7 ± 1.7 ms | 19197 bytes |
| nl | startup | 871.0 ± 195.5 µs | 495.3 ± 138.2 µs | 1.5 ± 0.3 ms | 19154 bytes |
| nl | number 32 MiB text | 46.3 ± 2.5 ms | 8.0 ± 1.3 ms | 54.6 ± 3.1 ms | 19154 bytes |
| seq | startup, `seq 1 10` | 886.8 ± 493.9 µs | 426.9 ± 286.2 µs | 1.2 ± 0.3 ms | 21339 bytes |
| seq | `seq 1 200000` | 3.0 ± 0.4 ms | 794.4 ± 230.7 µs | 6.1 ± 1.6 ms | 21339 bytes |
| base64 | startup | 864.7 ± 199.2 µs | 517.7 ± 175.7 µs | 1.4 ± 0.4 ms | 25084 bytes |
| base64 | encode 32 MiB | 20.1 ± 2.0 ms | 10.8 ± 2.6 ms | 16.5 ± 2.0 ms | 25084 bytes |
| base32 | startup | 717.8 ± 146.1 µs | 318.2 ± 128.3 µs | 1.4 ± 0.3 ms | 25713 bytes |
| base32 | encode 32 MiB | 25.5 ± 1.6 ms | 11.5 ± 1.2 ms | 30.2 ± 2.3 ms | 25713 bytes |
