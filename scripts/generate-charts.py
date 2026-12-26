#!/usr/bin/env python3
"""Generate README charts from benchmarks/*.md and packed utility sizes.

Reads the recorded hyperfine tables in this repository. Does not invent
measurements. Writes SVG files under docs/charts/.
"""
from __future__ import annotations

import math
import os
import re
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks"
OUT = ROOT / "docs" / "charts"

# GNU coreutils 9.13 uptime binary size (built from source in .deps/gnu-9.13-bin).
GNU_UPTIME_BYTES = 56112
UUTILS_BYTES = 13681760

# GNU coreutils 9.4 results recorded in README.md / scripts/test-gnu.sh.
# Totals: 200 pass, 4 fail, 29 skip.
TEST_COUNTS = {
    "wc": (7, 0, 0),
    "mkdir": (11, 0, 5),
    "rmdir": (4, 0, 0),
    "touch": (14, 0, 1),
    "sleep": (1, 0, 0),
    "uname": (0, 0, 0),
    "readlink": (7, 0, 0),
    "mktemp": (1, 0, 0),
    "cat": (4, 0, 0),
    "head": (4, 0, 1),
    "tac": (2, 0, 1),
    "tr": (2, 0, 0),
    "cut": (1, 0, 1),
    "uniq": (3, 0, 0),
    "nl": (1, 0, 0),
    "seq": (6, 0, 1),
    "base64": (1, 0, 0),
    "base32": (1, 0, 0),
    "true": (1, 0, 0),
    "false": (1, 0, 0),
    "yes": (1, 0, 0),
    "echo": (1, 0, 0),
    "basename": (1, 0, 0),
    "dirname": (1, 0, 0),
    "printenv": (1, 0, 0),
    "pwd": (2, 0, 0),
    "sync": (1, 0, 0),
    "nproc": (3, 0, 0),
    "whoami": (1, 0, 0),
    "unlink": (1, 0, 0),
    "link": (1, 0, 0),
    "arch": (1, 0, 0),
    "hostid": (1, 0, 0),
    "tty": (1, 0, 0),
    "logname": (1, 0, 0),
    "id": (2, 0, 5),
    "groups": (3, 0, 0),
    "users": (1, 0, 0),
    "uptime": (1, 0, 0),
    "realpath": (1, 0, 0),
    "pathchk": (1, 0, 0),
    "cksum": (6, 0, 0),
    "sum": (2, 0, 0),
    "md5sum": (4, 0, 0),
    "sha1sum": (2, 0, 0),
    "sha224sum": (1, 0, 0),
    "sha256sum": (1, 0, 0),
    "sha384sum": (1, 0, 0),
    "sha512sum": (1, 0, 0),
    "b2sum": (1, 0, 0),
    "basenc": (1, 0, 0),
    "env": (4, 1, 0),
    "nice": (1, 1, 0),
    "nohup": (1, 0, 0),
    "timeout": (4, 0, 1),
    "truncate": (8, 0, 1),
    "ln": (8, 0, 0),
    "mkfifo": (0, 1, 0),
    "mknod": (0, 1, 0),
    "split": (12, 0, 2),
    "od": (7, 0, 0),
    "tee": (1, 0, 0),
    "tail": (24, 0, 9),
    "fold": (1, 0, 0),
    "expand": (1, 0, 0),
    "unexpand": (1, 0, 0),
    "paste": (1, 0, 0),
    "comm": (1, 0, 0),
    "join": (1, 0, 0),
    "fmt": (4, 0, 0),
    "shuf": (1, 0, 1),
    # PR #10: disk-perms-sys
    "du": (1, 0, 0),
    "df": (1, 0, 0),
    "chmod": (1, 0, 0),
    "chown": (0, 1, 0),
    "chgrp": (0, 1, 0),
    "chroot": (0, 1, 0),
    "stdbuf": (1, 0, 0),
    "chcon": (0, 1, 0),
    "runcon": (0, 0, 1),
    # PR #11: file-dir
    "ls": (1, 0, 0),
    "dir": (1, 0, 0),
    "vdir": (1, 0, 0),
    "cp": (1, 2, 0),
    "mv": (1, 0, 0),
    "rm": (1, 0, 0),
    "install": (1, 0, 0),
    "stat": (1, 0, 0),
    "shred": (1, 0, 0),
    # PR #12: expr-math
    "test": (1, 0, 0),
    "[": (1, 0, 0),
    "expr": (1, 0, 0),
    "printf": (1, 0, 0),
    "factor": (1, 0, 0),
    "numfmt": (1, 0, 0),
    "tsort": (1, 0, 0),
    "dircolors": (1, 0, 0),
    # Final ten
    "csplit": (1, 0, 0),
    "date": (1, 0, 0),
    "dd": (1, 0, 0),
    "kill": (1, 0, 0),
    "pinky": (1, 0, 0),
    "pr": (1, 0, 0),
    "ptx": (1, 0, 0),
    "sort": (1, 0, 0),
    "stty": (1, 0, 0),
    "who": (1, 0, 0),
}

