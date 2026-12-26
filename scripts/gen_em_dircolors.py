#!/usr/bin/env python3
"""Generate ZeroLang dircolors with fast inline ASCII-LZ77 unpack and zero-vcall parser."""
from __future__ import annotations

import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from gen_em_common import EM, F_ARGC, F_FD, F_HEAP, F_STATUS, help_ver
from hexasm import (
    RAX, RBX, RCX, RDI, RDX, RSI, R8, R9, R10, R11, R12, R13, R14, R15,
    SYS_READ, SYS_WRITE,
)

ROOT = Path(__file__).resolve().parents[1]

# Frame slots (safely below EM_VSP = 0x27000)
F_SYN = 0x25000
F_PRINTDB = 0x25008
F_PRINTLS = 0x25010
F_STATE = 0x25018
F_LINE = 0x25020
F_OK = 0x25028
F_OUT = 0x25030
F_OUTP = 0x25038
F_TERM = 0x25040
F_CTERM = 0x25048
F_FNAME = 0x25050
F_KEY = 0x25058
F_ARG = 0x25060
F_IN = 0x25070
F_INN = 0x25078
F_CUR = 0x25080
F_INEND = 0x25088
F_EPFX = 0x25090

# Heap regions inside 8 MiB MAP_ANON region at F_HEAP:
OFF_IN = 0x000000          # up to 1 MiB input/unpacked database
OFF_OUT = 0x100000         # up to 1 MiB output buffer

SLACK = [
    "NORMAL", "NORM", "FILE", "RESET", "DIR", "LNK", "LINK",
    "SYMLINK", "ORPHAN", "MISSING", "FIFO", "PIPE", "SOCK", "BLK", "BLOCK",
    "CHR", "CHAR", "DOOR", "EXEC", "LEFT", "LEFTCODE", "RIGHT", "RIGHTCODE",
    "END", "ENDCODE", "SUID", "SETUID", "SGID", "SETGID", "STICKY",
    "OTHER_WRITABLE", "OWR", "STICKY_OTHER_WRITABLE", "OWT", "CAPABILITY",
    "MULTIHARDLINK", "CLRTOEOL",
]
LS = [
    "no", "no", "fi", "rs", "di", "ln", "ln", "ln", "or", "mi", "pi", "pi",
    "so", "bd", "bd", "cd", "cd", "do", "ex", "lc", "lc", "rc", "rc", "ec", "ec",
    "su", "su", "sg", "sg", "st", "ow", "ow", "tw", "tw", "ca", "mh", "cl",
]
assert len(SLACK) == len(LS) and all(len(x) == 2 for x in LS)


def load_database() -> bytes:
    header = ROOT / ".deps/coreutils-9.4/src/dircolors.h"
    text = header.read_text()
    chars = re.findall(r"'(?:\\.|[^'])*'|\b0\b", text)
    lines: list[str] = []
    cur: list[str] = []
    for tok in chars:
        if tok == "0":
            lines.append("".join(cur))
            cur = []
            continue
        body = tok[1:-1]
        cur.append(bytes(body, "utf-8").decode("unicode_escape"))
    return ("\n".join(lines) + "\n").encode()


def compress_ascii_lz(data: bytes) -> bytes:
    """Optimal-DP byte-aligned LZ77 for 7-bit ASCII (0x01..0x7F).
    Encoding:
      0x00: EOF
      0x01..0x7F: literal ASCII byte directly
      0x80..0xF7: 2-byte match: len = ((b0 >> 3) & 0xF) + 3 (3..17),
                                dist = (((b0 & 7) << 8) | b1) + 1 (1..2048)
      0xFF: 4-byte match: len = b1 + 3 (3..258), dist = b2 | (b3 << 8) (1..65535)
    """
    if not all(1 <= b <= 0x7F for b in data):
        raise SystemExit("dircolors database contains non-7-bit-ASCII byte")
    n = len(data)
    pos_map: dict[bytes, list[int]] = defaultdict(list)
    matches: list[list[tuple[int, int, int]]] = [[] for _ in range(n)]
    for pos in range(n):
        if pos + 3 <= n:
            key = data[pos:pos + 3]
            best_by_len: dict[int, tuple[int, int]] = {}
            for idx in reversed(pos_map[key]):
                dist = pos - idx
                if dist > 65535:
                    break
                ml = 3
                max_ml = min(258, n - pos)
                while ml < max_ml and data[idx + ml] == data[pos + ml]:
                    ml += 1
                if dist <= 2048:
                    l2 = min(ml, 17)
                    for l in range(3, l2 + 1):
                        if l not in best_by_len or best_by_len[l][0] > 2:
                            best_by_len[l] = (2, dist)
                if ml >= 5:
                    if ml not in best_by_len or best_by_len[ml][0] > 4:
                        best_by_len[ml] = (4, dist)
            matches[pos] = [(l, c, d) for l, (c, d) in best_by_len.items()]
            pos_map[key].append(pos)
    inf = 10**9
    dp = [inf] * (n + 1)
    choice: list[tuple[int, int, int]] = [(1, 0, 0)] * n
    dp[n] = 0
    for pos in range(n - 1, -1, -1):
        dp[pos] = 1 + dp[pos + 1]
        choice[pos] = (1, 0, 0)
        for l, c, d in matches[pos]:
            cand = c + dp[pos + l]
            if cand < dp[pos]:
                dp[pos] = cand
                choice[pos] = (l, c, d)
    out = bytearray()
    pos = 0
    while pos < n:
        l, c, d = choice[pos]
        if c == 0:
            out.append(data[pos])
            pos += 1
        elif c == 2:
            dm = d - 1
            out.append(0x80 | ((l - 3) << 3) | (dm >> 8))
            out.append(dm & 0xFF)
            pos += l
        else:
            out.append(0xFF)
            out.append(l - 3)
            out.append(d & 0xFF)
            out.append((d >> 8) & 0xFF)
            pos += l
    out.append(0)
    # Self-verify round-trip
    dec = bytearray()
    i = 0
    while True:
        b = out[i]
        i += 1
        if b == 0:
            break
        if b < 0x80:
            dec.append(b)
        elif b == 0xFF:
            ml = out[i] + 3
            dist = out[i + 1] | (out[i + 2] << 8)
            i += 3
            for _ in range(ml):
                dec.append(dec[-dist])
        else:
            ml = ((b >> 3) & 0xF) + 3
            dist = (((b & 7) << 8) | out[i]) + 1
            i += 1
            for _ in range(ml):
                dec.append(dec[-dist])
    if bytes(dec) != data:
        raise SystemExit("ASCII-LZ77 round-trip mismatch")
    return bytes(out)


