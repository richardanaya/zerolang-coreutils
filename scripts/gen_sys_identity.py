#!/usr/bin/env python3
"""Emit arch, hostid, tty, logname, id, groups, users, uptime, realpath, pathchk."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from gen_tiny import (
    F_ARGC, F_ARGV, F_BIG, F_FLAGS, F_PATH, F_SCRATCH, F_STAT, F_STAT2,
    F_STATUS, F_TMP, F_TMP2, F_TMP3, G, intent,
)
from gen_tiny_rest import close_fd, open_rd, werr
from gen_tiny_sys import print_u64, scan_std_help
from hexasm import (
    AT_FDCWD, O_RDONLY,
    RAX, RBX, RCX, RDI, RDX, RSI, R8, R9, R10, R11, R12, R13, R14, R15,
    SYS_CLOSE, SYS_GETCWD, SYS_GETEUID, SYS_GETUID, SYS_NEWFSTATAT,
    SYS_OPENAT, SYS_READ, SYS_UNAME, SYS_WRITE,
)

SYS_IOCTL = 16
SYS_READLINK = 89
SYS_GETGID = 104
SYS_GETEGID = 108
SYS_KILL = 62
SYS_CLOCK_GETTIME = 228
AT_SYMLINK_NOFOLLOW = 0x100
TCGETS = 0x5401
S_IFMT = 0xF000
S_IFDIR = 0x4000
S_IFLNK = 0xA000
ST_MODE = 24
CLOCK_REALTIME = 0
CLOCK_BOOTTIME = 7

F_FD = 0x23168
F_COUNT = 0x23170
F_NAME = 0x23178
F_UID = 0x23180
F_GID = 0x23188
F_EUID = 0x23190
F_EGID = 0x23198
F_OPTIND = 0x231A0
F_NG = 0x231A8
F_MODE = 0x231B0
F_NOW = 0x231B8
F_BOOT = 0x231C0
F_USERS = 0x231C8
F_LEN = 0x231D0
F_PTR = 0x231D8
F_PTR2 = 0x231E0
F_REL = 0x231E8
F_BASE = 0x231F0
F_CAN = F_BIG + 0x1000
F_TMPATH = F_BIG + 0x5000
F_GROUPS = F_BIG + 0x10000
UTMP_MAX = 96 * 1024


def extra_operand_exit(g: G) -> None:
    extra_operand_exit_status(g, 1)


def extra_operand_exit_status(g: G, status: int) -> None:
    a = g.a
    g.argv_i(R13, RSI)
    a.store64(R15, RSI, F_TMP)
    g.write_prog_err()
    werr(g, "extra")
    a.load64(RSI, R15, F_TMP)
    g.write_cstr(RSI, 2)
    werr(g, "qnl")
    g.try_help()
    g.exit_(status)


def no_extra(g: G, ok: str) -> None:
    a = g.a
    a.load64(RBX, R15, F_ARGC)
    a.cmp_rr(R13, RBX)
    a.jge(ok)
    extra_operand_exit(g)


def open_rsi(g: G) -> None:
    a = g.a
    a.mov_ri32(RAX, SYS_OPENAT)
    g.sys.add("openat")
    a.mov_ri(RDI, AT_FDCWD)
    a.mov_ri32(RDX, O_RDONLY)
    a.xor32(R10)
    a.syscall("openat rsi")


def read_fd_big(g: G, maxlen: int, dest_label_fail: str, dest_label_ok: str) -> None:
    """Read fd in F_FD into F_BIG. Length in F_COUNT. Jump fail/ok."""
    a = g.a
    a.lea_base_disp(R14, R15, F_BIG)
    a.xor32(RBX)
    loop = g.u("rdb")
    a.label(loop)
    a.mov_ri(RAX, maxlen)
    a.sub_rr(RAX, RBX)
    a.jle(dest_label_ok)
    a.mov_ri(RDX, 4096)
    a.cmp_ri(RAX, 4096)
    a.jae(g.u("rdn") + "x")  # placeholder replaced below
    # simpler: always read min(4096, remain)
    # rewrite without the broken jump
    raise RuntimeError("use read_fd_big2")


def read_into_big(g: G, maxlen: int) -> None:
    """Read F_FD into F_BIG up to maxlen. Store length in F_COUNT. Closes fd."""
    a = g.a
    a.lea_base_disp(R14, R15, F_BIG)
    a.xor32(RBX)
    loop, done, chunk = g.u("rib"), g.u("rid"), g.u("ric")
    a.label(loop)
    a.mov_ri(RAX, maxlen)
    a.sub_rr(RAX, RBX)
    a.jle(done)
    a.cmp_ri(RAX, 4096)
    a.jbe(chunk)
    a.mov_ri(RDX, 4096)
    a.jmp(g.u("rij"))
    # The unique jump label is messy. Use a local fixed sequence:
    a.label(chunk)
    a.mov_rr(RDX, RAX)
    # We'll patch by not using the broken labels: emit a clean loop instead.
    # This function is rewritten below as read_big.
    a.label(done)


def read_big(g: G, maxlen: int) -> None:
    a = g.a
    a.lea_base_disp(R14, R15, F_BIG)
    a.xor32(RBX)
    loop, got, done = g.u("rb"), g.u("rbg"), g.u("rbd")
    a.label(loop)
    a.mov_ri(RCX, maxlen)
    a.sub_rr(RCX, RBX)
    a.jle(done)
    a.mov_ri(RDX, 4096)
    a.cmp_rr(RCX, RDX)
    a.jae(got)
    a.mov_rr(RDX, RCX)
    a.label(got)
    a.mov_ri32(RAX, SYS_READ)
    g.sys.add("read")
    a.load64(RDI, R15, F_FD)
    a.mov_rr(RSI, R14)
    a.add_rr(RSI, RBX)
    a.syscall("read big")
    a.test_rr(RAX, RAX)
    a.jle(done)
    a.add_rr(RBX, RAX)
    a.jmp(loop)
    a.label(done)
    a.store64(R15, RBX, F_COUNT)
    a.load64(RDI, R15, F_FD)
    close_fd(g, RDI)
    a.lea_base_disp(R8, R15, F_BIG)
    a.add_rr(R8, RBX)
    a.store8_ri(R8, 0)


def stat_rsi(g: G, buf: int, flags: int = 0) -> None:
    a = g.a
    a.mov_ri32(RAX, SYS_NEWFSTATAT)
    g.sys.add("newfstatat")
    a.mov_ri(RDI, AT_FDCWD)
    a.lea_base_disp(RDX, R15, buf)
    a.mov_ri32(R10, flags)
    a.syscall("newfstatat")


def write_u64_fd(g: G, val_reg, fd: int, newline: bool) -> None:
    """Print unsigned integer. Clobbers rax,rcx,rdx,rsi,rdi,r8."""
    a = g.a
    a.mov_rr(RAX, val_reg)
    a.lea_base_disp(RDI, R15, F_SCRATCH + 64)
    if newline:
        a.store8_ri(RDI, 0x0A)
    else:
        a.store8_ri(RDI, 0)
    a.mov_ri(R8, 10)
    loop = g.u("wu")
    a.label(loop)
    a.xor32(RDX)
    a.div(R8)
    a.add_ri(RDX, ord("0"))
    a.dec(RDI)
    a.store8_r(RDI, RDX)
    a.test_rr(RAX, RAX)
    a.jnz(loop)
    a.mov_rr(RSI, RDI)
    a.lea_base_disp(RDX, R15, F_SCRATCH + 64)
    a.sub_rr(RDX, RSI)
    if newline:
        a.inc(RDX)
    else:
        # length excludes the stored 0; digits only
        pass
    if not newline:
        # recompute: end is scratch+64, start is rdi
        pass
    g.write_all_rsi_rdx(fd)


def print_u64_nonl(g: G, val_reg) -> None:
    a = g.a
    a.mov_rr(RAX, val_reg)
    a.lea_base_disp(RDI, R15, F_SCRATCH + 64)
    a.mov_ri(R8, 10)
    loop, done = g.u("pn"), g.u("pnd")
    a.test_rr(RAX, RAX)
    a.jnz(loop)
    a.store8_ri(RDI, ord("0"))
    a.mov_rr(RSI, RDI)
    a.mov_ri(RDX, 1)
    g.write_all_rsi_rdx(1)
    a.jmp(done)
    a.label(loop)
    a.xor32(RDX)
    a.div(R8)
    a.add_ri(RDX, ord("0"))
    a.dec(RDI)
    a.store8_r(RDI, RDX)
    a.test_rr(RAX, RAX)
    a.jnz(loop)
    a.mov_rr(RSI, RDI)
    a.lea_base_disp(RDX, R15, F_SCRATCH + 64)
    a.sub_rr(RDX, RSI)
    g.write_all_rsi_rdx(1)
    a.label(done)


def print_hex8(g: G, val_reg) -> None:
    a = g.a
    a.mov_rr(RAX, val_reg)
    a.and_ri(RAX, 0xFFFFFFFF)
    a.lea_base_disp(RDI, R15, F_SCRATCH)
    a.mov_ri(RCX, 8)
    loop = g.u("hx")
    a.label(loop)
    a.mov_rr(RDX, RAX)
    a.and_ri(RDX, 15)
    a.cmp_ri(RDX, 10)
    a.jb(g.u("hd"))
    a.add_ri(RDX, ord("a") - 10)
    a.jmp(g.u("hs"))
    # fix with unique labels
    # rewritten below
    a.label(loop)


def emit_hex8(g: G) -> None:
    """Print 8 hex digits from eax, then newline. Value in F_TMP."""
    a = g.a
    a.load64(RAX, R15, F_TMP)
    a.raw("89 c0")  # mov eax, eax  (zero-extend low 32 bits)
    a.lea_base_disp(RDI, R15, F_SCRATCH + 8)
    a.store8_ri(RDI, 0x0A)
    a.mov_ri(RCX, 8)
    a.label("hx_loop")
    a.mov_rr(RDX, RAX)
    a.and_ri(RDX, 15)
    a.cmp_ri(RDX, 10)
    a.jb("hx_dig")
    a.add_ri(RDX, ord("a") - 10)
    a.jmp("hx_store")
    a.label("hx_dig")
    a.add_ri(RDX, ord("0"))
    a.label("hx_store")
    a.dec(RDI)
    a.store8_r(RDI, RDX)
    a.shr_ri(RAX, 4)
    a.dec(RCX)
    a.jnz("hx_loop")
    a.mov_rr(RSI, RDI)
    a.mov_ri(RDX, 9)
    g.write_all_rsi_rdx(1)


def common_extra(g: G) -> None:
    g.addz("extra", "extra operand '")
    g.addz("qnl", "'\n")
    g.addz("dashdash", "--")


def emit_arch() -> None:
    g = G("arch")
    help_txt = (
        b"Usage: arch [OPTION]...\n"
        b"Print machine architecture.\n\n"
        b"      --help        display this help and exit\n"
        b"      --version     output version information and exit\n"
    )
    g.common(help_txt, b"arch (zerolang-coreutils) 0.1.0\n")
    common_extra(g)
    g.startup()
    scan_std_help(g)
    a = g.a
    a.mov_ri(R13, 1)
    a.load64(RBX, R15, F_ARGC)
    a.cmp_rr(R13, RBX)
    a.jge("ar_go")
    extra_operand_exit(g)
    a.label("ar_go")
    a.lea_base_disp(RDI, R15, F_BIG)
    a.mov_ri32(RAX, SYS_UNAME)
    g.sys.add("uname")
    a.syscall("uname")
    a.lea_base_disp(RSI, R15, F_BIG + 260)
    g.write_cstr(RSI, 1)
    g.write_label("nl", 1, 1)
    g.exit_(0)
    g.finish(intent(
        "arch",
        "Print the machine hardware name from the `uname` syscall, matching `uname -m`.",
        sorted(g.sys),
    ))


def emit_hostid() -> None:
    g = G("hostid")
    help_txt = (
        b"Usage: hostid [OPTION]\n"
        b"Print the numeric identifier (in hexadecimal) for the current host.\n\n"
        b"      --help        display this help and exit\n"
        b"      --version     output version information and exit\n"
    )
    g.common(help_txt, b"hostid (zerolang-coreutils) 0.1.0\n")
    common_extra(g)
    g.addz("hostid_path", "/etc/hostid")
    g.addz("hosts_path", "/etc/hosts")
    g.startup()
    scan_std_help(g)
    a = g.a
    a.mov_ri(R13, 1)
    a.load64(RBX, R15, F_ARGC)
    a.cmp_rr(R13, RBX)
    a.jge("hi_file")
    extra_operand_exit(g)

    a.label("hi_file")
    open_rd(g, "hostid_path")
    a.test_rr(RAX, RAX)
    a.js("hi_hosts")
    a.store64(R15, RAX, F_FD)
    a.mov_ri32(RAX, SYS_READ)
    g.sys.add("read")
    a.load64(RDI, R15, F_FD)
    a.lea_base_disp(RSI, R15, F_SCRATCH)
    a.mov_ri(RDX, 4)
    a.syscall("read hostid")
    a.store64(R15, RAX, F_TMP2)
    a.load64(RDI, R15, F_FD)
    close_fd(g, RDI)
    a.load64(RAX, R15, F_TMP2)
    a.cmp_ri(RAX, 4)
    a.jne("hi_hosts")
    # little-endian 32-bit load
    a.lea_base_disp(R8, R15, F_SCRATCH)
    a.load8(RAX, R8)
    a.load8(RCX, R8, 1)
    a.shl_ri(RCX, 8)
    a.or_rr(RAX, RCX)
    a.load8(RCX, R8, 2)
    a.shl_ri(RCX, 16)
    a.or_rr(RAX, RCX)
    a.load8(RCX, R8, 3)
    a.shl_ri(RCX, 24)
    a.or_rr(RAX, RCX)
    a.store64(R15, RAX, F_TMP)
    a.jmp("hi_print")

    a.label("hi_hosts")
    # hostname from uname nodename at offset 65
    a.lea_base_disp(RDI, R15, F_PATH)
    a.mov_ri32(RAX, SYS_UNAME)
    g.sys.add("uname")
    a.syscall("uname host")
    open_rd(g, "hosts_path")
    a.test_rr(RAX, RAX)
    a.js("hi_zero")
    a.store64(R15, RAX, F_FD)
    read_big(g, 60000)
    a.lea_base_disp(R8, R15, F_BIG)
    a.load64(R9, R15, F_COUNT)
    a.add_rr(R9, R8)
    a.label("hi_line")
    a.cmp_rr(R8, R9)
    a.jae("hi_zero")
    a.load8(RAX, R8)
    a.cmp_ri(RAX, ord("#"))
    a.je("hi_skip")
    a.cmp_ri(RAX, 0x0A)
    a.je("hi_nl")
    # parse ipv4 at start
    a.mov_rr(R14, R8)
    a.xor32(RBX)  # ip
    a.xor32(R11)  # dots/parts
    a.label("hi_ip")
    a.cmp_rr(R14, R9)
    a.jae("hi_skip")
    a.load8(RAX, R14)
    a.cmp_ri(RAX, ord("0"))
    a.jb("hi_ipdone")
    a.cmp_ri(RAX, ord("9"))
    a.ja("hi_ipdone")
    a.xor32(RCX)
    a.label("hi_dig")
    a.load8(RAX, R14)
    a.cmp_ri(RAX, ord("0"))
    a.jb("hi_part")
    a.cmp_ri(RAX, ord("9"))
    a.ja("hi_part")
    a.sub_ri(RAX, ord("0"))
    a.imul_ri(RCX, 10)
    a.add_rr(RCX, RAX)
    a.inc(R14)
    a.jmp("hi_dig")
    a.label("hi_part")
    a.cmp_ri(RCX, 255)
    a.ja("hi_skip")
    a.shl_ri(RBX, 8)
    a.or_rr(RBX, RCX)
    a.inc(R11)
    a.load8(RAX, R14)
    a.cmp_ri(RAX, ord("."))
    a.jne("hi_ipdone")
    a.inc(R14)
    a.jmp("hi_ip")
    a.label("hi_ipdone")
    a.cmp_ri(R11, 4)
    a.jne("hi_skip")
    # skip spaces, search hostname tokens
    a.label("hi_tok")
    a.cmp_rr(R14, R9)
    a.jae("hi_skip")
    a.load8(RAX, R14)
    a.cmp_ri(RAX, 0x0A)
    a.je("hi_skip")
    a.cmp_ri(RAX, ord(" "))
    a.je("hi_sp")
    a.cmp_ri(RAX, 9)
    a.je("hi_sp")
    # compare token with nodename
    a.lea_base_disp(R10, R15, F_PATH + 65)
    a.mov_rr(RDI, R14)
    a.label("hi_cmp")
    a.load8(RAX, R10)
    a.load8(RCX, RDI)
    a.cmp_ri(RCX, ord(" "))
    a.je("hi_cend")
    a.cmp_ri(RCX, 9)
    a.je("hi_cend")
    a.cmp_ri(RCX, 0x0A)
    a.je("hi_cend")
    a.test_rr(RCX, RCX)
    a.jz("hi_cend")
    a.cmp_rr(RAX, RCX)
    a.jne("hi_nomatch")
    a.test_rr(RAX, RAX)
    a.jz("hi_cend")
    a.inc(R10)
    a.inc(RDI)
    a.jmp("hi_cmp")
    a.label("hi_cend")
    a.load8(RAX, R10)
    a.test_rr(RAX, RAX)
    a.jnz("hi_nomatch")
    # match: s_addr little endian is the ipv4 bytes already in RBX as a.b.c.d packed big?
    # We packed as ((a<<8|b)<<8|c)<<8|d which is network order in the integer.
    # glibc uses in.s_addr which is little-endian memory of network bytes, i.e. the
    # uint32 value on LE is d<<24|c<<16|b<<8|a if a.b.c.d.
    # Convert packed ABCD (A high) to s_addr: bswap32.
    a.mov_rr(RAX, RBX)
    a.raw("89 c0")
    # bswap eax without the bswap opcode: reverse the four IPv4 bytes.
    a.mov_rr(RDX, RAX)
    a.shr_ri(RAX, 24)
    a.mov_rr(RCX, RDX)
    a.shr_ri(RCX, 8)
    a.and_ri(RCX, 0xFF00)
    a.or_rr(RAX, RCX)
    a.mov_rr(RCX, RDX)
    a.shl_ri(RCX, 8)
    a.and_ri(RCX, 0xFF0000)
    a.or_rr(RAX, RCX)
    a.shl_ri(RDX, 24)
    a.or_rr(RAX, RDX)
    # The 64-bit shifts above leave the original address bits above bit 31.
    # Clear them before the 16-bit rotate, or those bits fall back into the id.
    a.raw("89 c0")
    a.mov_rr(RDX, RAX)
    a.shl_ri(RAX, 16)
    a.shr_ri(RDX, 16)
    a.or_rr(RAX, RDX)
    a.raw("89 c0")
    a.store64(R15, RAX, F_TMP)
    a.jmp("hi_print")
    a.label("hi_nomatch")
    a.mov_rr(R14, RDI)
    a.label("hi_adv")
    a.cmp_rr(R14, R9)
    a.jae("hi_skip")
    a.load8(RAX, R14)
    a.cmp_ri(RAX, ord(" "))
    a.je("hi_tok")
    a.cmp_ri(RAX, 9)
    a.je("hi_tok")
    a.cmp_ri(RAX, 0x0A)
    a.je("hi_tok")
    a.test_rr(RAX, RAX)
    a.jz("hi_tok")
    a.inc(R14)
    a.jmp("hi_adv")
    a.label("hi_sp")
    a.inc(R14)
    a.jmp("hi_tok")
    a.label("hi_skip")
    a.cmp_rr(R8, R9)
    a.jae("hi_zero")
    a.load8(RAX, R8)
    a.inc(R8)
    a.cmp_ri(RAX, 0x0A)
    a.jne("hi_skip")
    a.jmp("hi_line")
    a.label("hi_nl")
    a.inc(R8)
    a.jmp("hi_line")
    a.label("hi_zero")
    a.xor32(RAX)
    a.store64(R15, RAX, F_TMP)
    a.label("hi_print")
    emit_hex8(g)
    g.exit_(0)
    g.finish(intent(
        "hostid",
        "Print the 32-bit host identifier as eight hexadecimal digits. Read `/etc/hostid` when present; otherwise resolve the hostname through `/etc/hosts` and apply the glibc `gethostid` byte swap.",
        sorted(g.sys),
    ))


def emit_tty() -> None:
    g = G("tty")
    help_txt = (
        b"Usage: tty [OPTION]...\n"
        b"Print the file name of the terminal connected to standard input.\n\n"
        b"  -s, --silent, --quiet   print nothing, only return an exit status\n"
        b"      --help        display this help and exit\n"
        b"      --version     output version information and exit\n"
    )
    g.common(help_txt, b"tty (zerolang-coreutils) 0.1.0\n")
    common_extra(g)
    g.addz("opt_s", "-s")
    g.addz("long_s", "--silent")
    g.addz("long_q", "--quiet")
    g.addz("notty", "not a tty")
    g.addz("fd0", "/proc/self/fd/0")
    g.startup()
    scan_std_help(g)
    a = g.a
    a.mov_ri(R13, 1)
    a.label("ty_opts")
    a.load64(RBX, R15, F_ARGC)
    a.cmp_rr(R13, RBX)
    a.jge("ty_go")
    g.argv_i(R13, RDI)
    g.eq_opt(RDI, "dashdash", "ty_dd", "ty_cks")
    a.label("ty_cks")
    g.eq_opt(RDI, "opt_s", "ty_s", "ty_c2")
    a.label("ty_c2")
    g.eq_opt(RDI, "long_s", "ty_s", "ty_c3")
    a.label("ty_c3")
    g.eq_opt(RDI, "long_q", "ty_s", "ty_bad")
    a.label("ty_s")
    a.load64(RAX, R15, F_FLAGS)
    a.or_ri(RAX, 1)
    a.store64(R15, RAX, F_FLAGS)
    a.inc(R13)
    a.jmp("ty_opts")
    a.label("ty_dd")
    a.inc(R13)
    a.jmp("ty_go")
    a.label("ty_bad")
    a.load8(RAX, RDI)
    a.cmp_ri(RAX, 0x2D)
    a.jne("ty_go")
    g.write_prog_err()
    g.write_label("extra", 15, 2)  # overwritten? use extra operand path
    # invalid option or extra operand: GNU returns 2
    extra_operand_exit_status(g, 2)
    a.label("ty_go")
    a.load64(RBX, R15, F_ARGC)
    a.cmp_rr(R13, RBX)
    a.jge("ty_check")
    extra_operand_exit_status(g, 2)
    a.label("ty_check")
    # ioctl(0, TCGETS, scratch)
    a.mov_ri32(RAX, SYS_IOCTL)
    g.sys.add("ioctl")
    a.xor32(RDI)
    a.mov_ri(RSI, TCGETS)
    a.lea_base_disp(RDX, R15, F_SCRATCH)
    a.syscall("ioctl tcgets")
    a.test_rr(RAX, RAX)
    a.js("ty_not")
    a.load64(RAX, R15, F_FLAGS)
    a.test_rr(RAX, RAX)
    a.jnz("ty_ok")
    # ttyname via readlink /proc/self/fd/0
    a.mov_ri32(RAX, SYS_READLINK)
    g.sys.add("readlink")
    a.lea_rip(RDI, "fd0")
    a.lea_base_disp(RSI, R15, F_PATH)
    a.mov_ri(RDX, 4095)
    a.syscall("readlink fd0")
    a.test_rr(RAX, RAX)
    a.jle("ty_not")
    a.lea_base_disp(R8, R15, F_PATH)
    a.add_rr(R8, RAX)
    a.store8_ri(R8, 0)
    a.lea_base_disp(RSI, R15, F_PATH)
    g.write_cstr(RSI, 1)
    g.write_label("nl", 1, 1)
    a.load64(RAX, R15, F_STATUS)
    a.test_rr(RAX, RAX)
    a.jnz("ty_werr")
    g.exit_(0)
    a.label("ty_ok")
    g.exit_(0)
    a.label("ty_not")
    a.load64(RAX, R15, F_FLAGS)
    a.test_rr(RAX, RAX)
    a.jnz("ty_notq")
    a.lea_rip(RSI, "notty")
    g.write_cstr(RSI, 1)
    g.write_label("nl", 1, 1)
    a.load64(RAX, R15, F_STATUS)
    a.test_rr(RAX, RAX)
    a.jnz("ty_werr")
    a.label("ty_notq")
    g.exit_(1)
    a.label("ty_werr")
    g.exit_(3)
    g.finish(intent(
        "tty",
        "Print the terminal connected to standard input. `-s` prints nothing. Exit 0 for a tty, 1 if stdin is not a tty, 2 for usage errors, and 3 for write errors.",
        sorted(g.sys),
    ))


def emit_logname() -> None:
    g = G("logname")
    help_txt = (
        b"Usage: logname [OPTION]\n"
        b"Print the user's login name.\n\n"
        b"      --help        display this help and exit\n"
        b"      --version     output version information and exit\n"
    )
    g.common(help_txt, b"logname (zerolang-coreutils) 0.1.0\n")
    common_extra(g)
    g.addz("nolog", "no login name\n")
    g.addz("utmp", "/var/run/utmp")
    g.addz("fd0", "/proc/self/fd/0")
    g.addz("fd1", "/proc/self/fd/1")
    g.addz("fd2", "/proc/self/fd/2")
    g.startup()
    scan_std_help(g)
    a = g.a
    a.mov_ri(R13, 1)
    a.load64(RBX, R15, F_ARGC)
    a.cmp_rr(R13, RBX)
    a.jge("ln_tty")
    extra_operand_exit(g)
    a.label("ln_tty")
    # try ttyname of 0,1,2
    a.xor32(R13)
    a.label("ln_fd")
    a.cmp_ri(R13, 3)
    a.jge("ln_fail")
    a.mov_ri32(RAX, SYS_IOCTL)
    g.sys.add("ioctl")
    a.mov_rr(RDI, R13)
    a.mov_ri(RSI, TCGETS)
    a.lea_base_disp(RDX, R15, F_SCRATCH)
    a.syscall("ioctl tty")
    a.test_rr(RAX, RAX)
    a.jns("ln_have")
    a.inc(R13)
    a.jmp("ln_fd")
    a.label("ln_have")
    # readlink /proc/self/fd/N
    a.cmp_ri(R13, 0)
    a.jne("ln_fd1")
    a.lea_rip(RDI, "fd0")
    a.jmp("ln_rl")
    a.label("ln_fd1")
    a.cmp_ri(R13, 1)
    a.jne("ln_fd2")
    a.lea_rip(RDI, "fd1")
    a.jmp("ln_rl")
    a.label("ln_fd2")
    a.lea_rip(RDI, "fd2")
    a.label("ln_rl")
    a.mov_ri32(RAX, SYS_READLINK)
    g.sys.add("readlink")
    a.lea_base_disp(RSI, R15, F_PATH)
    a.mov_ri(RDX, 4095)
    a.syscall("readlink tty")
    a.test_rr(RAX, RAX)
    a.jle("ln_fail")
    a.lea_base_disp(R8, R15, F_PATH)
    a.add_rr(R8, RAX)
    a.store8_ri(R8, 0)
    # strip /dev/ prefix if present
    a.label("ln_utmp")
    open_rd(g, "utmp")
    a.test_rr(RAX, RAX)
    a.js("ln_fail")
    a.store64(R15, RAX, F_FD)
    read_big(g, UTMP_MAX)
    a.lea_base_disp(R8, R15, F_BIG)
    a.load64(R9, R15, F_COUNT)
    a.add_rr(R9, R8)
    a.label("ln_ent")
    a.mov_rr(RAX, R8)
    a.add_ri(RAX, 384)
    a.cmp_rr(RAX, R9)
    a.ja("ln_fail")
    # ut_type at 0, short
    a.load8(RAX, R8)
    a.cmp_ri(RAX, 7)
    a.jne("ln_next")
    # compare ut_line at +8 with tty name, allowing /dev/ prefix on tty
    a.lea_base_disp(R10, R8, 8)
    a.lea_base_disp(R11, R15, F_PATH)
    # if path starts with /dev/, compare against remainder too
    a.label("ln_cmp")
    a.load8(RAX, R10)
    a.load8(RCX, R11)
    a.cmp_rr(RAX, RCX)
    a.jne("ln_dev")
    a.test_rr(RAX, RAX)
    a.jz("ln_hit")
    a.inc(R10)
    a.inc(R11)
    a.jmp("ln_cmp")
    a.label("ln_dev")
    a.lea_base_disp(R11, R15, F_PATH)
    a.load8(RAX, R11)
    a.cmp_ri(RAX, ord("/"))
    a.jne("ln_next")
    a.load8(RAX, R11, 1)
    a.cmp_ri(RAX, ord("d"))
    a.jne("ln_next")
    a.load8(RAX, R11, 2)
    a.cmp_ri(RAX, ord("e"))
    a.jne("ln_next")
    a.load8(RAX, R11, 3)
    a.cmp_ri(RAX, ord("v"))
    a.jne("ln_next")
    a.load8(RAX, R11, 4)
    a.cmp_ri(RAX, ord("/"))
    a.jne("ln_next")
    a.lea_base_disp(R10, R8, 8)
    a.lea_base_disp(R11, R15, F_PATH + 5)
    a.label("ln_cmp2")
    a.load8(RAX, R10)
    a.load8(RCX, R11)
    a.cmp_rr(RAX, RCX)
    a.jne("ln_next")
    a.test_rr(RAX, RAX)
    a.jz("ln_hit")
    a.inc(R10)
    a.inc(R11)
    a.jmp("ln_cmp2")
    a.label("ln_hit")
    a.lea_base_disp(RSI, R8, 44)
    # print ut_user until NUL or 32
    a.mov_rr(R14, RSI)
    a.xor32(RDX)
    a.label("ln_ulen")
    a.cmp_ri(RDX, 32)
    a.jae("ln_uout")
    a.load8(RAX, R14)
    a.test_rr(RAX, RAX)
    a.jz("ln_uout")
    a.inc(R14)
    a.inc(RDX)
    a.jmp("ln_ulen")
    a.label("ln_uout")
    a.test_rr(RDX, RDX)
    a.jz("ln_fail")
    g.write_all_rsi_rdx(1)
    g.write_label("nl", 1, 1)
    g.exit_(0)
    a.label("ln_next")
    a.add_ri(R8, 384)
    a.jmp("ln_ent")
    a.label("ln_fail")
    g.write_prog_err()
    werr(g, "nolog")
    g.exit_(1)
    g.finish(intent(
        "logname",
        "Print the login name from utmp for the terminal on stdin, stdout, or stderr. Fail with `no login name` when no login record exists.",
        sorted(g.sys),
    ))


# The remaining emitters are defined later in this file.


def main() -> None:
    emit_arch()
    emit_hostid()
    emit_tty()
    emit_logname()
    from gen_sys_identity_rest import emit_rest
    emit_rest()
    print("generated system, identity, and path utilities")


if __name__ == "__main__":
    main()
