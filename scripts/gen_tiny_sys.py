#!/usr/bin/env python3
"""Emit basename, dirname, printenv, pwd, sync, whoami, nproc, unlink, and link."""
from __future__ import annotations

from gen_tiny import (
    F_ARGC, F_ARGV, F_BIG, F_FLAGS, F_PATH, F_PROG, F_SCRATCH, F_STAT, F_STAT2,
    F_STATUS, F_TMP, F_TMP2, F_TMP3, G, intent,
)
from hexasm import (
    AT_FDCWD, O_NONBLOCK, O_RDONLY, O_WRONLY,
    RAX, RBX, RCX, RDI, RDX, RSI, R8, R9, R10, R11, R12, R13, R14, R15,
    SYS_CLOSE, SYS_FCNTL, SYS_FDATASYNC, SYS_FSYNC, SYS_GETCWD, SYS_GETEUID,
    SYS_LINKAT, SYS_NEWFSTATAT, SYS_OPENAT, SYS_READ, SYS_SCHED_GETAFFINITY,
    SYS_SYNC, SYS_SYNCFS, SYS_UNLINKAT,
)

# Extra frame slots
F_OUT = F_SCRATCH  # 256-byte decimal / small output at scratch


def copy_cstr(g: G, src, dst) -> None:
    a = g.a
    loop, done = g.u("cp"), g.u("cpd")
    a.mov_rr(R8, src)
    a.mov_rr(R9, dst)
    a.label(loop)
    a.load8(RAX, R8)
    a.store8_r(R9, RAX)
    a.test_rr(RAX, RAX)
    a.jz(done)
    a.inc(R8)
    a.inc(R9)
    a.jmp(loop)
    a.label(done)


def write_errno(g: G) -> None:
    """Write a short errno phrase for the negated syscall result in rax, plus newline."""
    a = g.a
    a.neg(RAX)
    mapping = [
        (1, "eperm", b"Operation not permitted\n"),
        (2, "enoent", b"No such file or directory\n"),
        (13, "eacces", b"Permission denied\n"),
        (17, "eexist", b"File exists\n"),
        (20, "enotdir", b"Not a directory\n"),
        (21, "eisdir", b"Is a directory\n"),
        (22, "einval", b"Invalid argument\n"),
        (30, "erofs", b"Read-only file system\n"),
        (36, "enametoolong", b"File name too long\n"),
    ]
    done = g.u("erd")
    for num, name, msg in mapping:
        if name not in g.s.labels:
            g.add(name, msg)
        nxt = g.u("ern")
        a.cmp_ri(RAX, num)
        a.jne(nxt)
        g.write_label(name, len(msg), 2)
        a.jmp(done)
        a.label(nxt)
    if "eio" not in g.s.labels:
        g.add("eio", b"Input/output error\n")
    g.write_label("eio", 19, 2)
    a.label(done)


def print_u64(g: G, val_reg) -> None:
    """Print unsigned integer in val_reg followed by newline. Clobbers rax,rcx,rdx,rsi,rdi,r8."""
    a = g.a
    a.mov_rr(RAX, val_reg)
    a.lea_base_disp(RDI, R15, F_SCRATCH + 64)
    a.store8_ri(RDI, 0x0A)
    a.mov_ri(R8, 10)
    loop = g.u("utoa")
    a.label(loop)
    a.xor32(RDX)
    a.div(R8)
    a.add_ri(RDX, ord("0"))
    a.dec(RDI)
    a.store8_r(RDI, RDX)
    a.test_rr(RAX, RAX)
    a.jnz(loop)
    a.mov_rr(RSI, RDI)
    a.lea_base_disp(RDX, R15, F_SCRATCH + 65)
    a.sub_rr(RDX, RSI)
    g.write_all_rsi_rdx(1)