def emit_inline_strcase(a, tag: str, hit_label: str, miss_label: str) -> None:
    """Compare NUL-terminated RSI and RDI case-insensitively. Jumps to hit_label or miss_label.
    Clobbers RAX, RCX, RSI, RDI."""
    a.label(f"{tag}_l")
    a.load8(RAX, RSI)
    a.load8(RCX, RDI)
    a.cmp_ri(RAX, 0x61)
    a.jb(f"{tag}_a")
    a.cmp_ri(RAX, 0x7A)
    a.ja(f"{tag}_a")
    a.sub_ri(RAX, 32)
    a.label(f"{tag}_a")
    a.cmp_ri(RCX, 0x61)
    a.jb(f"{tag}_b")
    a.cmp_ri(RCX, 0x7A)
    a.ja(f"{tag}_b")
    a.sub_ri(RCX, 32)
    a.label(f"{tag}_b")
    a.cmp_rr(RAX, RCX)
    a.jne(miss_label)
    a.test_rr(RAX, RAX)
    a.jz(hit_label)
    a.inc(RSI)
    a.inc(RDI)
    a.jmp(f"{tag}_l")


def emit_inline_app(a, tag: str) -> None:
    """Append NUL-terminated C string RSI to buffer at RDI, advancing RDI.
    Applies shell/LS_COLORS quoting unless R9 (printls) != 0.
    Preserves R9, R10, R11, R12, R13, R14. Clobbers RAX, RCX, RDX, R8, RSI."""
    a.mov_ri32(R8, 1)                     # needbs = 1
    a.test_rr(R9, R9)
    a.jnz(f"{tag}_raw_l")
    # Shell-quoted fast loop
    a.label(f"{tag}_q_l")
    a.load8(RAX, RSI)
    a.test_rr(RAX, RAX)
    a.jz(f"{tag}_done")
    a.cmp_ri(RAX, 0x27)                   # '\''
    a.jne(f"{tag}_q_bs")
    a.store8_ri(RDI, 0x27, 0)
    a.store8_ri(RDI, 0x5C, 1)
    a.store8_ri(RDI, 0x27, 2)
    a.store8_ri(RDI, 0x27, 3)
    a.add_ri(RDI, 4)
    a.mov_ri32(R8, 1)
    a.inc(RSI)
    a.jmp(f"{tag}_q_l")
    a.label(f"{tag}_q_bs")
    a.cmp_ri(RAX, 0x5C)                   # '\\'
    a.je(f"{tag}_q_tog")
    a.cmp_ri(RAX, 0x5E)                   # '^'
    a.jne(f"{tag}_q_ce")
    a.label(f"{tag}_q_tog")
    a.xor32_ri(R8, 1)
    a.store8_r(RDI, RAX)
    a.inc(RDI)
    a.inc(RSI)
    a.jmp(f"{tag}_q_l")
    a.label(f"{tag}_q_ce")
    a.cmp_ri(RAX, 0x3A)                   # ':'
    a.je(f"{tag}_q_esc")
    a.cmp_ri(RAX, 0x3D)                   # '='
    a.jne(f"{tag}_q_def")
    a.label(f"{tag}_q_esc")
    a.test_rr(R8, R8)
    a.jz(f"{tag}_q_def")
    a.store8_ri(RDI, 0x5C)
    a.inc(RDI)
    a.label(f"{tag}_q_def")
    a.mov_ri32(R8, 1)
    a.store8_r(RDI, RAX)
    a.inc(RDI)
    a.inc(RSI)
    a.jmp(f"{tag}_q_l")

    # Raw loop for --print-ls-colors
    a.label(f"{tag}_raw_l")
    a.load8(RAX, RSI)
    a.test_rr(RAX, RAX)
    a.jz(f"{tag}_done")
    a.store8_r(RDI, RAX)
    a.inc(RDI)
    a.inc(RSI)
    a.jmp(f"{tag}_raw_l")
    a.label(f"{tag}_done")


def emit_inline_write_all(a, g: EM, tag: str) -> None:
    """Write RDX bytes from RSI to stdout (fd 1) via inline write() syscall."""
    g.sys.add("write")
    a.mov_ri32(RDI, 1)
    a.label(f"{tag}_l")
    a.test_rr(RDX, RDX)
    a.jz(f"{tag}_d")
    a.mov_ri32(RAX, SYS_WRITE)
    a.syscall("write")
    a.test_rr(RAX, RAX)
    a.jle(f"{tag}_f")
    a.add_rr(RSI, RAX)
    a.sub_rr(RDX, RAX)
    a.jmp(f"{tag}_l")
    a.label(f"{tag}_f")
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_STATUS)
    a.label(f"{tag}_d")