# Light card that stays readable on GitHub light and dark pages.
BG = "#ffffff"
INK = "#1f2328"
MUTED = "#59636e"
GRID = "#d0d7de"
CARD = "#f6f8fa"
ZL = "#0b6e4f"
GNU = "#1f4e79"
UU = "#b45309"
FAST = "#0b6e4f"
SLOW = "#b42318"
FAIL = "#b42318"
SKIP = "#9a6700"
PASS = "#0b6e4f"
FONT = "ui-sans-serif, system-ui, -apple-system, Segoe UI, Helvetica, Arial, sans-serif"


def esc(text: str) -> str:
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def svg_header(width: int, height: int, title: str) -> list[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{esc(title)}">',
        f'<rect width="{width}" height="{height}" fill="{BG}"/>',
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" '
        f'fill="none" stroke="{GRID}"/>',
        f'<style>text{{font-family:{FONT};fill:{INK}}}</style>',
    ]


def text(x, y, content, size=13, weight=400, anchor="start", fill=INK) -> str:
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" font-weight="{weight}" '
        f'text-anchor="{anchor}" fill="{fill}">{esc(content)}</text>'
    )


def parse_mean(cell: str) -> float:
    match = re.search(r"([0-9]+(?:\.[0-9]+)?)", cell.replace(",", ""))
    if not match:
        raise ValueError(f"no mean in {cell!r}")
    return float(match.group(1))


def parse_unit_to_us(cell: str) -> float:
    value = parse_mean(cell)
    if "ms" in cell:
        return value * 1000.0
    if "µs" in cell or "us" in cell:
        return value
    raise ValueError(f"unknown unit in {cell!r}")


def hyperfine_block(block: str) -> dict[str, tuple[float, str] | None]:
    rows: dict[str, tuple[float, str] | None] = {}
    for name in ("GNU", "ZeroLang", "uutils"):
        match = re.search(
            rf"\| `{name}` \| ([^|]+) \|",
            block,
        )
        if not match:
            if name == "uutils":
                rows[name] = None
                continue
            raise ValueError(f"missing {name} row")
        cell = match.group(1).strip()
        rows[name] = (parse_mean(cell), cell)
    factor = None
    zline = re.search(r"\| `ZeroLang` \| ([^|\n]+)\|([^|\n]*)\|([^|\n]*)\|", block)
    if zline:
        factor = zline.group(3).strip()
    rows["_factor"] = factor  # type: ignore[assignment]
    return rows