def parse_u64(g: G, src, dst, bad: str) -> None:
    """Parse unsigned decimal at src into dst. Jump to bad on empty/invalid. Allows trailing spaces? no."""
    a = g.a
    a.mov_rr(R8, src)
    a.xor32(dst)
    a.load8(RAX, R8)
    a.cmp_ri(RAX, ord("0"))
    a.jb(bad)
    a.cmp_ri(RAX, ord("9"))
    a.ja(bad)
    loop, done = g.u("pu"), g.u("pud")
    a.label(loop)
    a.load8(RAX, R8)
    a.cmp_ri(RAX, ord("0"))
    a.jb(done)
    a.cmp_ri(RAX, ord("9"))
    a.ja(done)
    a.sub_ri(RAX, ord("0"))
    a.imul_ri(dst, 10)
    a.add_rr(dst, RAX)
    a.inc(R8)
    a.jmp(loop)
    a.label(done)
    a.load8(RAX, R8)
    a.test_rr(RAX, RAX)
    a.jnz(bad)


def scan_std_help(g: G, help_status=0) -> None:
    g.scan_help_version_all(help_status, help_status)


def emit_basename() -> None:
    g = G("basename")
    help_txt = (
        b"Usage: basename NAME [SUFFIX]\n"
        b"  or:  basename OPTION... NAME...\n"
        b"Print NAME with any leading directory components removed.\n"
        b"If specified, also remove a trailing SUFFIX.\n\n"
        b"  -a, --multiple       support multiple arguments and treat each as a NAME\n"
        b"  -s, --suffix=SUFFIX  remove a trailing SUFFIX; implies -a\n"
        b"  -z, --zero           end each output line with NUL, not newline\n"
        b"      --help        display this help and exit\n"
        b"      --version     output version information and exit\n"
    )
    g.common(help_txt, b"basename (zerolang-coreutils) 0.1.0\n")
    g.add("miss", b"missing operand\n")
    g.add("extra", b"extra operand '")
    g.add("qnl", b"'\n")
    g.addz("opt_a", "-a")
    g.addz("opt_z", "-z")
    g.addz("opt_s", "-s")
    g.addz("long_a", "--multiple")
    g.addz("long_z", "--zero")
    g.addz("long_s", "--suffix")
    g.addz("slashs", "/")
    g.addz("slash2", "//")
    g.addz("dashdash", "--")
    g.addz("long_s_eq", "--suffix=")
    g.add("badopt", b"invalid option -- '")
    g.add("badlong", b"unrecognized option '")
    g.add("needarg", b"option requires an argument -- 's'\n")
    g.startup()
    scan_std_help(g)
    a = g.a
    # flags: bit0 multiple, bit1 zero, bit2 have suffix
    a.mov_ri(R13, 1)
    a.label("bn_opts")
    a.load64(RBX, R15, F_ARGC)
    a.cmp_rr(R13, RBX)
    a.jge("bn_ops")
    g.argv_i(R13, RDI)
    g.eq_opt(RDI, "dashdash", "bn_dd", "bn_ckdash")
    a.label("bn_ckdash")
    a.load8(RAX, RDI)
    a.cmp_ri(RAX, 0x2D)
    a.jne("bn_ops")
    a.load8(RAX, RDI, 1)
    a.test_rr(RAX, RAX)
    a.jz("bn_ops")
    a.cmp_ri(RAX, 0x2D)
    a.je("bn_long")
    # short cluster
    a.lea_base_disp(R8, RDI, 1)
    a.label("bn_short")
    a.load8(RAX, R8)
    a.test_rr(RAX, RAX)
    a.jz("bn_short_done")
    a.cmp_ri(RAX, ord("a"))
    a.jne("bn_short_z")
    a.load64(RAX, R15, F_FLAGS); a.or_ri(RAX, 1); a.store64(R15, RAX, F_FLAGS)
    a.inc(R8); a.jmp("bn_short")
    a.label("bn_short_z")
    a.cmp_ri(RAX, ord("z"))
    a.jne("bn_short_s")
    a.load64(RAX, R15, F_FLAGS); a.or_ri(RAX, 2); a.store64(R15, RAX, F_FLAGS)
    a.inc(R8); a.jmp("bn_short")
    a.label("bn_short_s")
    a.cmp_ri(RAX, ord("s"))
    a.jne("bn_badshort")
    a.inc(R8)
    a.load8(RAX, R8)
    a.test_rr(RAX, RAX)
    a.jnz("bn_satt")
    a.inc(R13)
    a.load64(RBX, R15, F_ARGC)
    a.cmp_rr(R13, RBX)
    a.jge("bn_need")
    g.argv_i(R13, RAX)
    a.store64(R15, RAX, F_TMP2)
    a.jmp("bn_sset")
    a.label("bn_satt")
    a.store64(R15, R8, F_TMP2)
    a.label("bn_sset")
    a.load64(RAX, R15, F_FLAGS); a.or_ri(RAX, 5); a.store64(R15, RAX, F_FLAGS)
    a.jmp("bn_short_done")
    a.label("bn_short_done")
    a.inc(R13); a.jmp("bn_opts")
    a.label("bn_long")
    g.eq_opt(RDI, "long_a", "bn_seta", "bn_cklz")
    a.label("bn_cklz")
    g.eq_opt(RDI, "long_z", "bn_setz", "bn_ckls")
    a.label("bn_ckls")
    g.eq_opt(RDI, "long_s", "bn_ssep", "bn_ckseq")
    a.label("bn_seta")
    a.load64(RAX, R15, F_FLAGS); a.or_ri(RAX, 1); a.store64(R15, RAX, F_FLAGS)
    a.inc(R13); a.jmp("bn_opts")
    a.label("bn_setz")
    a.load64(RAX, R15, F_FLAGS); a.or_ri(RAX, 2); a.store64(R15, RAX, F_FLAGS)
    a.inc(R13); a.jmp("bn_opts")
    a.label("bn_ssep")
    a.inc(R13)
    a.load64(RBX, R15, F_ARGC)
    a.cmp_rr(R13, RBX)
    a.jge("bn_need")
    g.argv_i(R13, RAX)
    a.store64(R15, RAX, F_TMP2)
    a.load64(RAX, R15, F_FLAGS); a.or_ri(RAX, 5); a.store64(R15, RAX, F_FLAGS)
    a.inc(R13); a.jmp("bn_opts")
    a.label("bn_ckseq")
    # --suffix=VALUE
    a.mov_rr(R8, RDI)
    a.lea_rip(R9, "long_s_eq")
    a.label("bn_pref")
    a.load8(RCX, R9)
    a.test_rr(RCX, RCX)
    a.jz("bn_pref_ok")
    a.load8(RAX, R8)
    a.cmp_rr(RAX, RCX)
    a.jne("bn_badlong")
    a.inc(R8); a.inc(R9); a.jmp("bn_pref")
    a.label("bn_pref_ok")
    a.store64(R15, R8, F_TMP2)
    a.load64(RAX, R15, F_FLAGS); a.or_ri(RAX, 5); a.store64(R15, RAX, F_FLAGS)
    a.inc(R13); a.jmp("bn_opts")
    a.label("bn_dd")
    a.inc(R13)
    a.jmp("bn_ops")
    a.label("bn_badshort")
    g.write_prog_err()
    g.write_label("badopt", 19, 2)
    a.lea_base_disp(RSI, R8, 0)
    a.mov_ri(RDX, 1)
    g.write_all_rsi_rdx(2)
    g.write_label("qnl", 2, 2)
    g.try_help(); g.exit_(1)
    a.label("bn_badlong")
    g.write_prog_err()
    g.write_label("badlong", 21, 2)
    g.argv_i(R13, RSI); g.write_cstr(RSI, 2)
    g.write_label("qnl", 2, 2)
    g.try_help(); g.exit_(1)
    a.label("bn_need")
    g.write_prog_err()
    g.write_label("needarg", 35, 2)
    g.try_help(); g.exit_(1)

    a.label("bn_ops")
    a.store64(R15, R13, F_TMP)  # optind
    a.load64(RBX, R15, F_ARGC)
    a.cmp_rr(R13, RBX)
    a.jl("bn_have")
    g.write_prog_err(); g.write_label("miss", 16, 2); g.try_help(); g.exit_(1)
    a.label("bn_have")
    a.load64(RAX, R15, F_FLAGS)
    a.raw("48 83 e0 01")
    a.test_rr(RAX, RAX)
    a.jnz("bn_multi")
    # traditional: one name, optional suffix
    a.mov_rr(RAX, R13); a.inc(RAX)
    a.load64(RBX, R15, F_ARGC)
    a.cmp_rr(RAX, RBX)
    a.je("bn_one")
    a.inc(RAX)
    a.cmp_rr(RAX, RBX)
    a.je("bn_suf2")
    # extra operand argv[optind+2]
    g.write_prog_err(); g.write_label("extra", 15, 2)
    a.load64(R13, R15, F_TMP); a.add_ri(R13, 2)
    g.argv_i(R13, RSI); g.write_cstr(RSI, 2)
    g.write_label("qnl", 2, 2); g.try_help(); g.exit_(1)
    a.label("bn_suf2")
    a.load64(R13, R15, F_TMP); a.inc(R13)
    g.argv_i(R13, RAX); a.store64(R15, RAX, F_TMP2)
    a.load64(RAX, R15, F_FLAGS); a.or_ri(RAX, 4); a.store64(R15, RAX, F_FLAGS)
    a.label("bn_one")
    a.load64(R13, R15, F_TMP)
    g.argv_i(R13, RSI)
    a.jmp("bn_do1")
    a.label("bn_multi")
    a.label("bn_mloop")
    a.load64(R13, R15, F_TMP)
    a.load64(RBX, R15, F_ARGC)
    a.cmp_rr(R13, RBX)
    a.jge("bn_exit")
    g.argv_i(R13, RSI)
    a.store64(R15, RSI, F_TMP3)
    # fall into do with rsi
    a.jmp("bn_do")
    a.label("bn_do1")
    a.store64(R15, RSI, F_TMP3)
    a.label("bn_do")
    # compute basename of rsi into start F_PATH / length F_TMP? use r14 start, rbx len — careful
    a.load64(RSI, R15, F_TMP3)
    # last component
    a.mov_rr(R8, RSI)  # p
    a.mov_rr(R9, RSI)  # base
    a.label("bn_skip")
    a.load8(RAX, R8)
    a.cmp_ri(RAX, 0x2F)
    a.jne("bn_scan0")
    a.inc(R8); a.jmp("bn_skip")
    a.label("bn_scan0")
    a.mov_rr(R9, R8)
    a.xor32(R10)  # last was slash
    a.label("bn_scan")
    a.load8(RAX, R8)
    a.test_rr(RAX, RAX)
    a.jz("bn_scand")
    a.cmp_ri(RAX, 0x2F)
    a.jne("bn_nsl")
    a.mov_ri(R10, 1)
    a.inc(R8); a.jmp("bn_scan")
    a.label("bn_nsl")
    a.test_rr(R10, R10)
    a.jz("bn_nsl2")
    a.mov_rr(R9, R8)
    a.xor32(R10)
    a.label("bn_nsl2")
    a.inc(R8); a.jmp("bn_scan")
    a.label("bn_scand")
    a.load8(RAX, R9)
    a.test_rr(RAX, RAX)
    a.jnz("bn_comp")
    # all slashes or empty
    a.load8(RAX, RSI)
    a.test_rr(RAX, RAX)
    a.jnz("bn_root")
    a.mov_rr(R14, RSI)
    a.xor32(RBX)
    a.jmp("bn_suf")
    a.label("bn_root")
    a.mov_rr(R14, RSI)
    a.mov_ri(RBX, 1)
    # if name is exactly // and // is distinct, length 2
    a.load8(RAX, RSI, 1)
    a.cmp_ri(RAX, 0x2F)
    a.jne("bn_suf")
    a.load8(RAX, RSI, 2)
    a.test_rr(RAX, RAX)
    a.jnz("bn_suf")
    # stat / and //
    a.lea_rip(RSI, "slashs")
    a.lea_base_disp(RDX, R15, F_STAT)
    a.mov_ri32(RAX, SYS_NEWFSTATAT); g.sys.add("newfstatat")
    a.mov_ri(RDI, AT_FDCWD); a.mov_ri32(R10, 0); a.syscall("newfstatat /")
    a.lea_rip(RSI, "slash2")
    a.lea_base_disp(RDX, R15, F_STAT2)
    a.mov_ri32(RAX, SYS_NEWFSTATAT)
    a.mov_ri(RDI, AT_FDCWD); a.mov_ri32(R10, 0); a.syscall("newfstatat //")
    a.load64(RAX, R15, F_STAT)
    a.load64(RCX, R15, F_STAT2)
    a.cmp_rr(RAX, RCX)
    a.jne("bn_dbl")
    a.load64(RAX, R15, F_STAT + 8)
    a.load64(RCX, R15, F_STAT2 + 8)
    a.cmp_rr(RAX, RCX)
    a.je("bn_suf")
    a.label("bn_dbl")
    a.mov_ri(RBX, 2)
    a.jmp("bn_suf")
    a.label("bn_comp")
    a.mov_rr(R14, R9)
    # length without trailing slashes, min 1
    a.mov_rr(R8, R9)
    a.xor32(RBX)
    a.label("bn_len")
    a.load8(RAX, R8)
    a.test_rr(RAX, RAX)
    a.jz("bn_strip")
    a.inc(RBX); a.inc(R8); a.jmp("bn_len")
    a.label("bn_strip")
    a.cmp_ri(RBX, 1)
    a.jbe("bn_suf")
    a.mov_rr(R8, R14); a.add_rr(R8, RBX); a.dec(R8)
    a.load8(RAX, R8)
    a.cmp_ri(RAX, 0x2F)
    a.jne("bn_suf")
    a.dec(RBX); a.jmp("bn_strip")
    a.label("bn_suf")
    a.load64(RAX, R15, F_FLAGS)
    a.raw("48 83 e0 04")
    a.test_rr(RAX, RAX)
    a.jz("bn_out")
    # do not strip suffix from root-like names starting with /
    a.load8(RAX, R14)
    a.cmp_ri(RAX, 0x2F)
    a.je("bn_out")
    a.load64(RSI, R15, F_TMP2)
    # suffix length in r10
    a.mov_rr(R8, RSI); a.xor32(R10)
    a.label("bn_sl")
    a.load8(RAX, R8); a.test_rr(RAX, RAX); a.jz("bn_sld")
    a.inc(R10); a.inc(R8); a.jmp("bn_sl")
    a.label("bn_sld")
    a.cmp_rr(RBX, R10)
    a.jbe("bn_out")  # name length <= suffix: keep if equal entirely? GNU keeps if name==suffix because remaining would be empty. jbe covers == and <
    # compare tail
    a.mov_rr(R8, R14); a.add_rr(R8, RBX); a.sub_rr(R8, R10)
    a.load64(R9, R15, F_TMP2)
    a.mov_rr(RCX, R10)
    a.label("bn_sc")
    a.test_rr(RCX, RCX); a.jz("bn_sm")
    a.load8(RAX, R8); a.load8(RDX, R9)
    a.cmp_rr(RAX, RDX); a.jne("bn_out")
    a.inc(R8); a.inc(R9); a.dec(RCX); a.jmp("bn_sc")
    a.label("bn_sm")
    a.sub_rr(RBX, R10)
    a.label("bn_out")
    a.mov_rr(RSI, R14)
    a.mov_rr(RDX, RBX)
    g.write_all_rsi_rdx(1)
    a.load64(RAX, R15, F_FLAGS)
    a.raw("48 83 e0 02")
    a.test_rr(RAX, RAX)
    a.jz("bn_nl")
    a.lea_base_disp(RSI, R15, F_SCRATCH)
    a.store8_ri(RSI, 0)
    a.mov_ri(RDX, 1)
    g.write_all_rsi_rdx(1)
    a.jmp("bn_next")
    a.label("bn_nl")
    g.write_label("nl", 1, 1)
    a.label("bn_next")
    a.load64(RAX, R15, F_FLAGS)
    a.raw("48 83 e0 01")
    a.test_rr(RAX, RAX)
    a.jz("bn_exit")
    a.load64(R13, R15, F_TMP); a.inc(R13); a.store64(R15, R13, F_TMP)
    a.jmp("bn_mloop")
    a.label("bn_exit")
    g.exit_(0)
    g.finish(intent(
        "basename",
        "Strip directory prefixes and optional suffixes. Support `-a`, `-s`, `-z`, and the traditional NAME [SUFFIX] form.",
        sorted(g.sys),
    ))


def emit_sys() -> None:
    emit_basename()
    from gen_tiny_rest import emit_rest_sys
    emit_rest_sys()
    print("generated basename and system utilities")