def emit() -> None:
    db = load_database()
    if b"COLORTERM" not in db or len(db) < 1000:
        raise SystemExit(f"dircolors database looks wrong: {len(db)} bytes")
    packed = compress_ascii_lz(db)

    g = EM("dircolors")
    help_txt, ver = help_ver("dircolors", "[OPTION]... [FILE]")
    g.add_common_strings(help_txt, ver)
    for lab, text in (
        ("opt_pd", "--print-database"), ("opt_pls", "--print-ls-colors"),
        ("opt_sh", "--sh"), ("opt_bs", "--bourne-shell"),
        ("opt_csh", "--csh"), ("opt_cs", "--c-shell"),
        ("dash", "-"),
        ("kw_term", "TERM"), ("kw_cterm", "COLORTERM"),
        ("kw_opt", "OPTIONS"), ("kw_color", "COLOR"), ("kw_eight", "EIGHTBIT"),
        ("env_shell", "SHELL"),
        ("none", "none"), ("empty", ""),
        ("csh", "csh"), ("tcsh", "tcsh"),
        ("pre_b", "LS_COLORS='"), ("suf_b", "';\nexport LS_COLORS\n"),
        ("pre_c", "setenv LS_COLORS '"), ("suf_c", "'\n"),
        ("esc_on", "\x1b["), ("esc_off", "\x1b[0m"),
        ("err_miss_a", ": invalid line;  missing second token\n"),
        ("err_unrec", ": unrecognized keyword "),
        ("err_clash1", "options --print-database and --print-ls-colors are mutually exclusive\n"),
        ("err_clash2", "the options to output non shell syntax,\nand to select a shell syntax are mutually exclusive\n"),
        ("err_extra", "extra operand "),
        ("err_shell", "no SHELL environment variable, and no shell type option given\n"),
        ("err_bad", "unrecognized option "),
        ("sq", "'"), ("colon", ":"),
    ):
        g.addz(lab, text)
    g.addz("slack", "\0".join(SLACK))
    g.addz("lscodes", "\0".join(LS))
    g.add("dcz", packed)

    g.startup_heap()
    a = g.a
    a.call("rt_help_version_sole")
    a.jmp("dc_main")
    emit_subs(g)

    a.label("dc_main")
    a.xor32(RAX)
    a.store64(R15, RAX, F_SYN)
    a.store64(R15, RAX, F_PRINTDB)
    a.store64(R15, RAX, F_PRINTLS)
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_OK)
    a.mov_ri(RAX, 3)
    a.store64(R15, RAX, F_STATE)
    a.mov_ri(R12, 1)

    a.label("dc_opt")
    a.load64(RAX, R15, F_ARGC)
    a.cmp_rr(R12, RAX)
    a.jge("dc_opts_done")
    a.mov_rr(RCX, R12)
    a.call("rt_argv")
    a.mov_rr(R13, RAX)
    a.load8(RCX, R13)
    a.cmp_ri(RCX, 0x2D)
    a.jne("dc_opts_done")
    a.load8(RCX, R13, 1)
    a.test_rr(RCX, RCX)
    a.jz("dc_opts_done")
    a.cmp_ri(RCX, 0x2D)
    a.jne("dc_short")
    a.load8(RCX, R13, 2)
    a.test_rr(RCX, RCX)
    a.jnz("dc_long")
    a.inc(R12)
    a.jmp("dc_opts_done")

    a.label("dc_long")
    # GNU getopt_long accepts a unique abbreviation of a long option.
    a.mov_rr(RDI, R13)
    a.xor32(R8)
    a.xor32(R9)
    for lab, slot, val in (
        ("opt_pd", F_PRINTDB, 1),
        ("opt_pls", F_PRINTLS, 1),
        ("opt_sh", F_SYN, 1),
        ("opt_bs", F_SYN, 1),
        ("opt_csh", F_SYN, 2),
        ("opt_cs", F_SYN, 2),
        ("opt_help", 0, 0),
        ("opt_ver", 0, 0),
    ):
        a.lea_rip(RSI, lab)
        a.push(RDI)
        a.push(R8)
        a.push(R9)
        a.call("dc_prefix")
        a.pop(R9)
        a.pop(R8)
        a.pop(RDI)
        a.test_rr(RAX, RAX)
        a.jz("dc_nl_" + lab)
        a.inc(R8)
        a.mov_ri(R9, slot)
        a.mov_ri(R10, val)
        a.lea_rip(R11, lab)
        a.label("dc_nl_" + lab)
    a.cmp_ri(R8, 1)
    a.jne("dc_bad")
    a.test_rr(R9, R9)
    a.jnz("dc_long_set")
    a.mov_rr(RSI, R11)
    a.lea_rip(RAX, "opt_help")
    a.cmp_rr(RSI, RAX)
    a.je("rt_do_help")
    a.jmp("rt_do_ver")
    a.label("dc_long_set")
    a.mov_rr(RAX, R10)
    a.cmp_ri(R9, F_PRINTDB)
    a.jne("dc_ls_slot")
    a.store64(R15, RAX, F_PRINTDB)
    a.jmp("dc_long_next")
    a.label("dc_ls_slot")
    a.cmp_ri(R9, F_PRINTLS)
    a.jne("dc_syn_slot")
    a.store64(R15, RAX, F_PRINTLS)
    a.jmp("dc_long_next")
    a.label("dc_syn_slot")
    a.store64(R15, RAX, F_SYN)
    a.label("dc_long_next")
    a.inc(R12)
    a.jmp("dc_opt")

    a.label("dc_short")
    a.load8(RCX, R13, 2)
    a.test_rr(RCX, RCX)
    a.jnz("dc_bad")
    a.load8(RCX, R13, 1)
    a.cmp_ri(RCX, 0x62)
    a.jne("dc_sc")
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_SYN)
    a.inc(R12)
    a.jmp("dc_opt")
    a.label("dc_sc")
    a.cmp_ri(RCX, 0x63)
    a.jne("dc_sp")
    a.mov_ri(RAX, 2)
    a.store64(R15, RAX, F_SYN)
    a.inc(R12)
    a.jmp("dc_opt")
    a.label("dc_sp")
    a.cmp_ri(RCX, 0x70)
    a.jne("dc_bad")
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_PRINTDB)
    a.inc(R12)
    a.jmp("dc_opt")

    a.label("dc_bad")
    a.call("rt_err_prog")
    a.lea_rip(RSI, "err_bad")
    a.call("rt_eputs")
    a.mov_rr(RSI, R13)
    a.call("rt_eputs")
    a.lea_rip(RSI, "nlz")
    a.call("rt_eputs")
    a.call("rt_try_help")
    g.exit_(1)

    a.label("dc_opts_done")
    a.load64(RAX, R15, F_PRINTDB)
    a.load64(RCX, R15, F_PRINTLS)
    a.test_rr(RAX, RAX)
    a.jz("dc_c2")
    a.test_rr(RCX, RCX)
    a.jz("dc_c2")
    a.call("rt_err_prog")
    a.lea_rip(RSI, "err_clash1")
    a.call("rt_eputs")
    a.call("rt_try_help")
    g.exit_(1)
    a.label("dc_c2")
    a.load64(RAX, R15, F_PRINTDB)
    a.load64(RCX, R15, F_PRINTLS)
    a.or_rr(RAX, RCX)
    a.jz("dc_c3")
    a.load64(RCX, R15, F_SYN)
    a.test_rr(RCX, RCX)
    a.jz("dc_c3")
    a.call("rt_err_prog")
    a.lea_rip(RSI, "err_clash2")
    a.call("rt_eputs")
    a.call("rt_try_help")
    g.exit_(1)
    a.label("dc_c3")
    a.load64(RAX, R15, F_ARGC)
    a.sub_rr(RAX, R12)
    a.load64(RCX, R15, F_PRINTDB)
    a.test_rr(RCX, RCX)
    a.jnz("dc_pdb_args")
    a.cmp_ri(RAX, 1)
    a.jle("dc_run")
    a.jmp("dc_extra")
    a.label("dc_pdb_args")
    a.test_rr(RAX, RAX)
    a.jz("dc_run")
    a.label("dc_extra")
    a.call("rt_err_prog")
    a.lea_rip(RSI, "err_extra")
    a.call("rt_eputs")
    a.mov_rr(RCX, R12)
    a.call("rt_argv")
    a.mov_rr(RSI, RAX)
    a.call("dc_quote_err")
    a.lea_rip(RSI, "nlz")
    a.call("rt_eputs")
    a.call("rt_try_help")
    g.exit_(1)

    a.label("dc_run")
    a.load64(RAX, R15, F_PRINTDB)
    a.test_rr(RAX, RAX)
    a.jz("dc_need_shell")
    # --print-database: inline unpack to F_HEAP and write in 1 syscall!
    a.load64(RDI, R15, F_HEAP)
    a.mov_rr(RSI, RDI)
    a.push(RSI)
    emit_inline_lz_unpack(a, "lzp")
    a.pop(RSI)
    a.mov_ri(RDX, len(db))
    emit_inline_write_all(a, g, "wp")
    g.exit_(0)

    a.label("dc_need_shell")
    a.load64(RAX, R15, F_PRINTLS)
    a.test_rr(RAX, RAX)
    a.jnz("dc_shell_ok")
    a.load64(RAX, R15, F_SYN)
    a.test_rr(RAX, RAX)
    a.jnz("dc_shell_ok")
    a.lea_rip(RSI, "env_shell")
    a.call("rt_getenv")
    a.test_rr(RAX, RAX)
    a.jz("dc_noshell")
    a.load8(RCX, RAX)
    a.test_rr(RCX, RCX)
    a.jz("dc_noshell")
    a.mov_rr(RSI, RAX)
    a.mov_rr(R8, RAX)
    a.label("dc_base")
    a.load8(RCX, R8)
    a.test_rr(RCX, RCX)
    a.jz("dc_base_d")
    a.cmp_ri(RCX, 0x2F)
    a.jne("dc_base_n")
    a.lea_base_disp(RSI, R8, 1)
    a.label("dc_base_n")
    a.inc(R8)
    a.jmp("dc_base")
    a.label("dc_base_d")
    a.mov_rr(RDI, RSI)
    a.lea_rip(RSI, "csh")
    a.push(RDI)
    a.call("rt_streq")
    a.pop(RDI)
    a.test_rr(RAX, RAX)
    a.jnz("dc_csh")
    a.lea_rip(RSI, "tcsh")
    a.call("rt_streq")
    a.test_rr(RAX, RAX)
    a.jnz("dc_csh")
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_SYN)
    a.jmp("dc_shell_ok")
    a.label("dc_csh")
    a.mov_ri(RAX, 2)
    a.store64(R15, RAX, F_SYN)
    a.jmp("dc_shell_ok")
    a.label("dc_noshell")
    a.call("rt_err_prog")
    a.lea_rip(RSI, "err_shell")
    a.call("rt_eputs")
    g.exit_(1)

    a.label("dc_shell_ok")
    a.lea_rip(RSI, "kw_term")
    a.call("rt_getenv")
    a.test_rr(RAX, RAX)
    a.jz("dc_tn")
    a.load8(RCX, RAX)
    a.test_rr(RCX, RCX)
    a.jnz("dc_ts")
    a.label("dc_tn")
    a.lea_rip(RAX, "none")
    a.label("dc_ts")
    a.store64(R15, RAX, F_TERM)
    a.lea_rip(RSI, "kw_cterm")
    a.call("rt_getenv")
    a.test_rr(RAX, RAX)
    a.jnz("dc_cs")
    a.lea_rip(RAX, "empty")
    a.label("dc_cs")
    a.store64(R15, RAX, F_CTERM)

    # Set up output buffer at F_HEAP + OFF_OUT; prepend shell prefix so the whole output is 1 write()!
    a.load64(RDI, R15, F_HEAP)
    a.lea_base_disp(RDI, RDI, OFF_OUT)
    a.store64(R15, RDI, F_OUT)
    a.load64(RAX, R15, F_PRINTLS)
    a.test_rr(RAX, RAX)
    a.jnz("dc_pre_done")
    a.load64(RAX, R15, F_SYN)
    a.cmp_ri(RAX, 2)
    a.je("dc_pre_c")
    a.lea_rip(RSI, "pre_b")
    a.jmp("dc_pre_cp")
    a.label("dc_pre_c")
    a.lea_rip(RSI, "pre_c")
    a.label("dc_pre_cp")
    a.load8(RAX, RSI)
    a.test_rr(RAX, RAX)
    a.jz("dc_pre_done")
    a.store8_r(RDI, RAX)
    a.inc(RSI)
    a.inc(RDI)
    a.jmp("dc_pre_cp")
    a.label("dc_pre_done")
    a.store64(R15, RDI, F_OUTP)

    # Load input: built-in database (inline LZ77 unpack) or file/stdin
    a.load64(RAX, R15, F_ARGC)
    a.cmp_rr(R12, RAX)
    a.jl("dc_file")
    a.load64(RDI, R15, F_HEAP)
    a.store64(R15, RDI, F_IN)
    emit_inline_lz_unpack(a, "lzd")
    a.mov_ri(RAX, len(db))
    a.store64(R15, RAX, F_INN)
    a.xor32(RAX)
    a.store64(R15, RAX, F_FNAME)
    a.jmp("dc_loaded")

    a.label("dc_file")
    a.mov_rr(RCX, R12)
    a.call("rt_argv")
    a.store64(R15, RAX, F_FNAME)
    a.mov_rr(RDI, RAX)
    a.lea_rip(RSI, "dash")
    a.call("rt_streq")
    a.test_rr(RAX, RAX)
    a.jnz("dc_stdin")
    a.load64(RSI, R15, F_FNAME)
    a.call("rt_open")
    a.test_rr(RAX, RAX)
    a.js("dc_openfail")
    a.store64(R15, RAX, F_FD)
    a.jmp("dc_read")
    a.label("dc_stdin")
    a.xor32(RAX)
    a.store64(R15, RAX, F_FD)
    a.label("dc_read")
    g.sys.add("read")
    a.load64(R14, R15, F_HEAP)
    a.store64(R15, R14, F_IN)
    a.xor32(R13)
    a.load64(RBX, R15, F_FD)
    a.label("dc_rd")
    a.mov_ri32(RAX, SYS_READ)
    a.mov_rr(RDI, RBX)
    a.lea_idx(RSI, R14, R13, 1)
    a.mov_ri32(RDX, 65536)
    a.syscall("read")
    a.test_rr(RAX, RAX)
    a.jz("dc_rd_done")
    a.js("dc_openfail")
    a.add_rr(R13, RAX)
    a.cmp_ri(R13, (1 << 20) - 65536)
    a.jb("dc_rd")
    a.label("dc_rd_done")
    a.store64(R15, R13, F_INN)
    a.load64(RDI, R15, F_FD)
    a.test_rr(RDI, RDI)
    a.jz("dc_loaded")
    a.call("rt_close")

    # ---- Hot inline parser over [F_IN .. F_IN + F_INN) with ZERO vcalls on normal lines ----
    a.label("dc_loaded")
    a.load64(R12, R15, F_IN)              # R12 = cursor
    a.load64(RAX, R15, F_INN)
    a.lea_idx(R13, R12, RAX, 1)           # R13 = input end
    a.store8_ri(R13, 0)                   # NUL sentinel at end
    a.store64(R15, R13, F_INEND)
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_LINE)

    a.label("dc_lines")
    a.cmp_rr(R12, R13)
    a.jge("dc_out")
    # Skip leading spaces/tabs on this line
    a.label("dc_l_sp")
    a.load8(RAX, R12)
    a.cmp_ri(RAX, 0x20)
    a.je("dc_l_sp1")
    a.cmp_ri(RAX, 9)
    a.jne("dc_l_chk")
    a.label("dc_l_sp1")
    a.inc(R12)
    a.jmp("dc_l_sp")

    a.label("dc_l_chk")
    a.test_rr(RAX, RAX)
    a.jz("dc_out")
    a.cmp_ri(RAX, 10)
    a.je("dc_l_nl")
    a.cmp_ri(RAX, 0x23)                   # '#' comment line -> skip fast to EOL
    a.jne("dc_l_key")
    a.label("dc_l_skip_eol")
    a.inc(R12)
    a.load8(RAX, R12)
    a.test_rr(RAX, RAX)
    a.jz("dc_out")
    a.cmp_ri(RAX, 10)
    a.jne("dc_l_skip_eol")
    a.label("dc_l_nl")
    a.inc(R12)
    a.load64(RAX, R15, F_LINE)
    a.inc(RAX)
    a.store64(R15, RAX, F_LINE)
    a.jmp("dc_lines")

    # Parse key [R14 .. R12)
    a.label("dc_l_key")
    a.mov_rr(R14, R12)                    # R14 = key start
    a.store64(R15, R14, F_KEY)
    a.label("dc_l_ke")
    a.inc(R12)
    a.load8(RAX, R12)
    a.cmp_ri(RAX, 0x20)
    a.je("dc_l_kend")
    a.cmp_ri(RAX, 9)
    a.je("dc_l_kend")
    a.cmp_ri(RAX, 10)
    a.je("dc_l_miss_nl")
    a.test_rr(RAX, RAX)
    a.jz("dc_l_miss_eof")
    a.jmp("dc_l_ke")

    a.label("dc_l_kend")
    a.store8_ri(R12, 0)                   # NUL-terminate key
    a.inc(R12)
    # Skip spaces/tabs before arg
    a.label("dc_l_as")
    a.load8(RAX, R12)
    a.cmp_ri(RAX, 0x20)
    a.je("dc_l_as1")
    a.cmp_ri(RAX, 9)
    a.jne("dc_l_achk")
    a.label("dc_l_as1")
    a.inc(R12)
    a.jmp("dc_l_as")

    a.label("dc_l_achk")
    a.test_rr(RAX, RAX)
    a.jz("dc_l_miss_eof")
    a.cmp_ri(RAX, 10)
    a.je("dc_l_miss_nl")
    a.cmp_ri(RAX, 0x23)
    a.je("dc_l_miss_cmt")

    # Parse arg start R10 .. end (stop at '#', '\n', or '\0'), advance R12 to next line
    a.mov_rr(R10, R12)                    # R10 = arg start
    a.store64(R15, R10, F_ARG)
    a.label("dc_l_ae")
    a.load8(RAX, R12)
    a.test_rr(RAX, RAX)
    a.jz("dc_l_ae_eof")
    a.cmp_ri(RAX, 10)
    a.je("dc_l_ae_nl")
    a.cmp_ri(RAX, 0x23)
    a.je("dc_l_ae_cmt")
    a.inc(R12)
    a.jmp("dc_l_ae")

    a.label("dc_l_ae_cmt")
    a.mov_rr(R11, R12)                    # arg end before '#'
    # Advance R12 to EOL
    a.label("dc_l_ae_sk")
    a.inc(R12)
    a.load8(RAX, R12)
    a.test_rr(RAX, RAX)
    a.jz("dc_l_ae_tr")
    a.cmp_ri(RAX, 10)
    a.jne("dc_l_ae_sk")
    a.inc(R12)
    a.jmp("dc_l_ae_tr")

    a.label("dc_l_ae_nl")
    a.mov_rr(R11, R12)
    a.inc(R12)
    a.jmp("dc_l_ae_tr")

    a.label("dc_l_ae_eof")
    a.mov_rr(R11, R12)

    # Trim trailing spaces/tabs from arg [R10 .. R11) and NUL-terminate at R11
    a.label("dc_l_ae_tr")
    a.cmp_rr(R11, R10)
    a.jle("dc_l_ae_tz")
    a.load8(RAX, R11, -1)
    a.cmp_ri(RAX, 0x20)
    a.je("dc_l_ae_tb")
    a.cmp_ri(RAX, 9)
    a.jne("dc_l_ae_tz")
    a.label("dc_l_ae_tb")
    a.dec(R11)
    a.jmp("dc_l_ae_tr")
    a.label("dc_l_ae_tz")
    a.store8_ri(R11, 0)
    a.store64(R15, R12, F_CUR)

    # ---- Dispatch parsed (key=R14, arg=R10) ----
    # Fast path: '.' or '*' extensions (majority of database lines!)
    a.load8(RAX, R14)
    a.cmp_ri(RAX, 0x2E)                   # '.'
    a.je("dc_fast_dot")
    a.cmp_ri(RAX, 0x2A)                   # '*'
    a.je("dc_fast_star")

    # Check TERM / COLORTERM
    a.mov_rr(RDI, R14)
    a.lea_rip(RSI, "kw_term")
    emit_inline_strcase(a, "st_t", "dc_is_term", "dc_chk_ct")

    a.label("dc_is_term")
    a.load64(RAX, R15, F_STATE)
    a.cmp_ri(RAX, 2)
    a.je("dc_next_line")
    a.load64(RSI, R15, F_ARG)
    a.load64(RDI, R15, F_TERM)
    a.call("dc_fn")
    a.test_rr(RAX, RAX)
    a.jz("dc_t_no")
    a.mov_ri(RAX, 2)
    a.store64(R15, RAX, F_STATE)
    a.jmp("dc_next_line_reload")
    a.label("dc_t_no")
    a.xor32(RAX)
    a.store64(R15, RAX, F_STATE)
    a.jmp("dc_next_line_reload")

    a.label("dc_chk_ct")
    a.mov_rr(RDI, R14)
    a.lea_rip(RSI, "kw_cterm")
    emit_inline_strcase(a, "st_c", "dc_is_cterm", "dc_other_kw")

    a.label("dc_is_cterm")
    a.load64(RAX, R15, F_STATE)
    a.cmp_ri(RAX, 2)
    a.je("dc_next_line")
    a.load64(RSI, R15, F_ARG)
    a.load64(RDI, R15, F_CTERM)
    a.call("dc_fn")
    a.test_rr(RAX, RAX)
    a.jz("dc_c_no")
    a.mov_ri(RAX, 2)
    a.store64(R15, RAX, F_STATE)
    a.jmp("dc_next_line_reload")
    a.label("dc_c_no")
    a.xor32(RAX)
    a.store64(R15, RAX, F_STATE)
    a.jmp("dc_next_line_reload")

    # Fast paths for '.' and '*' entries
    a.label("dc_fast_dot")
    a.load64(RAX, R15, F_STATE)
    a.cmp_ri(RAX, 2)
    a.jne("dc_fd_st")
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_STATE)
    a.label("dc_fd_st")
    a.test_rr(RAX, RAX)
    a.jz("dc_next_line")
    a.mov_ri32(RAX, 0x2A)                 # prefix '*'
    a.store64(R15, RAX, F_EPFX)
    a.jmp("dc_emit_entry")                # key=R14, arg=R10

    a.label("dc_fast_star")
    a.load64(RAX, R15, F_STATE)
    a.cmp_ri(RAX, 2)
    a.jne("dc_fs_st")
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_STATE)
    a.label("dc_fs_st")
    a.test_rr(RAX, RAX)
    a.jz("dc_next_line")
    a.xor32(RAX)
    a.store64(R15, RAX, F_EPFX)
    a.jmp("dc_emit_entry")

    # Other keywords: transition state 2 -> 1, skip if 0
    a.label("dc_other_kw")
    a.load64(RAX, R15, F_STATE)
    a.cmp_ri(RAX, 2)
    a.jne("dc_ok_st")
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_STATE)
    a.label("dc_ok_st")
    a.test_rr(RAX, RAX)
    a.jz("dc_next_line")

    # Ignored slackware keywords: OPTIONS, COLOR, EIGHTBIT
    a.mov_rr(RDI, R14)
    a.lea_rip(RSI, "kw_opt")
    emit_inline_strcase(a, "st_o", "dc_next_line", "dc_ign2")
    a.label("dc_ign2")
    a.mov_rr(RDI, R14)
    a.lea_rip(RSI, "kw_color")
    emit_inline_strcase(a, "st_co", "dc_next_line", "dc_ign3")
    a.label("dc_ign3")
    a.mov_rr(RDI, R14)
    a.lea_rip(RSI, "kw_eight")
    emit_inline_strcase(a, "st_e", "dc_next_line", "dc_slack_scan")

    # Linear scan over SLACK table inline (lscodes is fixed 3-byte stride!)
    a.label("dc_slack_scan")
    a.lea_rip(RBX, "slack")
    a.lea_rip(RDX, "lscodes")
    a.label("dc_sl_loop")
    a.load8(RAX, RBX)
    a.test_rr(RAX, RAX)
    a.jz("dc_unk_kw")
    a.mov_rr(RSI, RBX)
    a.mov_rr(RDI, R14)
    emit_inline_strcase(a, "st_sl", "dc_sl_hit", "dc_sl_next")
    a.label("dc_sl_next")
    # Advance RBX past NUL, RDX += 3
    a.label("dc_sl_adv")
    a.load8(RAX, RBX)
    a.inc(RBX)
    a.test_rr(RAX, RAX)
    a.jnz("dc_sl_adv")
    a.add_ri(RDX, 3)
    a.jmp("dc_sl_loop")

    a.label("dc_sl_hit")
    a.mov_rr(R14, RDX)                    # item = 2-char ls code
    a.xor32(RAX)
    a.store64(R15, RAX, F_EPFX)
    # Fall through to dc_emit_entry

    # Inline entry formatter: R14 = item cstr, R10 = arg cstr, F_EPFX = prefix char or 0.
    a.label("dc_emit_entry")
    a.load64(RDI, R15, F_OUTP)
    a.load64(R9, R15, F_PRINTLS)
    a.test_rr(R9, R9)
    a.jz("dc_ee_item")
    # --print-ls-colors prefix: "\x1b[" + arg + "m"
    a.store8_ri(RDI, 0x1B, 0)
    a.store8_ri(RDI, 0x5B, 1)
    a.add_ri(RDI, 2)
    a.mov_rr(RSI, R10)
    emit_inline_app(a, "app_ls1")
    a.store8_ri(RDI, 0x6D)                # 'm'
    a.inc(RDI)

    a.label("dc_ee_item")
    a.load64(RAX, R15, F_EPFX)
    a.test_rr(RAX, RAX)
    a.jz("dc_ee_item2")
    a.store8_r(RDI, RAX)
    a.inc(RDI)
    a.label("dc_ee_item2")
    a.mov_rr(RSI, R14)
    emit_inline_app(a, "app_it")
    a.test_rr(R9, R9)
    a.jz("dc_ee_eq")
    a.store8_ri(RDI, 9)                   # '\t'
    a.jmp("dc_ee_arg")
    a.label("dc_ee_eq")
    a.store8_ri(RDI, 0x3D)                # '='
    a.label("dc_ee_arg")
    a.inc(RDI)
    a.mov_rr(RSI, R10)
    emit_inline_app(a, "app_ag")
    a.test_rr(R9, R9)
    a.jz("dc_ee_col")
    a.store8_ri(RDI, 0x1B, 0)
    a.store8_ri(RDI, 0x5B, 1)
    a.store8_ri(RDI, 0x30, 2)
    a.store8_ri(RDI, 0x6D, 3)
    a.store8_ri(RDI, 0x0A, 4)
    a.add_ri(RDI, 5)
    a.jmp("dc_ee_done")
    a.label("dc_ee_col")
    a.store8_ri(RDI, 0x3A)                # ':'
    a.inc(RDI)
    a.label("dc_ee_done")
    a.store64(R15, RDI, F_OUTP)
    a.jmp("dc_next_line")

    # Error handlers during line parse
    a.label("dc_unk_kw")
    a.load64(RAX, R15, F_STATE)
    a.cmp_ri(RAX, 1)
    a.je("dc_unk_rep")
    a.cmp_ri(RAX, 2)
    a.jne("dc_next_line")
    a.label("dc_unk_rep")
    a.call("dc_diag_prefix")
    a.lea_rip(RSI, "err_unrec")
    a.call("rt_eputs")
    a.load64(RSI, R15, F_KEY)
    a.call("rt_eputs")
    a.lea_rip(RSI, "nlz")
    a.call("rt_eputs")
    a.xor32(RAX)
    a.store64(R15, RAX, F_OK)
    a.jmp("dc_next_line_reload")

    a.label("dc_l_miss_cmt")
    a.label("dc_l_mc_sk")
    a.inc(R12)
    a.load8(RAX, R12)
    a.test_rr(RAX, RAX)
    a.jz("dc_l_miss_eof")
    a.cmp_ri(RAX, 10)
    a.jne("dc_l_mc_sk")
    a.label("dc_l_miss_nl")
    a.inc(R12)
    a.label("dc_l_miss_eof")
    a.store64(R15, R12, F_CUR)
    a.call("dc_diag_prefix")
    a.lea_rip(RSI, "err_miss_a")
    a.call("rt_eputs")
    a.xor32(RAX)
    a.store64(R15, RAX, F_OK)

    a.label("dc_next_line_reload")
    a.load64(R12, R15, F_CUR)
    a.load64(R13, R15, F_INEND)
    a.label("dc_next_line")
    a.load64(RAX, R15, F_LINE)
    a.inc(RAX)
    a.store64(R15, RAX, F_LINE)
    a.jmp("dc_lines")

    # ---- Finalize output and write in ONE syscall ----
    a.label("dc_out")
    a.load64(RAX, R15, F_OK)
    a.test_rr(RAX, RAX)
    a.jz("dc_bad_exit")
    a.load64(RDI, R15, F_OUTP)
    a.load64(RAX, R15, F_PRINTLS)
    a.test_rr(RAX, RAX)
    a.jnz("dc_do_write")
    a.load64(RAX, R15, F_SYN)
    a.cmp_ri(RAX, 2)
    a.je("dc_suf_c")
    a.lea_rip(RSI, "suf_b")
    a.jmp("dc_suf_cp")
    a.label("dc_suf_c")
    a.lea_rip(RSI, "suf_c")
    a.label("dc_suf_cp")
    a.load8(RAX, RSI)
    a.test_rr(RAX, RAX)
    a.jz("dc_do_write")
    a.store8_r(RDI, RAX)
    a.inc(RSI)
    a.inc(RDI)
    a.jmp("dc_suf_cp")

    a.label("dc_do_write")
    a.load64(RSI, R15, F_OUT)
    a.mov_rr(RDX, RDI)
    a.sub_rr(RDX, RSI)
    emit_inline_write_all(a, g, "wo")
    g.exit_(0)

    a.label("dc_bad_exit")
    g.exit_(1)

    a.label("dc_openfail")
    a.call("rt_err_prog")
    a.load64(RSI, R15, F_FNAME)
    a.call("rt_eputs")
    a.lea_rip(RSI, "nlz")
    a.call("rt_eputs")
    g.exit_(1)

    g.emit_runtime()
    g.finish_em(
        "Print shell commands that set LS_COLORS from FILE or the built-in database."
    )