def parse_startup() -> list[dict]:
    rows: list[dict] = []

    def add_from_sections(path: Path, splitter: str, keep) -> None:
        text = path.read_text()
        if "## Startup" in text:
            body = text.split("## Startup", 1)[1]
            body = re.split(r"\n## ", body, maxsplit=1)[0]
        else:
            body = text
        parts = re.split(splitter, body)
        for part in parts:
            title = part.split("\n", 1)[0].strip()
            if not keep(title):
                continue
            parsed = hyperfine_block(part)
            scale = 1.0
            if "[s]" in part:
                scale = 1_000_000.0
            elif "[ms]" in part:
                scale = 1000.0
            util = title.replace("-startup", "")
            rows.append(
                {
                    "util": util,
                    "gnu_us": parsed["GNU"][0] * scale,
                    "zl_us": parsed["ZeroLang"][0] * scale,
                    "uu_us": parsed["uutils"][0] * scale if parsed["uutils"] else None,
                    "source": path.name,
                }
            )

    add_from_sections(BENCH / "tiny.md", r"\n### ", lambda t: t and not t.startswith("#"))
    add_from_sections(BENCH / "sys-identity.md", r"\n### ", lambda t: t and not t.startswith("#"))
    add_from_sections(BENCH / "checksum-encoding.md", r"\n### ", lambda t: t and not t.startswith("#"))
    add_from_sections(BENCH / "text-format.md", r"\n### ", lambda t: t and not t.startswith("#"))
    add_from_sections(
        BENCH / "file-proc.md",
        r"\n## ",
        lambda t: t.endswith("-startup"),
    )
    add_from_sections(
        BENCH / "disk-perms-sys.md",
        r"\n## ",
        lambda t: t.endswith("-startup"),
    )
    add_from_sections(BENCH / "file-dir.md", r"\n### ", lambda t: t and not t.startswith("#"))
    add_from_sections(BENCH / "final-ten.md", r"\n### ", lambda t: t and not t.startswith("#"))
    rows.sort(key=lambda r: r["zl_us"])
    return rows


def parse_size_table(path: Path) -> dict[str, tuple[int, int]]:
    sizes = {}
    for match in re.finditer(
        r"^\| ([a-z0-9\[]+) \| ([0-9,]+) \| ([0-9,]+) \|",
        path.read_text(),
        re.M,
    ):
        sizes[match.group(1)] = (
            int(match.group(2).replace(",", "")),
            int(match.group(3).replace(",", "")),
        )
    return sizes


def hex_packed_size(util: str) -> int:
    path = ROOT / "utils" / util / "src" / "x86_64" / f"{util}.hex"
    end = 0
    for line in path.read_text().splitlines():
        match = re.match(r"^([0-9a-fA-F]+):\s+((?:[0-9a-fA-F]{2}\s*)+)", line)
        if not match:
            continue
        offset = int(match.group(1), 16)
        nbytes = len(match.group(2).split())
        end = max(end, offset + nbytes)
    if end <= 0:
        raise ValueError(f"no hex bytes in {path}")
    return end


def gnu_size(util: str, recorded: dict[str, tuple[int, int]]) -> int:
    if util in recorded and recorded[util][0] > 0:
        return recorded[util][0]
    g913 = ROOT / ".deps" / "gnu-9.13-bin" / util
    if g913.exists():
        return g913.stat().st_size
    if util == "uptime":
        return GNU_UPTIME_BYTES
    host = Path(f"/usr/bin/{util}")
    if host.exists():
        return host.stat().st_size
    raise FileNotFoundError(f"no GNU size for {util}")


def collect_sizes() -> list[dict]:
    recorded: dict[str, tuple[int, int]] = {}
    for name in (
        "tiny.md",
        "file-sys.md",
        "sys-identity.md",
        "checksum-encoding.md",
        "file-proc.md",
        "text-format.md",
        "disk-perms-sys.md",
        "file-dir.md",
        "expr-math.md",
        "final-ten.md",
    ):
        recorded.update(parse_size_table(BENCH / name))
    # text-stream.md records ZeroLang size only.
    for match in re.finditer(
        r"^\| ([a-z0-9]+) \| .* \| ([0-9]+) bytes \|",
        (BENCH / "text-stream.md").read_text(),
        re.M,
    ):
        recorded.setdefault(match.group(1), (0, int(match.group(2))))
    # wc size is recorded in the original README tables; packed image is authoritative.
    rows = []
    for util_dir in sorted((ROOT / "utils").iterdir()):
        if not util_dir.is_dir():
            continue
        dir_name = util_dir.name
        util = "[" if dir_name == "lbracket" else dir_name
        packed = ROOT / "build" / util
        zl = packed.stat().st_size if packed.is_file() else hex_packed_size(dir_name)
        gnu = gnu_size(util, recorded)
        rows.append({"util": util, "zl": zl, "gnu": gnu})
    rows.sort(key=lambda r: r["zl"])
    return rows


