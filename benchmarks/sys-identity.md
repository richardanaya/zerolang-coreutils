# System, identity, and path utilities

ZeroLang binaries compared with GNU coreutils 9.4 and Rust uutils/coreutils.
Startup timings use `--version`.
`/usr/bin/uptime` on this host is procps-ng, so the GNU comparison uses a GNU coreutils 9.4 `uptime` build.

- host: Linux 6.12.120+ x86_64
- cpu: Intel(R) Xeon(R) Processor
- cpus: 4
- gnu: id (GNU coreutils) 9.4
- gnu uptime: uptime (GNU coreutils) 9.4 (local GNU coreutils 9.4 build; size below is stripped)
- uutils: id (uutils coreutils) 0.13.0

| Utility | GNU bytes | ZeroLang bytes |
| --- | ---: | ---: |
| arch | 35336 | 5676 |
| hostid | 35336 | 6498 |
| tty | 35336 | 7411 |
| logname | 35336 | 6529 |
| id | 39432 | 20016 |
| groups | 35336 | 9248 |
| users | 35336 | 6366 |
| uptime | 59768 | 9601 |
| realpath | 43432 | 36336 |
| pathchk | 35336 | 10940 |

uutils `coreutils` multi-call binary: 13681760 bytes.

## Startup

Each command is the utility invoked with `--version`.

### arch

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 467.7 ± 94.9 |  |  |
| `ZeroLang` | 106.8 ± 39.4 | -77.2% | (4.4x faster) |
| `uutils` | 856.3 ± 144.0 | +83.1% | (1.8x slower) |

### hostid

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 462.8 ± 98.3 |  |  |
| `ZeroLang` | 140.6 ± 82.7 | -69.6% | (3.3x faster) |
| `uutils` | 946.5 ± 168.4 | +104.5% | (2.0x slower) |

### tty

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 470.2 ± 122.9 |  |  |
| `ZeroLang` | 128.7 ± 48.2 | -72.6% | (3.7x faster) |
| `uutils` | 896.2 ± 156.1 | +90.6% | (1.9x slower) |

### logname

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 461.1 ± 91.7 |  |  |
| `ZeroLang` | 122.8 ± 49.1 | -73.4% | (3.8x faster) |
| `uutils` | 890.8 ± 163.9 | +93.2% | (1.9x slower) |

### id

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 567.4 ± 94.8 |  |  |
| `ZeroLang` | 128.3 ± 45.9 | -77.4% | (4.4x faster) |
| `uutils` | 1039.3 ± 175.0 | +83.2% | (1.8x slower) |

### groups

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 563.1 ± 119.7 |  |  |
| `ZeroLang` | 139.4 ± 50.9 | -75.2% | (4.0x faster) |
| `uutils` | 952.3 ± 208.2 | +69.1% | (1.7x slower) |

### users

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 432.8 ± 64.3 |  |  |
| `ZeroLang` | 123.3 ± 43.3 | -71.5% | (3.5x faster) |
| `uutils` | 930.4 ± 166.1 | +115.0% | (2.1x slower) |

### uptime

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 443.6 ± 82.6 |  |  |
| `ZeroLang` | 122.5 ± 71.5 | -72.4% | (3.6x faster) |
| `uutils` | 866.4 ± 142.2 | +95.3% | (2.0x slower) |

### realpath

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 453.7 ± 87.1 |  |  |
| `ZeroLang` | 109.0 ± 39.5 | -76.0% | (4.2x faster) |
| `uutils` | 840.1 ± 120.3 | +85.2% | (1.9x slower) |

### pathchk

| Command | Mean Wall Time [µs] | Change | Factor |
|:---|---:|---:|:---|
| `GNU` | 423.3 ± 80.0 |  |  |
| `ZeroLang` | 116.7 ± 43.4 | -72.4% | (3.6x faster) |
| `uutils` | 933.5 ± 148.1 | +120.5% | (2.2x slower) |

ZeroLang matched GNU on each behavior check.
uutils `uptime` printed one space after the clock and one space after `up`; GNU and ZeroLang print two spaces in both places. uutils was still timed.

The ZeroLang syscall table has no `getgroups` name, so `id` and `groups` read supplementary groups from `/proc/self/status`.
This host has no utmp file, so `users` prints an empty line and exits 0, matching GNU coreutils.
`tty` and `logname` ran without a controlling terminal and matched the GNU exit status.