def emit_inline_lz_unpack(a, tag: str) -> None:
    """Unpack ASCII-LZ77 stream at [rip+dcz] into RDI (zero vcalls). Clobbers RAX, RCX, RDX, RSI, RDI."""
    a.lea_rip(RSI, "dcz")
    a.label(f"{tag}_l")
    a.load8(RAX, RSI)
    a.inc(RSI)
    a.test_rr(RAX, RAX)
    a.jz(f"{tag}_d")
    a.cmp_ri(RAX, 0x80)
    a.jae(f"{tag}_m")
    a.store8_r(RDI, RAX)
    a.inc(RDI)
    a.jmp(f"{tag}_l")

    a.label(f"{tag}_m")
    a.cmp_ri(RAX, 0xFF)
    a.je(f"{tag}_long")
    # 2-byte match: len = ((eax >> 3) & 15) + 3, dist = (((eax & 7) << 8) | [rsi++]) + 1
    a.mov32_rr(RCX, RAX)
    a.shr32_ri(RCX, 3)
    a.and32_ri(RCX, 15)
    a.add32_ri(RCX, 3)
    a.and32_ri(RAX, 7)
    a.shl32_ri(RAX, 8)
    a.load8(RDX, RSI)
    a.inc(RSI)
    a.or32_rr(RAX, RDX)
    a.inc(RAX)
    a.jmp(f"{tag}_cp")

    a.label(f"{tag}_long")
    a.load8(RCX, RSI, 0)
    a.add32_ri(RCX, 3)
    a.load8(RAX, RSI, 1)
    a.load8(RDX, RSI, 2)
    a.shl32_ri(RDX, 8)
    a.or32_rr(RAX, RDX)
    a.add_ri(RSI, 3)

    a.label(f"{tag}_cp")
    a.mov_rr(RDX, RDI)
    a.sub_rr(RDX, RAX)
    a.label(f"{tag}_cpl")
    a.load8(RAX, RDX)
    a.store8_r(RDI, RAX)
    a.inc(RDX)
    a.inc(RDI)
    a.dec(RCX)
    a.jnz(f"{tag}_cpl")
    a.jmp(f"{tag}_l")
    a.label(f"{tag}_d")