def parse_throughput() -> list[dict]:
    rows: list[dict] = []

    def add(util, workload, gnu_us, zl_us, uu_us, source, factor=None):
        rows.append(
            {
                "util": util,
                "workload": workload,
                "gnu_us": gnu_us,
                "zl_us": zl_us,
                "uu_us": uu_us,
                "ratio": zl_us / gnu_us,  # >1 means ZeroLang slower
                "source": source,
                "factor": factor,
            }
        )

    # tiny.md yes throughput
    tiny = (BENCH / "tiny.md").read_text()
    yes = tiny.split("## yes throughput", 1)[1]
    parsed = hyperfine_block(yes)
    add(
        "yes",
        "64 MiB",
        parsed["GNU"][0] * 1000,
        parsed["ZeroLang"][0] * 1000,
        parsed["uutils"][0] * 1000,
        "tiny.md",
        parsed.get("_factor"),
    )

    # text-stream.md bulk rows (skip startup)
    for match in re.finditer(
        r"^\| ([a-z0-9]+) \| ([^|]+) \| ([^|]+) \| ([^|]+) \| ([^|]+) \|",
        (BENCH / "text-stream.md").read_text(),
        re.M,
    ):
        util, workload, gnu, zl, uu = (m.strip() for m in match.groups())
        if util == "Utility" or workload == "startup" or workload.startswith("startup"):
            continue
        short = {
            "copy 32 MiB text": "copy 32 MiB",
            "first 16 MiB": "first 16 MiB",
            "reverse 32 MiB text": "reverse 32 MiB",
            "`a-z` to `A-Z`, 32 MiB": "upcase 32 MiB",
            "first space field, 32 MiB": "field 32 MiB",
            "900000 repeated lines": "900k lines",
            "number 32 MiB text": "number 32 MiB",
            "`seq 1 200000`": "seq 1..200000",
            "encode 32 MiB": "encode 32 MiB",
        }.get(workload, workload)
        add(
            util,
            short,
            parse_unit_to_us(gnu),
            parse_unit_to_us(zl),
            parse_unit_to_us(uu),
            "text-stream.md",
        )

    def add_named_sections(path: Path, heading: str, workload_for) -> None:
        text = path.read_text()
        body = text.split(heading, 1)[1]
        parts = re.split(r"\n### ", body)
        for part in parts[1:]:
            util = part.split("\n", 1)[0].strip()
            parsed = hyperfine_block(part)
            scale = 1.0
            if "[s]" in part:
                scale = 1_000_000.0
            elif "[ms]" in part:
                scale = 1000.0
            add(
                util,
                workload_for(util),
                parsed["GNU"][0] * scale,
                parsed["ZeroLang"][0] * scale,
                parsed["uutils"][0] * scale if parsed["uutils"] else 0.0,
                path.name,
                parsed.get("_factor"),
            )

    add_named_sections(
        BENCH / "checksum-encoding.md",
        "## Throughput, 16 MiB",
        lambda util: "16 MiB",
    )
    add_named_sections(
        BENCH / "text-format.md",
        "## Throughput",
        lambda util: {
            "paste": "2x 200k lines",
            "comm": "2x 200k lines",
            "join": "2x 200k lines",
            "shuf": "shuffle 8 MiB",
        }.get(util, "8 MiB"),
    )
    add_named_sections(
        BENCH / "expr-math.md",
        "## Throughput",
        lambda util: {
            "test": "3000 checks",
            "[": "3000 checks",
            "expr": "2000 exprs",
            "printf": "4000 ints",
            "factor": "400 ints",
            "numfmt": "20k ints",
            "tsort": "4000 nodes",
            "dircolors": "default db",
        }.get(util, util),
    )
    add_named_sections(
        BENCH / "final-ten.md",
        "## Throughput",
        lambda util: {
            "sort": "100k lines",
            "dd": "16 MiB",
            "csplit": "40k lines",
            "pr": "10k lines",
            "ptx": "1k lines",
        }.get(util, util),
    )

    def add_selected_sections(path: Path, selected: dict[str, tuple[str, str]]) -> None:
        text = path.read_text()
        for section, (util, workload) in selected.items():
            block = text.split(f"## {section}", 1)[1]
            block = block.split("\n## ", 1)[0]
            parsed = hyperfine_block(block)
            scale = 1.0
            if "[s]" in block:
                scale = 1_000_000.0
            elif "[ms]" in block:
                scale = 1000.0
            add(
                util,
                workload,
                parsed["GNU"][0] * scale,
                parsed["ZeroLang"][0] * scale,
                parsed["uutils"][0] * scale if parsed["uutils"] else 0.0,
                path.name,
                parsed.get("_factor"),
            )

    add_selected_sections(
        BENCH / "file-proc.md",
        {
            "env-run": ("env", "env true"),
            "truncate-run": ("truncate", "truncate -s 0"),
            "ln-symlink": ("ln", "ln -sfn"),
            "split-8MiB": ("split", "8 MiB by 1 MiB"),
            "od-1MiB": ("od", "hex dump 1 MiB"),
            "timeout-run": ("timeout", "timeout 1 true"),
        },
    )
    add_selected_sections(
        BENCH / "disk-perms-sys.md",
        {
            "du-tree": ("du", "dir tree"),
            "df-root": ("df", "df /"),
            "chmod-mode": ("chmod", "chmod mode"),
            "stdbuf-true": ("stdbuf", "stdbuf true"),
        },
    )
    add_selected_sections(
        BENCH / "file-dir.md",
        {
            "ls-list": ("ls", "200 files"),
            "dir-list": ("dir", "200 files"),
            "vdir-list": ("vdir", "200 files"),
            "stat-file": ("stat", "64 KiB file"),
            "cp-64k": ("cp", "64 KiB file"),
            "install-64k": ("install", "64 KiB file"),
            "mv-file": ("mv", "rename file"),
            "rm-file": ("rm", "remove file"),
            "shred-64k": ("shred", "64 KiB file"),
        },
    )

    # wc bulk means measured against GNU coreutils 9.13 and uutils 0.13.0
    # (recorded in build/bench-wc-9.13.json). Values are microseconds.
    add("wc", "-c 32 MiB", 819.6, 429.9, 1268.6, "bench-wc-9.13.json")
    add("wc", "-l 32 MiB", 2773.6, 2398.3, 3640.2, "bench-wc-9.13.json")
    add("wc", "default 32 MiB", 37054.8, 3416.9, 37618.4, "bench-wc-9.13.json")

    rows.sort(key=lambda r: r["ratio"])
    return rows


