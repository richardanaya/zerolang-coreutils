# Text and stream benchmarks

Measured with `scripts/bench.sh` on Linux 6.12.120+ x86_64, Intel Xeon, 4 CPUs, 16387336 kB RAM.

Each workload was checked so ZeroLang, GNU coreutils 9.4, and uutils coreutils 0.13.0 produced identical output before timing. Timings are hyperfine means. Startup runs include a small shell wrapper so argument quoting stays exact.

GNU binaries are the system coreutils 9.4 programs. uutils is the 0.13.0 musl multi-call binary, invoked as `coreutils <util>`.

| Utility | Workload | GNU | ZeroLang | uutils | ZeroLang size |
| --- | --- | ---: | ---: | ---: | ---: |
| cat | startup | 798.3 ± 82.9 µs | 505.9 ± 65.3 µs | 1465.9 ± 129.2 µs | 10253 bytes |
| cat | copy 32 MiB text | 3.4 ± 0.3 ms | 3.7 ± 0.7 ms | 2.8 ± 0.4 ms | 10253 bytes |
| head | startup | 775.9 ± 68.7 µs | 494.8 ± 62.1 µs | 1525.3 ± 127.2 µs | 10896 bytes |
| head | first 16 MiB | 3.1 ± 0.3 ms | 1.9 ± 0.2 ms | 2.1 ± 0.3 ms | 10896 bytes |
| tac | startup | 770.5 ± 63.9 µs | 513.9 ± 57.1 µs | 1422.2 ± 161.5 µs | 9310 bytes |
| tac | reverse 32 MiB text | 25.3 ± 1.7 ms | 336.8 ± 37.3 ms | 51.1 ± 0.3 ms | 9310 bytes |
| tr | startup | 821.2 ± 84.0 µs | 530.6 ± 61.5 µs | 1527.6 ± 152.4 µs | 16365 bytes |
| tr | `a-z` to `A-Z`, 32 MiB | 20.4 ± 2.0 ms | 39.8 ± 0.5 ms | 16.8 ± 1.1 ms | 16365 bytes |
| cut | startup | 839.4 ± 129.4 µs | 532.6 ± 83.7 µs | 1543.8 ± 122.5 µs | 12855 bytes |
| cut | first space field, 32 MiB | 67.4 ± 1.5 ms | 256.1 ± 4.2 ms | 63.5 ± 0.8 ms | 12855 bytes |
| uniq | startup | 747.6 ± 55.2 µs | 474.7 ± 36.9 µs | 1362.8 ± 54.1 µs | 13565 bytes |
| uniq | 900000 repeated lines | 23.4 ± 0.6 ms | 116.1 ± 0.6 ms | 73.0 ± 0.2 ms | 13565 bytes |
| nl | startup | 757.0 ± 60.1 µs | 473.6 ± 35.0 µs | 1562.5 ± 448.8 µs | 10916 bytes |
| nl | number 32 MiB text | 81.9 ± 2.6 ms | 606.0 ± 2.2 ms | 130.7 ± 0.4 ms | 10916 bytes |
| seq | startup, `seq 1 10` | 807.5 ± 56.8 µs | 528.5 ± 63.2 µs | 1476.2 ± 93.6 µs | 24134 bytes |
| seq | `seq 1 200000` | 2.7 ± 0.1 ms | 65.3 ± 0.3 ms | 11.5 ± 0.2 ms | 24134 bytes |
| base64 | startup | 834.6 ± 77.8 µs | 532.1 ± 78.6 µs | 1508.0 ± 97.5 µs | 11155 bytes |
| base64 | encode 32 MiB | 32.2 ± 0.8 ms | 1588.3 ± 4.5 ms | 39.8 ± 1.2 ms | 11155 bytes |
| base32 | startup | 803.7 ± 79.9 µs | 503.9 ± 51.9 µs | 1452.6 ± 128.2 µs | 11299 bytes |
| base32 | encode 32 MiB | 36.5 ± 0.8 ms | 1832.2 ± 5.5 ms | 57.6 ± 3.0 ms | 11299 bytes |

ZeroLang startup is faster than GNU and uutils on every utility in this batch. `cat` copy and `head -c` are close to GNU. The slower bulk paths are `tac`, `cut`, `uniq`, `nl`, `seq`, `base64`, and `base32`. `tac` stores one match record per separator. The encoders emit each output byte through the legalized call path.