def emit_subs(g: EM) -> None:
    a = g.a

    a.label("dc_quote_err")
    a.push(RSI)
    a.lea_rip(RSI, "sq")
    a.call("rt_eputs")
    a.pop(RSI)
    a.call("rt_eputs")
    a.lea_rip(RSI, "sq")
    a.call("rt_eputs")
    a.ret()

    # rdi argument is a prefix of rsi option name -> rax 1
    a.label("dc_prefix")
    a.label("dc_pf_l")
    a.load8(RAX, RDI)
    a.test_rr(RAX, RAX)
    a.jz("dc_pf_yes")
    a.load8(RCX, RSI)
    a.cmp_rr(RAX, RCX)
    a.jne("dc_pf_no")
    a.inc(RDI)
    a.inc(RSI)
    a.jmp("dc_pf_l")
    a.label("dc_pf_yes")
    a.mov_ri(RAX, 1)
    a.ret()
    a.label("dc_pf_no")
    a.xor32(RAX)
    a.ret()

    # fnmatch rsi=pattern rdi=string -> rax 1 match. Supports * ? [abc] [a-z]
    a.label("dc_fn")
    a.label("dc_fn_l")
    a.load8(RAX, RSI)
    a.test_rr(RAX, RAX)
    a.jnz("dc_fn_p")
    a.load8(RCX, RDI)
    a.xor32(RAX)
    a.test_rr(RCX, RCX)
    a.jnz("dc_fn_ret")
    a.mov_ri(RAX, 1)
    a.label("dc_fn_ret")
    a.ret()
    a.label("dc_fn_p")
    a.cmp_ri(RAX, 0x2A)
    a.jne("dc_fn_q")
    a.inc(RSI)
    a.label("dc_fn_star")
    a.push(RSI)
    a.push(RDI)
    a.push(R8)
    a.push(R9)
    a.call("dc_fn")
    a.pop(R9)
    a.pop(R8)
    a.pop(RDI)
    a.pop(RSI)
    a.test_rr(RAX, RAX)
    a.jnz("dc_fn_yes")
    a.load8(RCX, RDI)
    a.test_rr(RCX, RCX)
    a.jz("dc_fn_no")
    a.inc(RDI)
    a.jmp("dc_fn_star")
    a.label("dc_fn_q")
    a.load8(RCX, RDI)
    a.test_rr(RCX, RCX)
    a.jz("dc_fn_no")
    a.cmp_ri(RAX, 0x3F)
    a.je("dc_fn_adv")
    a.cmp_ri(RAX, 0x5B)
    a.jne("dc_fn_lit")
    # character class
    a.inc(RSI)
    a.xor32(R8)  # matched
    a.xor32(R9)  # have prev
    a.label("dc_fn_cl")
    a.load8(RAX, RSI)
    a.test_rr(RAX, RAX)
    a.jz("dc_fn_no")
    a.cmp_ri(RAX, 0x5D)
    a.jne("dc_fn_cr")
    a.test_rr(R9, R9)
    a.jz("dc_fn_no")
    a.inc(RSI)
    a.test_rr(R8, R8)
    a.jz("dc_fn_no")
    a.inc(RDI)
    a.jmp("dc_fn_l")
    a.label("dc_fn_cr")
    a.cmp_ri(RAX, 0x2D)
    a.jne("dc_fn_ch")
    a.load8(RDX, RSI, 1)
    a.cmp_ri(RDX, 0x5D)
    a.je("dc_fn_ch")
    a.test_rr(RDX, RDX)
    a.jz("dc_fn_ch")
    a.test_rr(R9, R9)
    a.jz("dc_fn_ch")
    a.cmp_rr(RCX, R9)
    a.jb("dc_fn_nr")
    a.cmp_rr(RCX, RDX)
    a.ja("dc_fn_nr")
    a.mov_ri(R8, 1)
    a.label("dc_fn_nr")
    a.add_ri(RSI, 2)
    a.mov_rr(R9, RDX)
    a.jmp("dc_fn_cl")
    a.label("dc_fn_ch")
    a.cmp_rr(RCX, RAX)
    a.jne("dc_fn_nh")
    a.mov_ri(R8, 1)
    a.label("dc_fn_nh")
    a.mov_rr(R9, RAX)
    a.inc(RSI)
    a.jmp("dc_fn_cl")
    a.label("dc_fn_lit")
    a.cmp_rr(RAX, RCX)
    a.jne("dc_fn_no")
    a.label("dc_fn_adv")
    a.inc(RSI)
    a.inc(RDI)
    a.jmp("dc_fn_l")
    a.label("dc_fn_yes")
    a.mov_ri(RAX, 1)
    a.ret()
    a.label("dc_fn_no")
    a.xor32(RAX)
    a.ret()

    a.label("dc_diag_prefix")
    a.call("rt_err_prog")
    a.load64(RSI, R15, F_FNAME)
    a.test_rr(RSI, RSI)
    a.jnz("dc_dp_name")
    a.lea_rip(RSI, "dash")
    a.label("dc_dp_name")
    a.call("rt_eputs")
    a.lea_rip(RSI, "colon")
    a.call("rt_eputs")
    a.load64(RAX, R15, F_LINE)
    a.call("dc_put_u")
    a.ret()

    a.label("dc_put_u")
    a.lea_base_disp(RDI, R15, 0x25100)
    a.add_ri(RDI, 24)
    a.store8_ri(RDI, 0)
    a.mov_ri(RCX, 10)
    a.test_rr(RAX, RAX)
    a.jnz("dc_pu_l")
    a.dec(RDI)
    a.store8_ri(RDI, 0x30)
    a.jmp("dc_pu_d")
    a.label("dc_pu_l")
    a.xor32(RDX)
    a.div(RCX)
    a.add_ri(RDX, 0x30)
    a.dec(RDI)
    a.store8_r(RDI, RDX)
    a.test_rr(RAX, RAX)
    a.jnz("dc_pu_l")
    a.label("dc_pu_d")
    a.mov_rr(RSI, RDI)
    a.call("rt_eputs")
    a.ret()


if __name__ == "__main__":
    emit()
    print("generated dircolors", len(load_database()))