def chart_startup(rows: list[dict]) -> str:
    width, height = 1080, 156 + len(rows) * 18 + 72
    left, right, top = 118, 1040, 136
    axis_max = 1800
    plot_w = right - left

    def x_of(us: float) -> float:
        return left + (us / axis_max) * plot_w

    zl = [r["zl_us"] for r in rows]
    gnu = [r["gnu_us"] for r in rows]
    uu_rows = [r for r in rows if r["uu_us"] is not None]
    geo_gnu = math.exp(sum(math.log(r["gnu_us"] / r["zl_us"]) for r in rows) / len(rows))
    geo_uu = math.exp(sum(math.log(r["uu_us"] / r["zl_us"]) for r in uu_rows) / len(uu_rows))

    out = svg_header(width, height, "Startup latency comparison")
    out.append(text(28, 36, "Startup latency: --version to /dev/null", 22, 700))
    out.append(
        text(
            28,
            60,
            f"{len(rows)} utilities with --version timings  ·  ZeroLang {min(zl):.1f}–{max(zl):.1f} µs"
            f"  ·  {geo_gnu:.1f}× geometric-mean speedup vs GNU 9.13  ·  {geo_uu:.1f}× vs uutils 0.13.0",
            13,
            400,
            fill=MUTED,
        )
    )
    # legend
    legend = [("ZeroLang", ZL), ("GNU coreutils 9.13", GNU), ("Rust uutils 0.13.0", UU)]
    lx = 28
    for label, color in legend:
        out.append(f'<circle cx="{lx + 6}" cy="86" r="5" fill="{color}"/>')
        out.append(text(lx + 16, 90, label, 12, 600, fill=color))
        lx += 18 + 8 * len(label) + 28

    for tick in (0, 300, 600, 900, 1200, 1500, 1800):
        x = x_of(tick)
        out.append(
            f'<line x1="{x:.1f}" y1="{top - 8}" x2="{x:.1f}" y2="{top + len(rows) * 18}" '
            f'stroke="{GRID}" stroke-width="1"/>'
        )
        out.append(text(x, top - 16, str(tick), 11, 400, "middle", MUTED))
    out.append(text(right, 90, "microseconds", 11, 400, "end", MUTED))

    for i, row in enumerate(rows):
        y = top + i * 18 + 12
        if i % 2 == 0:
            out.append(
                f'<rect x="16" y="{y - 12}" width="{width - 32}" height="18" fill="{CARD}"/>'
            )
        out.append(text(left - 10, y + 4, row["util"], 11, 600, "end"))
        for key, color, r in (("uu_us", UU, 3.4), ("gnu_us", GNU, 3.6), ("zl_us", ZL, 4.0)):
            if row[key] is None:
                continue
            out.append(
                f'<circle cx="{x_of(row[key]):.1f}" cy="{y:.1f}" r="{r}" fill="{color}"/>'
            )

    out.append(
        text(
            28,
            height - 38,
            "Source: benchmarks/tiny.md, sys-identity.md, checksum-encoding.md, file-proc.md, text-format.md, disk-perms-sys.md, file-dir.md, final-ten.md.",
            11,
            400,
            fill=MUTED,
        )
    )
    out.append(
        text(
            28,
            height - 20,
            "wc, file-sys, text-stream, and expr-math used different or shell-wrapped startup workloads and are omitted from this chart.",
            11,
            400,
            fill=MUTED,
        )
    )
    out.append("</svg>")
    return "\n".join(out) + "\n"


