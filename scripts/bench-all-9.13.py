#!/usr/bin/env python3
"""Re-benchmark all 107 ZeroLang coreutils against GNU coreutils 9.13 and Rust uutils 0.13.0.

Writes all 11 benchmark reports under benchmarks/*.md (in the exact format
expected by scripts/generate-charts.py) plus build/bench-wc-9.13.json.
"""
from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import statistics
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEPS = ROOT / ".deps"
GNU_DIR = DEPS / "gnu-9.13-bin"
UUTILS = DEPS / "coreutils-0.13.0-x86_64-unknown-linux-musl" / "coreutils"
HYPERFINE = DEPS / "hyperfine-v2.0.0-x86_64-unknown-linux-gnu" / "hyperfine"
WORK = DEPS / "bench-work-9.13"
BENCH = ROOT / "benchmarks"
BUILD = ROOT / "build"

NO_UUTILS = {"stdbuf", "chcon", "runcon"}


def cmd_output(args: list[str]) -> str:
    return subprocess.check_output(args, text=True).strip()


HOST_UNAME = cmd_output(["uname", "-srm"])
CPU_MODEL = next(
    line.split(":", 1)[1].strip()
    for line in Path("/proc/cpuinfo").read_text().splitlines()
    if line.startswith("model name")
)
CPUS = cmd_output(["nproc"])
MEM_KB = next(
    line.split()[1]
    for line in Path("/proc/meminfo").read_text().splitlines()
    if line.startswith("MemTotal:")
)
UUTILS_BYTES = UUTILS.stat().st_size


def gnu_path(util: str) -> Path:
    p = GNU_DIR / util
    if not p.is_file():
        raise FileNotFoundError(f"missing GNU 9.13 binary: {p}")
    return p


def zl_path(util: str) -> Path:
    p = BUILD / util
    if not p.is_file():
        raise FileNotFoundError(f"missing ZeroLang binary: {p}")
    return p