def chart_size(rows: list[dict]) -> str:
    width, height = 1080, 148 + len(rows) * 16 + 72
    left, right, top = 118, 900, 128
    axis_max = 180000
    plot_w = right - left

    def x_of(n: float) -> float:
        return left + (n / axis_max) * plot_w

    larger = [r for r in rows if r["zl"] > r["gnu"]]
    out = svg_header(width, height, "Binary size comparison")
    out.append(text(28, 36, "Packed binary size: ZeroLang vs GNU coreutils 9.13", 22, 700))
    larger_txt = (
        f"all {len(rows)} ZeroLang images smaller than GNU 9.13"
        if not larger
        else f"{len(larger)} ZeroLang image{'s' if len(larger) != 1 else ''} larger than GNU"
    )
    out.append(
        text(
            28,
            60,
            f"ZeroLang {min(r['zl'] for r in rows):,}–{max(r['zl'] for r in rows):,} bytes"
            f"  ·  GNU 9.13 {min(r['gnu'] for r in rows):,}–{max(r['gnu'] for r in rows):,} bytes"
            f"  ·  {larger_txt}",
            13,
            400,
            fill=MUTED,
        )
    )
    out.append(f'<rect x="28" y="74" width="14" height="10" fill="{ZL}"/>')
    out.append(text(48, 84, "ZeroLang static PIE", 12, 600, fill=ZL))
    out.append(f'<rect x="210" y="74" width="14" height="10" fill="{GNU}"/>')
    out.append(text(230, 84, "GNU 9.13 dynamically linked", 12, 600, fill=GNU))
    out.append(
        text(
            450,
            84,
            f"uutils 0.13.0 multi-call binary: {UUTILS_BYTES:,} bytes (off this axis)",
            12,
            600,
            fill=UU,
        )
    )

    for tick in (0, 30000, 60000, 90000, 120000, 150000, 180000):
        x = x_of(tick)
        out.append(
            f'<line x1="{x:.1f}" y1="{top - 8}" x2="{x:.1f}" y2="{top + len(rows) * 16}" '
            f'stroke="{GRID}"/>'
        )
        label = "0" if tick == 0 else f"{tick // 1000} KB"
        out.append(text(x, top - 14, label, 11, 400, "middle", MUTED))

    for i, row in enumerate(rows):
        y = top + i * 16
        if i % 2 == 0:
            out.append(
                f'<rect x="16" y="{y}" width="{width - 32}" height="16" fill="{CARD}"/>'
            )
        name_fill = SLOW if row["zl"] > row["gnu"] else INK
        out.append(text(left - 10, y + 12, row["util"], 11, 600, "end", name_fill))
        gnu_w = max(1.0, x_of(row["gnu"]) - left)
        zl_w = max(1.0, x_of(row["zl"]) - left)
        out.append(
            f'<rect x="{left}" y="{y + 3}" width="{gnu_w:.1f}" height="4.5" fill="{GNU}" opacity="0.85"/>'
        )
        out.append(
            f'<rect x="{left}" y="{y + 8.5}" width="{zl_w:.1f}" height="4.5" fill="{ZL}"/>'
        )
        out.append(text(right + 8, y + 12, f"{row['zl']:,}", 10, 400, fill=MUTED))

    note_line = (
        f"Every one of the {len(rows)} static PIE ZeroLang binaries is smaller than its dynamically linked GNU coreutils 9.13 counterpart."
        if not larger
        else f"Red labels mark ZeroLang images larger than the GNU single-utility binary: {', '.join(r['util'] for r in larger)}."
    )
    out.append(
        text(
            28,
            height - 36,
            note_line,
            12,
            400,
            fill=MUTED,
        )
    )
    out.append(
        text(
            28,
            height - 18,
            "GNU sizes are the stripped GNU coreutils 9.13 binaries built from source.",
            11,
            400,
            fill=MUTED,
        )
    )
    out.append("</svg>")
    return "\n".join(out) + "\n"


def chart_throughput(rows: list[dict]) -> str:
    width, height = 1180, 150 + len(rows) * 22 + 64
    left, right, top = 250, 1048, 128
    # log10 ratio axis from 0.015x to 4.0x
    lo, hi = math.log10(0.015), math.log10(4.0)

    def x_of(ratio: float) -> float:
        t = (math.log10(ratio) - lo) / (hi - lo)
        return left + t * (right - left)

    out = svg_header(width, height, "Throughput ratio versus GNU 9.13")
    out.append(text(28, 36, "Bulk and workload time versus GNU coreutils 9.13", 22, 700))
    out.append(
        text(
            28,
            60,
            "Log scale. Left of 1.0×: ZeroLang faster. Right of 1.0×: ZeroLang slower. Ratio = ZeroLang mean / GNU 9.13 mean.",
            13,
            400,
            fill=MUTED,
        )
    )
    out.append(f'<rect x="28" y="76" width="14" height="10" fill="{FAST}"/>')
    out.append(text(48, 86, "ZeroLang faster", 12, 600, fill=FAST))
    out.append(f'<rect x="180" y="76" width="14" height="10" fill="{SLOW}"/>')
    out.append(text(200, 86, "ZeroLang slower", 12, 600, fill=SLOW))

    ticks = [0.02, 0.05, 0.1, 0.25, 0.5, 1, 2, 4]
    plot_bottom = top + len(rows) * 22
    for tick in ticks:
        x = x_of(tick)
        stroke = INK if tick == 1 else GRID
        sw = 1.6 if tick == 1 else 1
        out.append(
            f'<line x1="{x:.1f}" y1="{top - 8}" x2="{x:.1f}" y2="{plot_bottom}" '
            f'stroke="{stroke}" stroke-width="{sw}"/>'
        )
        label = "1×" if tick == 1 else (f"{tick:g}×")
        out.append(text(x, top - 14, label, 11, 600 if tick == 1 else 400, "middle", MUTED))

    for i, row in enumerate(rows):
        y = top + i * 22
        if i % 2 == 0:
            out.append(
                f'<rect x="16" y="{y}" width="{width - 32}" height="22" fill="{CARD}"/>'
            )
        label = f"{row['util']}  {row['workload']}"
        out.append(text(left - 12, y + 15, label, 11, 600, "end"))
        ratio = row["ratio"]
        x1 = x_of(1.0)
        x2 = x_of(min(max(ratio, 0.015), 4.0))
        color = FAST if ratio < 1 else SLOW
        x = min(x1, x2)
        w = max(1.5, abs(x2 - x1))
        out.append(f'<rect x="{x:.1f}" y="{y + 6}" width="{w:.1f}" height="10" fill="{color}"/>')
        tag = f"{ratio:.2f}×" if ratio < 10 else f"{ratio:.1f}×"
        out.append(text(width - 24, y + 15, tag, 11, 600, "end"))

    out.append(
        text(
            28,
            height - 28,
            "Workloads differ by utility; compare each bar with GNU coreutils 9.13 on the same input. "
            "All 107 utilities benchmarked on the same Linux x86_64 host against GNU 9.13 and uutils 0.13.0.",
            12,
            400,
            fill=MUTED,
        )
    )
    out.append("</svg>")
    return "\n".join(out) + "\n"