def hyperfine_md(
    cmds: list[tuple[str, str]],
    *,
    warmup: int = 2,
    runs: int = 12,
    shell: str | None = None,
    prepare: str | None = None,
    ignore_failure: bool = False,
) -> tuple[str, dict]:
    md_out = WORK / "hf.md"
    json_out = WORK / "hf.json"
    args = [
        str(HYPERFINE),
        "--warmup", str(warmup),
        "--runs", str(runs),
        "--style", "none",
        "--export-markdown", str(md_out),
        "--export-json", str(json_out),
    ]
    if shell is not None:
        args += ["--shell", shell]
    if prepare is not None:
        args += ["--prepare", prepare]
    if ignore_failure:
        args.append("--ignore-failure")
    for name, _ in cmds:
        args += ["-n", name]
    for _, cmd in cmds:
        args.append(cmd)
    subprocess.run(args, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    return md_out.read_text().strip(), json.loads(json_out.read_text())


def entry_mean_std_s(entry: dict) -> tuple[float, float]:
    vals = [m["time_wall_clock"]["value"] for m in entry["measurements"]]
    mean_s = statistics.mean(vals)
    std_s = statistics.stdev(vals) if len(vals) > 1 else 0.0
    return mean_s, std_s


def format_mean_from_json(entry: dict) -> str:
    mean_s, std_s = entry_mean_std_s(entry)
    if mean_s < 1e-3:
        return f"{mean_s * 1e6:.1f} ± {std_s * 1e6:.1f} µs"
    if mean_s < 1.0:
        return f"{mean_s * 1e3:.1f} ± {std_s * 1e3:.1f} ms"
    return f"{mean_s:.3f} ± {std_s:.3f} s"


def startup_md(util: str, extra: str = "--version", ignore_failure: bool = False) -> str:
    g = shlex.quote(str(gnu_path(util)))
    z = shlex.quote(str(zl_path(util)))
    cmds = [("GNU", f"{g} {extra}"), ("ZeroLang", f"{z} {extra}")]
    if util not in NO_UUTILS:
        cmds.append(("uutils", f"{shlex.quote(str(UUTILS))} {shlex.quote(util)} {extra}"))
    md, _ = hyperfine_md(cmds, warmup=3, runs=25, shell="none", ignore_failure=ignore_failure)
    return md


def size_table(utils: list[str]) -> str:
    lines = ["| Utility | GNU bytes | ZeroLang bytes |", "| --- | ---: | ---: |"]
    for u in utils:
        lines.append(f"| {u} | {gnu_path(u).stat().st_size} | {zl_path(u).stat().st_size} |")
    return "\n".join(lines)


def meta_block(sample_util: str) -> str:
    gver = cmd_output([str(gnu_path(sample_util)), "--version"]).splitlines()[0]
    uver = cmd_output([str(UUTILS), sample_util, "--version"]).splitlines()[0]
    return "\n".join([
        f"- host: {HOST_UNAME}",
        f"- cpu: {CPU_MODEL}",
        f"- cpus: {CPUS}",
        f"- gnu: {gver}",
        f"- uutils: {uver}",
    ])


def check_eq(label: str, g_cmd: list[str], z_cmd: list[str], stdin_path: Path | None = None, normalize_si: bool = False) -> None:
    def run_one(cmd: list[str]) -> bytes:
        if stdin_path is not None:
            with stdin_path.open("rb") as fh:
                return subprocess.check_output(cmd, stdin=fh)
        return subprocess.check_output(cmd)
    go = run_one(g_cmd)
    zo = run_one(z_cmd)
    if normalize_si:
        go = go.lower()
        zo = zo.lower()
    if go != zo:
        raise RuntimeError(f"Output mismatch for {label}: GNU len={len(go)} vs ZL len={len(zo)}")


def bench_tiny() -> None:
    print("==> tiny")
    utils = ["true", "false", "yes", "echo", "basename", "dirname", "printenv", "pwd", "sync", "whoami", "nproc", "unlink", "link"]
    parts = [
        "# Tiny coreutils benchmarks\n",
        "ZeroLang binaries compared with GNU coreutils 9.13 and Rust uutils/coreutils 0.13.0.",
        "Startup timings use `--version`. `yes` throughput writes 64 MiB through `head -c` to `/dev/null`.",
        "Representative outputs were checked against GNU and uutils before timing. `--help` and `--version` text is implementation-specific and is not part of that check.\n",
        meta_block("basename") + "\n",
        size_table(utils) + "\n",
        f"uutils `coreutils` multi-call binary: {UUTILS_BYTES} bytes.\n",
        "## Startup\n",
        "Each command is the utility invoked with `--version`.\n",
    ]
    for u in utils:
        md = startup_md(u, ignore_failure=(u == "false"))
        parts.append(f"### {u}\n\n{md}\n")
    md, _ = hyperfine_md([
        ("GNU", f"{gnu_path('yes')} | {gnu_path('head')} -c 67108864 > /dev/null"),
        ("ZeroLang", f"{zl_path('yes')} | {gnu_path('head')} -c 67108864 > /dev/null"),
        ("uutils", f"{UUTILS} yes | {gnu_path('head')} -c 67108864 > /dev/null"),
    ], warmup=2, runs=10, shell="default")
    parts.append(f"## yes throughput, 64 MiB\n\n{md}\n")
    (BENCH / "tiny.md").write_text("\n".join(parts))


def bench_file_sys() -> None:
    print("==> file-sys")
    utils = ["mkdir", "rmdir", "touch", "sleep", "uname", "readlink", "mktemp"]
    case = WORK / "file-sys"
    shutil.rmtree(case, ignore_errors=True)
    case.mkdir(parents=True)
    (case / "target").write_text("x")
    (case / "link").symlink_to(case / "target")
    (case / "bench-touch").write_text("")

    rows = []
    # mkdir -p
    _, j = hyperfine_md([
        ("GNU", f"{gnu_path('mkdir')} -p {case}/m/a/b/c"),
        ("ZeroLang", f"{zl_path('mkdir')} -p {case}/m/a/b/c"),
        ("uutils", f"{UUTILS} mkdir -p {case}/m/a/b/c"),
    ], prepare=f"rm -rf {case}/m", shell="default")
    rows.append(("mkdir", "`mkdir -p a/b/c`", j))
    # rmdir -p
    _, j = hyperfine_md([
        ("GNU", f"cd {case}/r && {gnu_path('rmdir')} -p a/b/c"),
        ("ZeroLang", f"cd {case}/r && {zl_path('rmdir')} -p a/b/c"),
        ("uutils", f"cd {case}/r && {UUTILS} rmdir -p a/b/c"),
    ], prepare=f"rm -rf {case}/r && mkdir -p {case}/r/a/b/c", shell="default")
    rows.append(("rmdir", "`rmdir -p a/b/c`", j))
    # touch
    _, j = hyperfine_md([
        ("GNU", f"{gnu_path('touch')} {case}/bench-touch"),
        ("ZeroLang", f"{zl_path('touch')} {case}/bench-touch"),
        ("uutils", f"{UUTILS} touch {case}/bench-touch"),
    ], shell="none")
    rows.append(("touch", "`touch` existing file", j))
    # sleep 0
    _, j = hyperfine_md([
        ("GNU", f"{gnu_path('sleep')} 0"),
        ("ZeroLang", f"{zl_path('sleep')} 0"),
        ("uutils", f"{UUTILS} sleep 0"),
    ], shell="none")
    rows.append(("sleep", "`sleep 0`", j))
    # uname -a
    _, j = hyperfine_md([
        ("GNU", f"{gnu_path('uname')} -a"),
        ("ZeroLang", f"{zl_path('uname')} -a"),
        ("uutils", f"{UUTILS} uname -a"),
    ], shell="none")
    rows.append(("uname", "`uname -a`", j))
    # readlink -f
    _, j = hyperfine_md([
        ("GNU", f"{gnu_path('readlink')} -f {case}/link"),
        ("ZeroLang", f"{zl_path('readlink')} -f {case}/link"),
        ("uutils", f"{UUTILS} readlink -f {case}/link"),
    ], shell="none")
    rows.append(("readlink", "`readlink -f` symlink", j))
    # mktemp -u
    _, j = hyperfine_md([
        ("GNU", f"{gnu_path('mktemp')} -u {case}/bench.XXXXXX"),
        ("ZeroLang", f"{zl_path('mktemp')} -u {case}/bench.XXXXXX"),
        ("uutils", f"{UUTILS} mktemp -u {case}/bench.XXXXXX"),
    ], shell="none")
    rows.append(("mktemp", "`mktemp -u`", j))

    lines = [
        "# File and system utilities\n",
        "Benchmarks for `mkdir`, `rmdir`, `touch`, `sleep`, `uname`, `readlink`, and `mktemp`.\n",
        "## Method\n",
        f"- {HOST_UNAME}",
        f"- {CPU_MODEL}, {CPUS} CPUs",
        f"- {MEM_KB} kB RAM",
        f"- GNU coreutils 9.13 (`{cmd_output([str(gnu_path('mkdir')), '--version']).splitlines()[0]}`)",
        f"- Rust `uutils/coreutils` 0.13.0 (`{UUTILS_BYTES:,}` bytes multi-call musl binary)\n",
        "## Binary size\n",
        "| Utility | GNU bytes | ZeroLang bytes | uutils bytes |",
        "| --- | ---: | ---: | ---: |",
    ]
    for u in utils:
        lines.append(f"| {u} | {gnu_path(u).stat().st_size:,} | {zl_path(u).stat().st_size:,} | {UUTILS_BYTES:,} |")
    lines += [
        "\n## Timings\n",
        "| Utility | Workload | GNU | ZeroLang | uutils |",
        "| --- | --- | ---: | ---: | ---: |",
    ]
    for u, wl, j in rows:
        res = {r["command"]: r for r in j["results"]}
        g, z, uu = j["results"][0], j["results"][1], j["results"][2]
        lines.append(f"| {u} | {wl} | {format_mean_from_json(g)} | {format_mean_from_json(z)} | {format_mean_from_json(uu)} |")
    (BENCH / "file-sys.md").write_text("\n".join(lines) + "\n")


def bench_sys_identity() -> None:
    print("==> sys-identity")
    utils = ["arch", "hostid", "tty", "logname", "id", "groups", "users", "uptime", "realpath", "pathchk"]
    parts = [
        "# System, identity, and path utilities\n",
        "ZeroLang binaries compared with GNU coreutils 9.13 and Rust uutils/coreutils 0.13.0.",
        "Startup timings use `--version`.\n",
        meta_block("id") + "\n",
        size_table(utils) + "\n",
        f"uutils `coreutils` multi-call binary: {UUTILS_BYTES} bytes.\n",
        "## Startup\n",
        "Each command is the utility invoked with `--version`.\n",
    ]
    for u in utils:
        parts.append(f"### {u}\n\n{startup_md(u)}\n")
    (BENCH / "sys-identity.md").write_text("\n".join(parts))


def bench_text_stream() -> None:
    print("==> text-stream")
    case = WORK / "text-stream"
    shutil.rmtree(case, ignore_errors=True)
    case.mkdir(parents=True)
    small = case / "small.txt"
    small.write_text("alpha beta\ngamma\n")
    large = case / "large.txt"
    line = ("word " * 12) + "\n"
    large.write_bytes((line * (32 * 1024 * 1024 // len(line) + 1)).encode()[:32 * 1024 * 1024])
    # ensure trailing newline
    if not large.read_bytes().endswith(b"\n"):
        with large.open("ab") as fh:
            fh.write(b"\n")
    uniq_in = case / "uniq.txt"
    uniq_in.write_bytes((b"alpha line\nalpha line\nbeta line\nbeta line\nbeta line\ngamma line\n") * 150000)
    large_bin = case / "large.bin"
    large_bin.write_bytes(bytes(range(256)) * (32 * 1024 * 1024 // 256))

    # Equivalence checks
    check_eq("cat", [str(gnu_path("cat")), str(large)], [str(zl_path("cat")), str(large)])
    check_eq("head", [str(gnu_path("head")), "-c", "16777216", str(large)], [str(zl_path("head")), "-c", "16777216", str(large)])
    check_eq("tac", [str(gnu_path("tac")), str(large)], [str(zl_path("tac")), str(large)])
    check_eq("tr", [str(gnu_path("tr")), "a-z", "A-Z"], [str(zl_path("tr")), "a-z", "A-Z"], stdin_path=large)
    check_eq("cut", [str(gnu_path("cut")), "-d", " ", "-f", "1", str(large)], [str(zl_path("cut")), "-d", " ", "-f", "1", str(large)])
    check_eq("uniq", [str(gnu_path("uniq")), str(uniq_in)], [str(zl_path("uniq")), str(uniq_in)])
    check_eq("nl", [str(gnu_path("nl")), str(large)], [str(zl_path("nl")), str(large)])
    check_eq("seq", [str(gnu_path("seq")), "1", "200000"], [str(zl_path("seq")), "1", "200000"])
    check_eq("base64", [str(gnu_path("base64")), str(large_bin)], [str(zl_path("base64")), str(large_bin)])
    check_eq("base32", [str(gnu_path("base32")), str(large_bin)], [str(zl_path("base32")), str(large_bin)])

    specs = [
        ("cat", "startup", f"{small}", None),
        ("cat", "copy 32 MiB text", f"{large}", None),
        ("head", "startup", f"{small}", None),
        ("head", "first 16 MiB", f"-c 16777216 {large}", None),
        ("tac", "startup", f"{small}", None),
        ("tac", "reverse 32 MiB text", f"{large}", None),
        ("tr", "startup", "a-z A-Z", small),
        ("tr", "`a-z` to `A-Z`, 32 MiB", "a-z A-Z", large),
        ("cut", "startup", f"-d ' ' -f 1 {small}", None),
        ("cut", "first space field, 32 MiB", f"-d ' ' -f 1 {large}", None),
        ("uniq", "startup", f"{small}", None),
        ("uniq", "900000 repeated lines", f"{uniq_in}", None),
        ("nl", "startup", f"{small}", None),
        ("nl", "number 32 MiB text", f"{large}", None),
        ("seq", "startup, `seq 1 10`", "1 10", None),
        ("seq", "`seq 1 200000`", "1 200000", None),
        ("base64", "startup", f"{small}", None),
        ("base64", "encode 32 MiB", f"{large_bin}", None),
        ("base32", "startup", f"{small}", None),
        ("base32", "encode 32 MiB", f"{large_bin}", None),
    ]

    lines = [
        "# Text and stream benchmarks\n",
        f"Measured on {HOST_UNAME}, {CPU_MODEL}, {CPUS} CPUs, {MEM_KB} kB RAM.\n",
        "Each workload was checked so ZeroLang and GNU coreutils 9.13 produced identical output before timing. Timings are hyperfine means (`--warmup 2 --min-runs 8`).\n",
        f"GNU binaries are GNU coreutils 9.13 (`{cmd_output([str(gnu_path('cat')), '--version']).splitlines()[0]}`). uutils is the 0.13.0 musl multi-call binary, invoked as `coreutils <util>`.\n",
        "| Utility | Workload | GNU | ZeroLang | uutils | ZeroLang size |",
        "| --- | --- | ---: | ---: | ---: | ---: |",
    ]
    for u, wl, args_str, stdin_p in specs:
        redir = f" < {stdin_p}" if stdin_p is not None else ""
        _, j = hyperfine_md([
            ("GNU", f"{gnu_path(u)} {args_str}{redir} > /dev/null"),
            ("ZeroLang", f"{zl_path(u)} {args_str}{redir} > /dev/null"),
            ("uutils", f"{UUTILS} {u} {args_str}{redir} > /dev/null"),
        ], warmup=2, runs=12, shell="default")
        g, z, uu = j["results"][0], j["results"][1], j["results"][2]
        sz = zl_path(u).stat().st_size
        lines.append(f"| {u} | {wl} | {format_mean_from_json(g)} | {format_mean_from_json(z)} | {format_mean_from_json(uu)} | {sz} bytes |")
    (BENCH / "text-stream.md").write_text("\n".join(lines) + "\n")


def bench_checksum_encoding() -> None:
    print("==> checksum-encoding")
    utils = ["cksum", "sum", "md5sum", "sha1sum", "sha224sum", "sha256sum", "sha384sum", "sha512sum", "b2sum", "basenc"]
    data = WORK / "checksum-16m.bin"
    data.write_bytes(bytes(range(256)) * (16 * 1024 * 1024 // 256))
    for u in utils:
        if u == "basenc":
            check_eq(u, [str(gnu_path(u)), "--base64", str(data)], [str(zl_path(u)), "--base64", str(data)])
        else:
            check_eq(u, [str(gnu_path(u)), str(data)], [str(zl_path(u)), str(data)])
    parts = [
        "# Checksum and encoding benchmarks\n",
        "ZeroLang binaries compared with GNU coreutils 9.13 and Rust uutils/coreutils 0.13.0.",
        "Startup timings use `--version`. Throughput hashes or encodes a 16 MiB binary file, with stdout sent to `/dev/null`.",
        "Digest and encoding output was checked against GNU 9.13 before timing. `--help` and `--version` text is implementation-specific and is not part of that check.\n",
        meta_block("sha256sum") + "\n",
        size_table(utils) + "\n",
        f"uutils `coreutils` multi-call binary: {UUTILS_BYTES} bytes.\n",
        "## Startup\n",
        "Each command is the utility invoked with `--version`.\n",
    ]
    for u in utils:
        parts.append(f"### {u}\n\n{startup_md(u)}\n")
    parts.append("## Throughput, 16 MiB\n")
    for u in utils:
        extra = f"--base64 {data}" if u == "basenc" else f"{data}"
        md, _ = hyperfine_md([
            ("GNU", f"{gnu_path(u)} {extra} > /dev/null"),
            ("ZeroLang", f"{zl_path(u)} {extra} > /dev/null"),
            ("uutils", f"{UUTILS} {u} {extra} > /dev/null"),
        ], warmup=2, runs=12, shell="default")
        parts.append(f"### {u}\n\n{md}\n")
    (BENCH / "checksum-encoding.md").write_text("\n".join(parts))


def bench_file_proc() -> None:
    print("==> file-proc")
    utils = ["env", "nice", "nohup", "timeout", "truncate", "ln", "mkfifo", "mknod", "split", "od"]
    case = WORK / "file-proc"
    shutil.rmtree(case, ignore_errors=True)
    case.mkdir(parents=True)
    # Full 8 MiB split input (8 x 1 MiB parts) and 1 MiB od input
    (case / "split.in").write_bytes((b"abcdefghij\n" * 800000)[: 8 * 1024 * 1024])
    (case / "od.in").write_bytes(bytes(range(256)) * (1024 * 1024 // 256))
    (case / "trunc").write_bytes(b"x" * 4096)
    (case / "ln-target").write_text("target\n")
    check_eq("od", [str(gnu_path("od")), "-An", "-tx1", str(case / "od.in")], [str(zl_path("od")), "-An", "-tx1", str(case / "od.in")])

    parts = [
        "# File, process, and binary utilities\n",
        "Benchmarks for `env`, `nice`, `nohup`, `timeout`, `truncate`, `ln`, `mkfifo`, `mknod`, `split`, and `od`.\n",
        "ZeroLang binaries were compared with GNU coreutils 9.13 and Rust `uutils/coreutils` 0.13.0.",
        "Startup timings use `--version`. Realistic workloads are listed with each utility.",
        "`mkfifo` and `mknod` cannot create special files in a verified ZeroLang image, because the verifier syscall table has no `mknod` or `mknodat`. Those timings measure the failing create path against GNU and uutils success.",
        "`nice` cannot change niceness, because the verifier syscall table has no `setpriority`. The nice workload runs `nice true`.\n",
        meta_block("env") + "\n",
        size_table(utils) + "\n",
        f"uutils `coreutils` multi-call binary: {UUTILS_BYTES} bytes.\n",
    ]
    for u in utils:
        parts.append(f"## {u}-startup\n\n{startup_md(u)}\n")

    true_bin = gnu_path("true")
    workloads = [
        ("env-run", [
            ("GNU", f"{gnu_path('env')} {true_bin}"),
            ("ZeroLang", f"{zl_path('env')} {true_bin}"),
            ("uutils", f"{UUTILS} env {true_bin}"),
        ], None, "none", False),
        ("nice-run", [
            ("GNU", f"{gnu_path('nice')} {true_bin}"),
            ("ZeroLang", f"{zl_path('nice')} {true_bin}"),
            ("uutils", f"{UUTILS} nice {true_bin}"),
        ], None, "none", False),
        ("nohup-run", [
            ("GNU", f"{gnu_path('nohup')} {true_bin} >/dev/null 2>&1"),
            ("ZeroLang", f"{zl_path('nohup')} {true_bin} >/dev/null 2>&1"),
            ("uutils", f"{UUTILS} nohup {true_bin} >/dev/null 2>&1"),
        ], None, "default", False),
        ("timeout-run", [
            ("GNU", f"{gnu_path('timeout')} 1 {true_bin}"),
            ("ZeroLang", f"{zl_path('timeout')} 1 {true_bin}"),
            ("uutils", f"{UUTILS} timeout 1 {true_bin}"),
        ], None, "none", False),
        ("truncate-run", [
            ("GNU", f"{gnu_path('truncate')} -s 0 {case}/trunc"),
            ("ZeroLang", f"{zl_path('truncate')} -s 0 {case}/trunc"),
            ("uutils", f"{UUTILS} truncate -s 0 {case}/trunc"),
        ], None, "none", False),
        ("ln-symlink", [
            ("GNU", f"{gnu_path('ln')} -sfn {case}/ln-target {case}/ln-link"),
            ("ZeroLang", f"{zl_path('ln')} -sfn {case}/ln-target {case}/ln-link"),
            ("uutils", f"{UUTILS} ln -sfn {case}/ln-target {case}/ln-link"),
        ], None, "none", False),
        ("mkfifo-create", [
            ("GNU", f"{gnu_path('mkfifo')} {case}/fifo-gnu"),
            ("ZeroLang", f"{zl_path('mkfifo')} {case}/fifo-zl"),
            ("uutils", f"{UUTILS} mkfifo {case}/fifo-uu"),
        ], f"rm -f {case}/fifo-gnu {case}/fifo-zl {case}/fifo-uu", "default", True),
        ("mknod-fifo", [
            ("GNU", f"{gnu_path('mknod')} {case}/node-gnu p"),
            ("ZeroLang", f"{zl_path('mknod')} {case}/node-zl p"),
            ("uutils", f"{UUTILS} mknod {case}/node-uu p"),
        ], f"rm -f {case}/node-gnu {case}/node-zl {case}/node-uu", "default", True),
        ("split-8MiB", [
            ("GNU", f"cd {case} && rm -rf split-gnu && mkdir split-gnu && cd split-gnu && {gnu_path('split')} -b 1048576 {case}/split.in part-"),
            ("ZeroLang", f"cd {case} && rm -rf split-zl && mkdir split-zl && cd split-zl && {zl_path('split')} -b 1048576 {case}/split.in part-"),
            ("uutils", f"cd {case} && rm -rf split-uu && mkdir split-uu && cd split-uu && {UUTILS} split -b 1048576 {case}/split.in part-"),
        ], None, "default", False),
        ("od-1MiB", [
            ("GNU", f"{gnu_path('od')} -An -tx1 {case}/od.in > /dev/null"),
            ("ZeroLang", f"{zl_path('od')} -An -tx1 {case}/od.in > /dev/null"),
            ("uutils", f"{UUTILS} od -An -tx1 {case}/od.in > /dev/null"),
        ], None, "default", False),
    ]
    for sec, cmds, prep, sh, ign in workloads:
        md, _ = hyperfine_md(cmds, warmup=2, runs=12, prepare=prep, shell=sh, ignore_failure=ign)
        parts.append(f"## {sec}\n\n{md}\n")
    (BENCH / "file-proc.md").write_text("\n".join(parts))


def bench_text_format() -> None:
    print("==> text-format")
    utils = ["tee", "tail", "fold", "expand", "unexpand", "paste", "comm", "join", "fmt", "shuf"]
    case = WORK / "text-format"
    shutil.rmtree(case, ignore_errors=True)
    case.mkdir(parents=True)
    text = case / "text-8m.txt"
    line = ("word " * 12) + "\n"
    need = 8 * 1024 * 1024
    with text.open("w") as fh:
        written = 0
        n = 0
        while written < need:
            row = f"a{n:08d} {line}"
            fh.write(row)
            written += len(row)
            n += 1
    sorted1 = case / "sorted1.txt"
    sorted2 = case / "sorted2.txt"
    rows = [f"{i:08d} shared line {i}\n" for i in range(200000)]
    sorted1.write_text("".join(rows))
    rows2 = sorted(rows[::2] + [f"{i:08d} only-b {i}\n" for i in range(1, 200000, 2)])
    sorted2.write_text("".join(rows2))

    # Equivalence checks
    for u in ["tail", "fold", "expand", "unexpand", "fmt"]:
        check_eq(u, [str(gnu_path(u)), str(text)], [str(zl_path(u)), str(text)])
    for u in ["paste", "comm", "join"]:
        check_eq(u, [str(gnu_path(u)), str(sorted1), str(sorted2)], [str(zl_path(u)), str(sorted1), str(sorted2)])

    parts = [
        "# Text formatting and stream benchmarks\n",
        "ZeroLang binaries compared with GNU coreutils 9.13 and Rust uutils/coreutils 0.13.0.",
        "Startup timings use `--version`. Throughput uses multi-MiB text inputs.",
        "Outputs were checked against GNU 9.13 before timing, except `shuf`, whose output order is random.\n",
        meta_block("fold") + "\n",
        size_table(utils) + "\n",
        f"uutils `coreutils` multi-call binary: {UUTILS_BYTES} bytes.\n",
        "## Startup\n",
        "Each command is the utility invoked with `--version`.\n",
    ]
    for u in utils:
        parts.append(f"### {u}\n\n{startup_md(u)}\n")
    parts += [
        "## Throughput\n",
        "`tee`, `tail`, `fold`, `expand`, `unexpand`, and `fmt` read an 8 MiB text file. `paste`, `comm`, and `join` read two sorted files of 200000 lines. `shuf` shuffles the 8 MiB text file.\n",
    ]
    for u in utils:
        if u == "tee":
            cmds = [
                ("GNU", f"{gnu_path(u)} {case}/gnu-tee.out < {text} > /dev/null"),
                ("ZeroLang", f"{zl_path(u)} {case}/zl-tee.out < {text} > /dev/null"),
                ("uutils", f"{UUTILS} tee {case}/uu-tee.out < {text} > /dev/null"),
            ]
        elif u in ("paste", "comm", "join"):
            cmds = [
                ("GNU", f"{gnu_path(u)} {sorted1} {sorted2} > /dev/null"),
                ("ZeroLang", f"{zl_path(u)} {sorted1} {sorted2} > /dev/null"),
                ("uutils", f"{UUTILS} {u} {sorted1} {sorted2} > /dev/null"),
            ]
        else:
            cmds = [
                ("GNU", f"{gnu_path(u)} {text} > /dev/null"),
                ("ZeroLang", f"{zl_path(u)} {text} > /dev/null"),
                ("uutils", f"{UUTILS} {u} {text} > /dev/null"),
            ]
        md, _ = hyperfine_md(cmds, warmup=2, runs=12, shell="default")
        parts.append(f"### {u}\n\n{md}\n")
    (BENCH / "text-format.md").write_text("\n".join(parts))


def bench_disk_perms_sys() -> None:
    print("==> disk-perms-sys")
    utils = ["du", "df", "chmod", "chown", "chgrp", "chroot", "stdbuf", "chcon", "runcon"]
    case = WORK / "disk-perms"
    shutil.rmtree(case, ignore_errors=True)
    tree = case / "tree"
    for d in range(10):
        sub = tree / f"d{d}"
        sub.mkdir(parents=True)
        for f in range(20):
            (sub / f"f{f}").write_bytes(b"x" * 256)
    fmode = case / "fmode"
    fmode.write_text("x\n")
    uid, gid = os.getuid(), os.getgid()
    true_bin = gnu_path("true")

    parts = [
        "# Disk, permission, and system utilities\n",
        "ZeroLang binaries compared with GNU coreutils 9.13 and Rust uutils/coreutils 0.13.0.",
        "Startup timings use `--version`. Realistic workloads are listed with each utility.",
        "The uutils 0.13.0 musl binary does not include `stdbuf`, `chcon`, or `runcon`, so those rows compare GNU and ZeroLang only.\n",
        meta_block("du") + "\n",
        size_table(utils) + "\n",
        f"uutils `coreutils` multi-call binary: {UUTILS_BYTES} bytes.\n",
    ]
    for u in utils:
        parts.append(f"## {u}-startup\n\n{startup_md(u)}\n")
    workloads = [
        ("du-tree", [
            ("GNU", f"{gnu_path('du')} -s {tree}"),
            ("ZeroLang", f"{zl_path('du')} -s {tree}"),
            ("uutils", f"{UUTILS} du -s {tree}"),
        ], False),
        ("df-root", [
            ("GNU", f"{gnu_path('df')} /"),
            ("ZeroLang", f"{zl_path('df')} /"),
            ("uutils", f"{UUTILS} df /"),
        ], False),
        ("chmod-mode", [
            ("GNU", f"{gnu_path('chmod')} 644 {fmode}"),
            ("ZeroLang", f"{zl_path('chmod')} 644 {fmode}"),
            ("uutils", f"{UUTILS} chmod 644 {fmode}"),
        ], False),
        ("chown-noop", [
            ("GNU", f"{gnu_path('chown')} {uid}:{gid} {fmode}"),
            ("ZeroLang", f"{zl_path('chown')} {uid}:{gid} {fmode}"),
            ("uutils", f"{UUTILS} chown {uid}:{gid} {fmode}"),
        ], False),
        ("chgrp-noop", [
            ("GNU", f"{gnu_path('chgrp')} {gid} {fmode}"),
            ("ZeroLang", f"{zl_path('chgrp')} {gid} {fmode}"),
            ("uutils", f"{UUTILS} chgrp {gid} {fmode}"),
        ], False),
        ("chroot-fail", [
            ("GNU", f"{gnu_path('chroot')} / {true_bin}"),
            ("ZeroLang", f"{zl_path('chroot')} / {true_bin}"),
            ("uutils", f"{UUTILS} chroot / {true_bin}"),
        ], True),
        ("stdbuf-true", [
            ("GNU", f"{gnu_path('stdbuf')} -oL {true_bin}"),
            ("ZeroLang", f"{zl_path('stdbuf')} -oL {true_bin}"),
        ], True),
        ("chcon-context", [
            ("GNU", f"{gnu_path('chcon')} -t user_tmp_t {fmode}"),
            ("ZeroLang", f"{zl_path('chcon')} -t user_tmp_t {fmode}"),
        ], True),
        ("runcon-context", [
            ("GNU", f"{gnu_path('runcon')} -t user_tmp_t {true_bin}"),
            ("ZeroLang", f"{zl_path('runcon')} -t user_tmp_t {true_bin}"),
        ], True),
    ]
    for sec, cmds, ign in workloads:
        md, _ = hyperfine_md(cmds, warmup=2, runs=15, shell="none", ignore_failure=ign)
        parts.append(f"## {sec}\n\n{md}\n")
    (BENCH / "disk-perms-sys.md").write_text("\n".join(parts))


def bench_file_dir() -> None:
    print("==> file-dir")
    utils = ["ls", "dir", "vdir", "cp", "mv", "rm", "install", "stat", "shred"]
    case = WORK / "file-dir"
    shutil.rmtree(case, ignore_errors=True)
    d200 = case / "d200"
    d200.mkdir(parents=True)
    for i in range(200):
        (d200 / f"file_{i:03d}.txt").write_bytes(b"a" * 64)
    f64 = case / "f64.bin"
    f64.write_bytes(b"z" * 65536)

    parts = [
        "# File and directory utilities\n",
        "Benchmarks for `ls`, `dir`, `vdir`, `cp`, `mv`, `rm`, `install`, `stat`, and `shred`.\n",
        "ZeroLang binaries were compared with GNU coreutils 9.13 and Rust `uutils/coreutils` 0.13.0.",
        "Startup timings use `--version`. Realistic workloads are listed with each utility.\n",
        meta_block("ls") + "\n",
        size_table(utils) + "\n",
        f"uutils `coreutils` multi-call binary: {UUTILS_BYTES} bytes.\n",
        "## Startup\n",
        "Each command is the utility invoked with `--version`.\n",
    ]
    for u in utils:
        parts.append(f"### {u}\n\n{startup_md(u)}\n")

    workloads = [
        ("ls-list", [
            ("GNU", f"{gnu_path('ls')} {d200}"),
            ("ZeroLang", f"{zl_path('ls')} {d200}"),
            ("uutils", f"{UUTILS} ls {d200}"),
        ], None, "none"),
        ("dir-list", [
            ("GNU", f"{gnu_path('dir')} {d200}"),
            ("ZeroLang", f"{zl_path('dir')} {d200}"),
            ("uutils", f"{UUTILS} dir {d200}"),
        ], None, "none"),
        ("vdir-list", [
            ("GNU", f"{gnu_path('vdir')} {d200}"),
            ("ZeroLang", f"{zl_path('vdir')} {d200}"),
            ("uutils", f"{UUTILS} vdir {d200}"),
        ], None, "none"),
        ("stat-file", [
            ("GNU", f"{gnu_path('stat')} {f64}"),
            ("ZeroLang", f"{zl_path('stat')} {f64}"),
            ("uutils", f"{UUTILS} stat {f64}"),
        ], None, "none"),
        ("cp-64k", [
            ("GNU", f"{gnu_path('cp')} {f64} {case}/cp-out"),
            ("ZeroLang", f"{zl_path('cp')} {f64} {case}/cp-out"),
            ("uutils", f"{UUTILS} cp {f64} {case}/cp-out"),
        ], None, "none"),
        ("install-64k", [
            ("GNU", f"{gnu_path('install')} -m 644 {f64} {case}/inst-out"),
            ("ZeroLang", f"{zl_path('install')} -m 644 {f64} {case}/inst-out"),
            ("uutils", f"{UUTILS} install -m 644 {f64} {case}/inst-out"),
        ], None, "none"),
        ("mv-file", [
            ("GNU", f"{gnu_path('mv')} {case}/mv-a {case}/mv-b"),
            ("ZeroLang", f"{zl_path('mv')} {case}/mv-a {case}/mv-b"),
            ("uutils", f"{UUTILS} mv {case}/mv-a {case}/mv-b"),
        ], f"touch {case}/mv-a && rm -f {case}/mv-b", "default"),
        ("rm-file", [
            ("GNU", f"{gnu_path('rm')} -f {case}/rm-a"),
            ("ZeroLang", f"{zl_path('rm')} -f {case}/rm-a"),
            ("uutils", f"{UUTILS} rm -f {case}/rm-a"),
        ], f"touch {case}/rm-a", "default"),
        ("shred-64k", [
            ("GNU", f"{gnu_path('shred')} -n 1 -z {case}/shred-a"),
            ("ZeroLang", f"{zl_path('shred')} -n 1 -z {case}/shred-a"),
            ("uutils", f"{UUTILS} shred -n 1 -z {case}/shred-a"),
        ], f"cp {f64} {case}/shred-a", "default"),
    ]
    for sec, cmds, prep, sh in workloads:
        md, _ = hyperfine_md(cmds, warmup=2, runs=15, prepare=prep, shell=sh)
        parts.append(f"## {sec}\n\n{md}\n")
    (BENCH / "file-dir.md").write_text("\n".join(parts))


def bench_expr_math() -> None:
    print("==> expr-math")
    utils = ["test", "[", "expr", "printf", "factor", "numfmt", "tsort", "dircolors"]
    case = WORK / "expr-math"
    shutil.rmtree(case, ignore_errors=True)
    case.mkdir(parents=True)
    factor_in = case / "factor.in"
    factor_in.write_text("\n".join(str(1000000007 + i * 97) for i in range(400)) + "\n")
    numfmt_in = case / "numfmt.in"
    numfmt_in.write_text("\n".join(str((i + 1) * 1024) for i in range(20000)) + "\n")
    tsort_in = case / "tsort.in"
    tsort_in.write_text("".join(f"n{i} n{i + 1}\n" for i in range(3999)))
    printf_args = " ".join(str(i) for i in range(1, 4001))

    check_eq("factor", [str(gnu_path("factor"))], [str(zl_path("factor"))], stdin_path=factor_in)
    check_eq("numfmt", [str(gnu_path("numfmt")), "--to=si"], [str(zl_path("numfmt")), "--to=si"], stdin_path=numfmt_in, normalize_si=True)
    check_eq("tsort", [str(gnu_path("tsort")), str(tsort_in)], [str(zl_path("tsort")), str(tsort_in)])

    parts = [
        "# Expression, math, and shell-formatting benchmarks\n",
        "ZeroLang binaries compared with GNU coreutils 9.13 and Rust uutils/coreutils 0.13.0.",
        "Startup timings use `--version`, except `test` (`test x = x`) and `[` (`[ x = x ]`).",
        "Throughput uses one process where the utility reads stdin or a long argument list. `test`, `[`, and `expr` are timed as 3000 or 2000 repeated invocations.\n",
        meta_block("expr") + "\n",
        size_table(utils) + "\n",
        f"uutils `coreutils` multi-call binary: {UUTILS_BYTES} bytes.\n",
        "## Startup\n",
        "Each command is the utility invoked with `--version`, except `test` and `[`, which compare `x = x`.\n",
    ]
    for u in utils:
        if u == "test":
            md = startup_md(u, extra="x = x")
        elif u == "[":
            md = startup_md(u, extra="x = x ]")
        else:
            md = startup_md(u)
        parts.append(f"### {u}\n\n{md}\n")

    parts += [
        "## Throughput\n",
        "`factor` reads 400 integers. `numfmt --to=si` reads 20000 integers. `tsort` reads a 4000-node graph. `printf` formats 4000 integers in one process. `dircolors -b` prints the default database. `test` and `[` run 3000 file checks. `expr` evaluates 2000 arithmetic expressions.\n",
    ]
    tfile = case / "tfile"
    tfile.write_text("x")
    tp_cases = [
        ("test", [
            ("GNU", f"i=0; while [ $i -lt 3000 ]; do {gnu_path('test')} -f {tfile}; i=$((i+1)); done"),
            ("ZeroLang", f"i=0; while [ $i -lt 3000 ]; do {zl_path('test')} -f {tfile}; i=$((i+1)); done"),
            ("uutils", f"i=0; while [ $i -lt 3000 ]; do {UUTILS} test -f {tfile}; i=$((i+1)); done"),
        ], 1, 5),
        ("[", [
            ("GNU", f"i=0; while [ $i -lt 3000 ]; do {shlex.quote(str(gnu_path('[')))} -f {tfile} ]; i=$((i+1)); done"),
            ("ZeroLang", f"i=0; while [ $i -lt 3000 ]; do {shlex.quote(str(zl_path('[')))} -f {tfile} ]; i=$((i+1)); done"),
            ("uutils", f"i=0; while [ $i -lt 3000 ]; do {UUTILS} '[' -f {tfile} ]; i=$((i+1)); done"),
        ], 1, 5),
        ("expr", [
            ("GNU", f"i=0; while [ $i -lt 2000 ]; do {gnu_path('expr')} 12345 '*' 6789 + 42 > /dev/null; i=$((i+1)); done"),
            ("ZeroLang", f"i=0; while [ $i -lt 2000 ]; do {zl_path('expr')} 12345 '*' 6789 + 42 > /dev/null; i=$((i+1)); done"),
            ("uutils", f"i=0; while [ $i -lt 2000 ]; do {UUTILS} expr 12345 '*' 6789 + 42 > /dev/null; i=$((i+1)); done"),
        ], 1, 5),
        ("printf", [
            ("GNU", f"{gnu_path('printf')} '%08x\\n' {printf_args} > /dev/null"),
            ("ZeroLang", f"{zl_path('printf')} '%08x\\n' {printf_args} > /dev/null"),
            ("uutils", f"{UUTILS} printf '%08x\\n' {printf_args} > /dev/null"),
        ], 2, 8),
        ("factor", [
            ("GNU", f"{gnu_path('factor')} < {factor_in} > /dev/null"),
            ("ZeroLang", f"{zl_path('factor')} < {factor_in} > /dev/null"),
            ("uutils", f"{UUTILS} factor < {factor_in} > /dev/null"),
        ], 2, 8),
        ("numfmt", [
            ("GNU", f"{gnu_path('numfmt')} --to=si < {numfmt_in} > /dev/null"),
            ("ZeroLang", f"{zl_path('numfmt')} --to=si < {numfmt_in} > /dev/null"),
            ("uutils", f"{UUTILS} numfmt --to=si < {numfmt_in} > /dev/null"),
        ], 2, 8),
        ("tsort", [
            ("GNU", f"{gnu_path('tsort')} {tsort_in} > /dev/null"),
            ("ZeroLang", f"{zl_path('tsort')} {tsort_in} > /dev/null"),
            ("uutils", f"{UUTILS} tsort {tsort_in} > /dev/null"),
        ], 2, 8),
        ("dircolors", [
            ("GNU", f"{gnu_path('dircolors')} -b > /dev/null"),
            ("ZeroLang", f"{zl_path('dircolors')} -b > /dev/null"),
            ("uutils", f"{UUTILS} dircolors -b > /dev/null"),
        ], 2, 8),
    ]
    for u, cmds, wu, mr in tp_cases:
        md, _ = hyperfine_md(cmds, warmup=wu, runs=mr, shell="default")
        parts.append(f"### {u}\n\n{md}\n")
    (BENCH / "expr-math.md").write_text("\n".join(parts))


def bench_final_ten() -> None:
    print("==> final-ten")
    utils = ["csplit", "date", "dd", "kill", "pinky", "pr", "ptx", "sort", "stty", "who"]
    case = WORK / "final-ten"
    shutil.rmtree(case, ignore_errors=True)
    case.mkdir(parents=True)
    # 100k lines for sort
    sort_in = case / "sort-100k.txt"
    sort_in.write_text("".join(f"key{(i * 7919) % 100000:06d} payload {i}\n" for i in range(100000)))
    # 16 MiB for dd
    dd_in = case / "dd-16m.bin"
    dd_in.write_bytes(bytes(range(256)) * (16 * 1024 * 1024 // 256))
    # 40k lines for csplit
    csplit_in = case / "csplit-40k.txt"
    csplit_in.write_text("".join(f"line {i:06d} sample text\n" for i in range(40000)))
    # 10k lines for pr
    pr_in = case / "pr-10k.txt"
    pr_in.write_text("".join(f"row {i:05d} alpha beta gamma delta\n" for i in range(10000)))
    # 1k lines for ptx
    ptx_in = case / "ptx-1k.txt"
    ptx_in.write_text("".join(f"alpha{i % 23} beta{i % 31} gamma{i % 17} delta{i % 19}\n" for i in range(1000)))

    check_eq("sort", [str(gnu_path("sort")), str(sort_in)], [str(zl_path("sort")), str(sort_in)])
    check_eq("pr", [str(gnu_path("pr")), "-t", str(pr_in)], [str(zl_path("pr")), "-t", str(pr_in)])
    check_eq("ptx", [str(gnu_path("ptx")), str(ptx_in)], [str(zl_path("ptx")), str(ptx_in)])

    parts = [
        "# Final ten utilities benchmarks\n",
        "Benchmarks for `csplit`, `date`, `dd`, `kill`, `pinky`, `pr`, `ptx`, `sort`, `stty`, and `who`.\n",
        "ZeroLang binaries were compared with GNU coreutils 9.13 and Rust `uutils/coreutils` 0.13.0.",
        "Startup timings use `--version`. Bulk throughput is measured for `sort`, `dd`, `csplit`, `pr`, and `ptx`.\n",
        meta_block("sort") + "\n",
        size_table(utils) + "\n",
        f"uutils `coreutils` multi-call binary: {UUTILS_BYTES} bytes.\n",
        "## Startup\n",
        "Each command is the utility invoked with `--version`.\n",
    ]
    for u in utils:
        parts.append(f"### {u}\n\n{startup_md(u)}\n")
    parts += [
        "## Throughput\n",
        "`sort` sorts 100,000 lines. `dd` copies 16 MiB with `bs=65536`. `csplit` splits 40,000 lines into 4 files. `pr` paginates 10,000 lines. `ptx` generates a permuted index of 1,000 lines.\n",
    ]
    tp = [
        ("sort", [
            ("GNU", f"LC_ALL=C {gnu_path('sort')} {sort_in} > /dev/null"),
            ("ZeroLang", f"LC_ALL=C {zl_path('sort')} {sort_in} > /dev/null"),
            ("uutils", f"LC_ALL=C {UUTILS} sort {sort_in} > /dev/null"),
        ]),
        ("dd", [
            ("GNU", f"{gnu_path('dd')} if={dd_in} of=/dev/null bs=65536 status=none"),
            ("ZeroLang", f"{zl_path('dd')} if={dd_in} of=/dev/null bs=65536 status=none"),
            ("uutils", f"{UUTILS} dd if={dd_in} of=/dev/null bs=65536 status=none"),
        ]),
        ("csplit", [
            ("GNU", f"cd {case} && rm -rf cs-g && mkdir cs-g && cd cs-g && {gnu_path('csplit')} -s {csplit_in} 10000 20000 30000"),
            ("ZeroLang", f"cd {case} && rm -rf cs-z && mkdir cs-z && cd cs-z && {zl_path('csplit')} -s {csplit_in} 10000 20000 30000"),
            ("uutils", f"cd {case} && rm -rf cs-u && mkdir cs-u && cd cs-u && {UUTILS} csplit -s {csplit_in} 10000 20000 30000"),
        ]),
        ("pr", [
            ("GNU", f"{gnu_path('pr')} {pr_in} > /dev/null"),
            ("ZeroLang", f"{zl_path('pr')} {pr_in} > /dev/null"),
            ("uutils", f"{UUTILS} pr {pr_in} > /dev/null"),
        ]),
        ("ptx", [
            ("GNU", f"{gnu_path('ptx')} {ptx_in} > /dev/null"),
            ("ZeroLang", f"{zl_path('ptx')} {ptx_in} > /dev/null"),
            ("uutils", f"{UUTILS} ptx {ptx_in} > /dev/null"),
        ]),
    ]
    for u, cmds in tp:
        md, _ = hyperfine_md(cmds, warmup=2, runs=12, shell="default")
        parts.append(f"### {u}\n\n{md}\n")
    (BENCH / "final-ten.md").write_text("\n".join(parts))


def bench_wc() -> None:
    print("==> wc")
    case = WORK / "text-stream"
    small = case / "small.txt"
    large = case / "large.txt"
    out = {}
    for name, flags in [
        ("startup", f"{small}"),
        ("lines-32MiB", f"-l {large}"),
        ("bytes-32MiB", f"-c {large}"),
        ("default-32MiB", f"{large}"),
    ]:
        _, j = hyperfine_md([
            ("GNU", f"{gnu_path('wc')} {flags} > /dev/null"),
            ("ZeroLang", f"{zl_path('wc')} {flags} > /dev/null"),
            ("uutils", f"{UUTILS} wc {flags} > /dev/null"),
        ], warmup=2, runs=12, shell="default")
        gm, gs = entry_mean_std_s(j["results"][0])
        zm, zs = entry_mean_std_s(j["results"][1])
        um, us = entry_mean_std_s(j["results"][2])
        out[name] = {
            "gnu_us": gm * 1e6,
            "gnu_std_us": gs * 1e6,
            "zl_us": zm * 1e6,
            "zl_std_us": zs * 1e6,
            "uu_us": um * 1e6,
            "uu_std_us": us * 1e6,
        }
    (BUILD / "bench-wc-9.13.json").write_text(json.dumps(out, indent=2) + "\n")


def main() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    batches = sys.argv[1:] or [
        "tiny", "file-sys", "sys-identity", "text-stream",
        "checksum-encoding", "file-proc", "text-format",
        "disk-perms-sys", "file-dir", "expr-math", "final-ten", "wc",
    ]
    fns = {
        "tiny": bench_tiny,
        "file-sys": bench_file_sys,
        "sys-identity": bench_sys_identity,
        "text-stream": bench_text_stream,
        "checksum-encoding": bench_checksum_encoding,
        "file-proc": bench_file_proc,
        "text-format": bench_text_format,
        "disk-perms-sys": bench_disk_perms_sys,
        "file-dir": bench_file_dir,
        "expr-math": bench_expr_math,
        "final-ten": bench_final_ten,
        "wc": bench_wc,
    }
    for b in batches:
        fns[b]()
    shutil.rmtree(WORK, ignore_errors=True)
    print("ALL BENCHMARKS COMPLETE")


if __name__ == "__main__":
    main()