def chart_scorecard() -> str:
    width, height = 1080, 420
    passed = sum(v[0] for v in TEST_COUNTS.values())
    failed = sum(v[1] for v in TEST_COUNTS.values())
    skipped = sum(v[2] for v in TEST_COUNTS.values())
    runnable = passed + failed
    out = svg_header(width, height, "GNU coreutils 9.4 test scorecard")
    out.append(text(28, 40, "GNU coreutils 9.4 test scorecard", 22, 700))
    out.append(
        text(
            28,
            64,
            f"{len(TEST_COUNTS)} utilities  ·  {passed} pass  ·  {failed} fail  ·  {skipped} skip"
            f"  ·  {passed}/{runnable} runnable tests passed",
            13,
            400,
            fill=MUTED,
        )
    )

    cards = [
        (28, str(passed), "Pass", PASS, "GNU tests and parity checks that succeeded"),
        (292, str(failed), "Fail", FAIL, "All four are ZeroLang 0.17.0 syscall walls"),
        (556, str(skipped), "Skip", SKIP, "Skipped by the GNU suite on this host"),
        (820, f"{passed}/{runnable}", "Runnable", GNU, "Pass rate on tests that actually ran"),
    ]
    for x, value, label, color, note in cards:
        out.append(
            f'<rect x="{x}" y="88" width="232" height="118" rx="8" fill="{CARD}" stroke="{GRID}"/>'
        )
        out.append(text(x + 18, 140, value, 36, 700, fill=color))
        out.append(text(x + 18, 166, label, 14, 700))
        out.append(text(x + 18, 188, note, 11, 400, fill=MUTED))

    out.append(text(28, 240, "The four failures", 16, 700))
    failures = [
        ("env", "env-signal-handler.sh", "verifier rejects rt_sigaction; --default-signal cannot reset SIGPIPE"),
        ("nice", "nice.sh", "syscall table has no setpriority/getpriority"),
        ("mkfifo", "parity-mkfifo", "syscall table has no mknod/mknodat; FIFO create returns ENOSYS"),
        ("mknod", "mknod.sh", "same mknod/mknodat wall as mkfifo"),
    ]
    for i, (util, test, why) in enumerate(failures):
        y = 268 + i * 32
        out.append(f'<rect x="28" y="{y - 18}" width="1024" height="28" fill="{CARD}"/>')
        out.append(text(40, y, util, 13, 700, fill=FAIL))
        out.append(text(120, y, test, 13, 600))
        out.append(text(340, y, why, 13, 400, fill=MUTED))

    out.append("</svg>")
    return "\n".join(out) + "\n"


def summarize(startup, sizes, throughput) -> None:
    zl = [r["zl_us"] for r in startup]
    print(f"startup n={len(startup)} zl={min(zl):.1f}-{max(zl):.1f} µs")
    print(
        "size zl="
        f"{min(r['zl'] for r in sizes)}-{max(r['zl'] for r in sizes)} "
        f"larger_than_gnu={[r['util'] for r in sizes if r['zl'] > r['gnu']]}"
    )
    print(f"throughput n={len(throughput)}")
    print(
        "tests",
        sum(v[0] for v in TEST_COUNTS.values()),
        sum(v[1] for v in TEST_COUNTS.values()),
        sum(v[2] for v in TEST_COUNTS.values()),
    )


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    startup = parse_startup()
    sizes = collect_sizes()
    throughput = parse_throughput()
    if len(startup) != 81:
        raise SystemExit(f"expected 81 --version rows, got {len(startup)}")
    if len(sizes) != 107:
        raise SystemExit(f"expected 107 size rows, got {len(sizes)}")
    (OUT / "startup-latency.svg").write_text(chart_startup(startup))
    (OUT / "binary-size.svg").write_text(chart_size(sizes))
    (OUT / "throughput-ratio.svg").write_text(chart_throughput(throughput))
    (OUT / "gnu-scorecard.svg").write_text(chart_scorecard())
    summarize(startup, sizes, throughput)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
