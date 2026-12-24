#!/usr/bin/env python3
"""Emit env, nice, nohup, timeout, truncate, ln, mkfifo, mknod, split, and od."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from gen_tiny import (
    F_ARGC, F_ARGV, F_BIG, F_ENVP, F_FLAGS, F_PATH, F_PROG, F_SCRATCH,
    F_STAT, F_STAT2, F_STATUS, F_TMP, F_TMP2, F_TMP3, FRAME, G, UTILS, intent,
)
from hexasm import (
    AT_FDCWD, O_NONBLOCK, O_RDONLY, O_WRONLY,
    RAX, RBX, RCX, RDI, RDX, RSI, RSP, R8, R9, R10, R11, R12, R13, R14, R15,
    SYS_CLOSE, SYS_EXIT_GROUP, SYS_LSEEK, SYS_NEWFSTATAT, SYS_OPENAT, SYS_READ,
    SYS_WRITE,
)

# Extra frame slots. FRAME is 0x24000.
F_FD = 0x23168
F_FD2 = 0x23170
F_COUNT = 0x23178
F_SIZE = 0x23180
F_MODE = 0x23188
F_PTR = 0x23190
F_PTR2 = 0x23198
F_IDX = 0x231A0
F_IDX2 = 0x231A8
F_LEN = 0x231B0
F_LEN2 = 0x231B8
F_OFF = 0x231C0
F_LIM = 0x231C8
F_CHILD = 0x231D0
F_SIG = 0x231D8
F_NSEC = 0x231E0
F_SEC = 0x231E8
F_ADJ = 0x231F0
F_HAVE = 0x231F8
F_REF = 0x23200
F_REL = 0x23208
F_BLOCK = 0x23210
F_NOCREATE = 0x23218
F_SEEN = 0x23220
F_SEENREF = 0x23228
F_NAME = 0x23230
F_DEST = 0x23640
F_SRC = 0x23A50
F_BUF = 0x04000
F_BUF2 = 0x14000
F_ENVNEW = 0x1C000
F_ARGVNEW = 0x1E000
F_STRTAB = 0x20000

SYS_IOCTL = 16
SYS_PIPE2 = 293
SYS_DUP3 = 292
SYS_FORK = 57
SYS_EXECVE = 59
SYS_WAIT4 = 61
SYS_KILL = 62
SYS_RT_SIGACTION = 13
SYS_RT_SIGRETURN = 15
SYS_RT_SIGPROCMASK = 14
SYS_TRUNCATE = 76
SYS_FTRUNCATE = 77
SYS_CHDIR = 80
SYS_RENAME = 82
SYS_SYMLINK = 88
SYS_READLINK = 89
SYS_CHMOD = 90
SYS_UMASK = 95
SYS_GETPID = 39
SYS_CLOCK_GETTIME = 228
SYS_NANOSLEEP = 35
SYS_SYMLINKAT = 266
SYS_READLINKAT = 267
SYS_LINKAT = 265
SYS_UNLINKAT = 263
SYS_FACCESSAT = 269
SYS_GETCWD = 79
SYS_FSTAT = 5

O_CREAT = 0x40
O_EXCL = 0x80
O_TRUNC = 0x200
O_APPEND = 0x400
O_RDWR = 2
AT_SYMLINK_NOFOLLOW = 0x100
AT_REMOVEDIR = 0x200

S_IFMT = 0xF000
S_IFIFO = 0x1000
S_IFDIR = 0x4000
S_IFREG = 0x8000
S_IFLNK = 0xA000
S_IFCHR = 0x2000
S_IFBLK = 0x6000

TCGETS = 0x5401
SIG_DFL = 0
SIG_IGN = 1
SA_RESTORER = 0x04000000
SIG_BLOCK = 0
SIG_UNBLOCK = 1
SIG_SETMASK = 2

CLOCK_MONOTONIC = 1


def intent_fp(name: str, summary: str, syscalls: list[str], extra: str = "") -> str:
    sc = ", ".join(f"`{s}`" for s in syscalls)
    extra_block = f"\n{extra}\n" if extra else "\n"
    return f"""# Intent: {name}

## Purpose

Standalone Linux x86-64 `{name}` for zerolang-coreutils. The program is a static PIE ELF64 image authored as one instruction-framed hex file `src/x86_64/{name}.hex` (ELF headers, read-only strings, and `{name}_main`). It is packed with `zero pack` and checked with `zero catalog validate` and `zero verify-elf --layout standalone --require-guard-gaps`.

## Users

- Command-line callers that expect GNU coreutils 9.4 `{name}` behavior, diagnostics, and exit status
- Reviewers checking the verified ELF layout, syscall allowlist, and GNU tests or parity checks

## Behavior and priorities

1. {summary}
2. Match GNU coreutils 9.4 on the official tests when a dedicated suite exists, including `--help`, `--version`, operand checks, and error exits.
3. Static PIE layout: read-only `PT_LOAD` for headers and strings, a 4 KiB virtual guard gap, executable code at file offset 4096 / vaddr 8192, and a non-executable `PT_GNU_STACK`. Inline syscalls are limited to {sc}.
{extra_block}
## Out of scope

- Non-Linux and non-x86-64 hosts
- Dynamic linking
- Locale-specific quoting beyond the C locale used by the GNU tests

## Trade-offs

Direct syscalls and fixed buffers keep the binary small. Diagnostics use the last component of `argv[0]`. `--help` and `--version` text identify this implementation rather than copying the GNU wording.
"""


def add_errno_strings(g: G) -> None:
    pairs = [
        ("eperm", b"Operation not permitted\n"),
        ("enoent", b"No such file or directory\n"),
        ("esrch", b"No such process\n"),
        ("eintr", b"Interrupted system call\n"),
        ("eio", b"Input/output error\n"),
        ("enxio", b"No such device or address\n"),
        ("e2big", b"Argument list too long\n"),
        ("enoexec", b"Exec format error\n"),
        ("ebadf", b"Bad file descriptor\n"),
        ("eagain", b"Resource temporarily unavailable\n"),
        ("enomem", b"Cannot allocate memory\n"),
        ("eacces", b"Permission denied\n"),
        ("efault", b"Bad address\n"),
        ("ebusy", b"Device or resource busy\n"),
        ("eexist", b"File exists\n"),
        ("exdev", b"Invalid cross-device link\n"),
        ("enodev", b"No such device\n"),
        ("enotdir", b"Not a directory\n"),
        ("eisdir", b"Is a directory\n"),
        ("einval", b"Invalid argument\n"),
        ("enfile", b"Too many open files in system\n"),
        ("emfile", b"Too many open files\n"),
        ("enotty", b"Inappropriate ioctl for device\n"),
        ("efbig", b"File too large\n"),
        ("enospc", b"No space left on device\n"),
        ("espipe", b"Illegal seek\n"),
        ("erofs", b"Read-only file system\n"),
        ("emlink", b"Too many links\n"),
        ("epipe", b"Broken pipe\n"),
        ("erange", b"Numerical result out of range\n"),
        ("enametoolong", b"File name too long\n"),
        ("enosys", b"Function not implemented\n"),
        ("enotempty", b"Directory not empty\n"),
        ("eloop", b"Too many levels of symbolic links\n"),
        ("eoverflow", b"Value too large for defined data type\n"),
        ("eunknown", b"Unknown error\n"),
    ]
    for name, msg in pairs:
        if name not in g.s.labels:
            g.add(name, msg)


def emit_write_errno(g: G) -> None:
    """Write errno phrase for the negated syscall result in rax, plus newline."""
    add_errno_strings(g)
    a = g.a
    a.neg(RAX)
    mapping = [
        (1, "eperm", b"Operation not permitted\n"),
        (2, "enoent", b"No such file or directory\n"),
        (3, "esrch", b"No such process\n"),
        (4, "eintr", b"Interrupted system call\n"),
        (5, "eio", b"Input/output error\n"),
        (6, "enxio", b"No such device or address\n"),
        (7, "e2big", b"Argument list too long\n"),
        (8, "enoexec", b"Exec format error\n"),
        (9, "ebadf", b"Bad file descriptor\n"),
        (11, "eagain", b"Resource temporarily unavailable\n"),
        (12, "enomem", b"Cannot allocate memory\n"),
        (13, "eacces", b"Permission denied\n"),
        (14, "efault", b"Bad address\n"),
        (16, "ebusy", b"Device or resource busy\n"),
        (17, "eexist", b"File exists\n"),
        (18, "exdev", b"Invalid cross-device link\n"),
        (19, "enodev", b"No such device\n"),
        (20, "enotdir", b"Not a directory\n"),
        (21, "eisdir", b"Is a directory\n"),
        (22, "einval", b"Invalid argument\n"),
        (23, "enfile", b"Too many open files in system\n"),
        (24, "emfile", b"Too many open files\n"),
        (25, "enotty", b"Inappropriate ioctl for device\n"),
        (27, "efbig", b"File too large\n"),
        (28, "enospc", b"No space left on device\n"),
        (29, "espipe", b"Illegal seek\n"),
        (30, "erofs", b"Read-only file system\n"),
        (31, "emlink", b"Too many links\n"),
        (32, "epipe", b"Broken pipe\n"),
        (34, "erange", b"Numerical result out of range\n"),
        (36, "enametoolong", b"File name too long\n"),
        (38, "enosys", b"Function not implemented\n"),
        (39, "enotempty", b"Directory not empty\n"),
        (40, "eloop", b"Too many levels of symbolic links\n"),
        (75, "eoverflow", b"Value too large for defined data type\n"),
    ]
    done = g.u("erd")
    for num, name, msg in mapping:
        nxt = g.u("ern")
        a.cmp_ri(RAX, num)
        a.jne(nxt)
        g.write_label(name, len(msg), 2)
        a.jmp(done)
        a.label(nxt)
    g.write_label("eunknown", len(b"Unknown error\n"), 2)
    a.label(done)


def sysc(g: G, nr: int, name: str) -> None:
    """Load a proved syscall number into rax. Caller sets args, then issues syscall."""
    g.a.mov_ri32(RAX, nr)
    g.sys.add(name)


def werr(g: G, name: str) -> None:
    g.a.lea_rip(RSI, name)
    g.write_cstr(RSI, 2)


def strlen_reg(g: G, src, dst) -> None:
    a = g.a
    loop, done = g.u("slr"), g.u("slrd")
    a.mov_rr(dst, src)
    a.label(loop)
    a.load8(RAX, dst)
    a.test_rr(RAX, RAX)
    a.jz(done)
    a.inc(dst)
    a.jmp(loop)
    a.label(done)
    a.sub_rr(dst, src)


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


def streq(g: G, left, right, yes: str, no: str) -> None:
    a = g.a
    loop = g.u("seq")
    a.mov_rr(R8, left)
    a.mov_rr(R9, right)
    a.label(loop)
    a.load8(RAX, R8)
    a.load8(RCX, R9)
    a.cmp_rr(RAX, RCX)
    a.jne(no)
    a.test_rr(RAX, RAX)
    a.jz(yes)
    a.inc(R8)
    a.inc(R9)
    a.jmp(loop)


def starts_with(g: G, text, prefix_label: str, yes: str, no: str) -> None:
    a = g.a
    loop = g.u("sw")
    a.mov_rr(R8, text)
    a.lea_rip(R9, prefix_label)
    a.label(loop)
    a.load8(RCX, R9)
    a.test_rr(RCX, RCX)
    a.jz(yes)
    a.load8(RAX, R8)
    a.cmp_rr(RAX, RCX)
    a.jne(no)
    a.inc(R8)
    a.inc(R9)
    a.jmp(loop)


def print_u64(g: G, val_reg, fd: int = 1, newline: bool = True) -> None:
    a = g.a
    a.mov_rr(RAX, val_reg)
    a.lea_base_disp(RDI, R15, F_SCRATCH + 64)
    if newline:
        a.store8_ri(RDI, 0x0A)
    else:
        a.store8_ri(RDI, 0)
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
    a.lea_base_disp(RDX, R15, F_SCRATCH + 64 + (1 if newline else 0))
    a.sub_rr(RDX, RSI)
    g.write_all_rsi_rdx(fd)


def print_i64(g: G, val_reg, fd: int = 1) -> None:
    a = g.a
    a.mov_rr(RAX, val_reg)
    a.test_rr(RAX, RAX)
    pos = g.u("ipos")
    a.jns(pos)
    a.store64(R15, RAX, F_TMP)
    a.lea_base_disp(RSI, R15, F_SCRATCH)
    a.store8_ri(RSI, ord("-"))
    a.mov_ri(RDX, 1)
    g.write_all_rsi_rdx(fd)
    a.load64(RAX, R15, F_TMP)
    a.neg(RAX)
    a.label(pos)
    print_u64(g, RAX, fd, True)


def skip_spaces(g: G, ptr_reg) -> None:
    a = g.a
    loop, done = g.u("sps"), g.u("spsd")
    a.label(loop)
    a.load8(RAX, ptr_reg)
    a.cmp_ri(RAX, 0x20)
    a.je(loop + "_adv")
    a.cmp_ri(RAX, 0x09)
    a.jne(done)
    a.label(loop + "_adv")
    a.inc(ptr_reg)
    a.jmp(loop)
    a.label(done)


def parse_u64_ptr(g: G, src, dst, bad: str) -> None:
    """Parse unsigned decimal at src into dst. src advances. Empty is bad."""
    a = g.a
    a.xor32(dst)
    a.load8(RAX, src)
    a.cmp_ri(RAX, ord("0"))
    a.jb(bad)
    a.cmp_ri(RAX, ord("9"))
    a.ja(bad)
    loop, done = g.u("pu"), g.u("pud")
    a.label(loop)
    a.load8(RAX, src)
    a.cmp_ri(RAX, ord("0"))
    a.jb(done)
    a.cmp_ri(RAX, ord("9"))
    a.ja(done)
    a.sub_ri(RAX, ord("0"))
    a.imul_ri(dst, 10)
    a.add_rr(dst, RAX)
    a.inc(src)
    a.jmp(loop)
    a.label(done)


def stat_path(g: G, path_reg, buf_disp: int, flags: int = 0) -> None:
    a = g.a
    sysc(g, SYS_NEWFSTATAT, "newfstatat")
    a.mov_ri(RDI, AT_FDCWD)
    a.mov_rr(RSI, path_reg)
    a.lea_base_disp(RDX, R15, buf_disp)
    a.mov_ri32(R10, flags)
    a.syscall("newfstatat")


def open_path(g: G, path_reg, flags: int, mode: int = 0) -> None:
    a = g.a
    sysc(g, SYS_OPENAT, "openat")
    a.mov_ri(RDI, AT_FDCWD)
    a.mov_rr(RSI, path_reg)
    a.mov_ri32(RDX, flags)
    a.mov_ri32(R10, mode)
    a.syscall("openat")


def close_reg(g: G, fd_reg) -> None:
    a = g.a
    sysc(g, SYS_CLOSE, "close")
    a.mov_rr(RDI, fd_reg)
    a.syscall("close")


def is_help_or_version_only_scan(g: G) -> None:
    g.scan_help_version_all(0, 0)


def common_help(g: G, usage: bytes, ver: bytes) -> None:
    g.common(usage, ver)


def copy_basename(g: G, path_reg, dest_disp: int) -> None:
    a = g.a
    a.mov_rr(R8, path_reg)
    a.mov_rr(R9, path_reg)
    loop, seen, done, keep = g.u("cb"), g.u("cbs"), g.u("cbd"), g.u("cbk")
    a.label(loop)
    a.load8(RAX, R8)
    a.test_rr(RAX, RAX)
    a.jz(done)
    a.cmp_ri(RAX, 0x2F)
    a.jne(seen)
    a.lea_base_disp(R9, R8, 1)
    a.label(seen)
    a.inc(R8)
    a.jmp(loop)
    a.label(done)
    a.load8(RAX, R9)
    a.test_rr(RAX, RAX)
    a.jnz(keep)
    a.mov_rr(R9, path_reg)
    a.label(keep)
    a.lea_base_disp(RDI, R15, dest_disp)
    copy_cstr(g, R9, RDI)


def emit_truncate() -> None:
    g = G("truncate")
    help_txt = (
        b"Usage: truncate OPTION... FILE...\n"
        b"Shrink or extend each FILE to the specified size.\n\n"
        b"  -c, --no-create        do not create files\n"
        b"  -o, --io-blocks        treat SIZE as blocks\n"
        b"  -r, --reference=RFILE  use RFILE size\n"
        b"  -s, --size=SIZE        set or adjust size\n"
        b"      --help             display this help and exit\n"
        b"      --version          output version information and exit\n"
    )
    g.common(help_txt, b"truncate (zerolang-coreutils) 0.1.0\n")
    g.addz("opt_c", "-c")
    g.addz("opt_o", "-o")
    g.addz("opt_r", "-r")
    g.addz("opt_s", "-s")
    g.addz("long_c", "--no-create")
    g.addz("long_o", "--io-blocks")
    g.addz("long_r", "--reference")
    g.addz("long_s", "--size")
    g.addz("long_r_eq", "--reference=")
    g.addz("long_s_eq", "--size=")
    g.addz("dashdash", "--")
    g.addz("missf", "missing file operand\n")
    g.addz("misss", "you must specify either --size or --reference\n")
    g.addz("both", "you must specify a relative '--size' with '--reference'\n")
    g.addz("blk", "--io-blocks requires --size\n")
    g.addz("badsize", "Invalid number\n")
    g.addz("cantopen", "cannot open '")
    g.addz("forwr", "' for writing: ")
    g.addz("cantrunc", "cannot truncate '")
    g.addz("sep", "': ")
    g.addz("badopt", "invalid option -- '")
    g.addz("badlong", "unrecognized option '")
    g.addz("qnl", "'\n")
    g.addz("needarg", "option requires an argument -- '")
    g.startup()
    is_help_or_version_only_scan(g)
    a = g.a
    a.xor32(RAX)
    a.store64(R15, RAX, F_NOCREATE)
    a.store64(R15, RAX, F_BLOCK)
    a.store64(R15, RAX, F_SEEN)
    a.store64(R15, RAX, F_SEENREF)
    a.store64(R15, RAX, F_REL)
    a.store64(R15, RAX, F_SIZE)
    a.store64(R15, RAX, F_PTR)
    a.mov_ri(R13, 1)
    a.label("tr_scan")
    a.load64(RBX, R15, F_ARGC)
    a.cmp_rr(R13, RBX)
    a.jge("tr_scandone")
    g.argv_i(R13, RSI)
    a.store64(R15, RSI, F_NAME)
    a.load8(RAX, RSI)
    a.cmp_ri(RAX, ord("-"))
    a.jne("tr_scandone")
    a.load8(RAX, RSI, 1)
    a.test_rr(RAX, RAX)
    a.jz("tr_scandone")
    g.eq_opt(RSI, "dashdash", "tr_dashdash", "tr_notdd")
    a.label("tr_notdd")
    a.load64(RSI, R15, F_NAME)
    a.load8(RAX, RSI, 1)
    a.cmp_ri(RAX, ord("-"))
    a.je("tr_long")
    # short options
    a.inc(RSI)
    a.label("tr_short")
    a.load8(RAX, RSI)
    a.test_rr(RAX, RAX)
    a.jz("tr_next")
    a.cmp_ri(RAX, ord("c"))
    a.jne("tr_so")
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_NOCREATE)
    a.inc(RSI)
    a.jmp("tr_short")
    a.label("tr_so")
    a.cmp_ri(RAX, ord("o"))
    a.jne("tr_sr")
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_BLOCK)
    a.inc(RSI)
    a.jmp("tr_short")
    a.label("tr_sr")
    a.cmp_ri(RAX, ord("r"))
    a.je("tr_need_r")
    a.cmp_ri(RAX, ord("s"))
    a.je("tr_need_s")
    g.write_prog_err()
    werr(g, "badopt")
    a.load8(RAX, RSI)
    a.lea_base_disp(RDI, R15, F_SCRATCH)
    a.store8_r(RDI, RAX)
    a.store8_ri(RDI, ord("'"), 1)
    a.store8_ri(RDI, 0x0A, 2)
    a.mov_rr(RSI, RDI)
    a.mov_ri(RDX, 3)
    g.write_all_rsi_rdx(2)
    g.try_help()
    g.exit_(1)
    a.label("tr_need_r")
    a.inc(RSI)
    a.load8(RAX, RSI)
    a.test_rr(RAX, RAX)
    a.jnz("tr_have_r")
    a.inc(R13)
    a.load64(RBX, R15, F_ARGC)
    a.cmp_rr(R13, RBX)
    a.jge("tr_missing_arg")
    g.argv_i(R13, RSI)
    a.label("tr_have_r")
    a.store64(R15, RSI, F_REF)
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_SEENREF)
    a.jmp("tr_next")
    a.label("tr_need_s")
    a.inc(RSI)
    a.load8(RAX, RSI)
    a.test_rr(RAX, RAX)
    a.jnz("tr_have_s")
    a.inc(R13)
    a.load64(RBX, R15, F_ARGC)
    a.cmp_rr(R13, RBX)
    a.jge("tr_missing_arg")
    g.argv_i(R13, RSI)
    a.label("tr_have_s")
    a.store64(R15, RSI, F_PTR)
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_SEEN)
    a.jmp("tr_next")
    a.label("tr_long")
    g.eq_opt(RSI, "long_c", "tr_lc", "tr_lo")
    a.label("tr_lc")
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_NOCREATE)
    a.jmp("tr_next")
    a.label("tr_lo")
    g.eq_opt(RSI, "long_o", "tr_loo", "tr_lr")
    a.label("tr_loo")
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_BLOCK)
    a.jmp("tr_next")
    a.label("tr_lr")
    g.eq_opt(RSI, "long_r", "tr_lref", "tr_lreq")
    a.label("tr_lref")
    a.inc(R13)
    a.load64(RBX, R15, F_ARGC)
    a.cmp_rr(R13, RBX)
    a.jge("tr_missing_arg")
    g.argv_i(R13, RSI)
    a.store64(R15, RSI, F_REF)
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_SEENREF)
    a.jmp("tr_next")
    a.label("tr_lreq")
    a.load64(RSI, R15, F_NAME)
    starts_with(g, RSI, "long_r_eq", "tr_lreqy", "tr_ls")
    a.label("tr_lreqy")
    a.load64(RSI, R15, F_NAME)
    a.add_ri(RSI, 12)
    a.store64(R15, RSI, F_REF)
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_SEENREF)
    a.jmp("tr_next")
    a.label("tr_ls")
    a.load64(RSI, R15, F_NAME)
    g.eq_opt(RSI, "long_s", "tr_lsize", "tr_lseq")
    a.label("tr_lsize")
    a.inc(R13)
    a.load64(RBX, R15, F_ARGC)
    a.cmp_rr(R13, RBX)
    a.jge("tr_missing_arg")
    g.argv_i(R13, RSI)
    a.store64(R15, RSI, F_PTR)
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_SEEN)
    a.jmp("tr_next")
    a.label("tr_lseq")
    a.load64(RSI, R15, F_NAME)
    starts_with(g, RSI, "long_s_eq", "tr_lseqy", "tr_badlong")
    a.label("tr_lseqy")
    a.load64(RSI, R15, F_NAME)
    a.add_ri(RSI, 7)
    a.store64(R15, RSI, F_PTR)
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_SEEN)
    a.jmp("tr_next")
    a.label("tr_badlong")
    g.write_prog_err()
    werr(g, "badlong")
    a.load64(RSI, R15, F_NAME)
    g.write_cstr(RSI, 2)
    werr(g, "qnl")
    g.try_help()
    g.exit_(1)
    a.label("tr_missing_arg")
    g.write_prog_err()
    werr(g, "needarg")
    a.lea_base_disp(RSI, R15, F_SCRATCH)
    a.store8_ri(RSI, ord("s"))
    a.store8_ri(RSI, ord("'"), 1)
    a.store8_ri(RSI, 0x0A, 2)
    a.mov_ri(RDX, 3)
    g.write_all_rsi_rdx(2)
    g.try_help()
    g.exit_(1)
    a.label("tr_dashdash")
    a.inc(R13)
    a.jmp("tr_scandone")
    a.label("tr_next")
    a.inc(R13)
    a.jmp("tr_scan")
    a.label("tr_scandone")
    a.store64(R15, R13, F_IDX)
    # validate option mix
    a.load64(RAX, R15, F_SEEN)
    a.load64(RCX, R15, F_SEENREF)
    a.test_rr(RAX, RAX)
    a.jnz("tr_havesize")
    a.test_rr(RCX, RCX)
    a.jnz("tr_refonly")
    g.write_prog_err()
    werr(g, "misss")
    g.try_help()
    g.exit_(1)
    a.label("tr_refonly")
    a.load64(RAX, R15, F_BLOCK)
    a.test_rr(RAX, RAX)
    a.jz("tr_parse_done_ref")
    g.write_prog_err()
    werr(g, "blk")
    g.try_help()
    g.exit_(1)
    a.label("tr_havesize")
    a.test_rr(RCX, RCX)
    a.jz("tr_parse_size")
    # reference + size: size must be relative
    a.load64(RSI, R15, F_PTR)
    skip_spaces(g, RSI)
    a.load8(RAX, RSI)
    a.cmp_ri(RAX, ord("+"))
    a.je("tr_parse_size")
    a.cmp_ri(RAX, ord("-"))
    a.je("tr_parse_size")
    a.cmp_ri(RAX, ord("<"))
    a.je("tr_parse_size")
    a.cmp_ri(RAX, ord(">"))
    a.je("tr_parse_size")
    a.cmp_ri(RAX, ord("/"))
    a.je("tr_parse_size")
    a.cmp_ri(RAX, ord("%"))
    a.je("tr_parse_size")
    g.write_prog_err()
    werr(g, "both")
    g.try_help()
    g.exit_(1)
    a.label("tr_parse_size")
    a.load64(RSI, R15, F_PTR)
    skip_spaces(g, RSI)
    a.xor32(RBX)  # relop: 0 abs, 1 +, 2 -, 3 <, 4 >, 5 /, 6 %
    a.load8(RAX, RSI)
    a.cmp_ri(RAX, ord("+"))
    a.jne("tr_rminus")
    a.mov_ri(RBX, 1)
    a.inc(RSI)
    a.jmp("tr_afterop")
    a.label("tr_rminus")
    a.cmp_ri(RAX, ord("-"))
    a.jne("tr_rlt")
    a.mov_ri(RBX, 2)
    a.inc(RSI)
    a.jmp("tr_afterop")
    a.label("tr_rlt")
    a.cmp_ri(RAX, ord("<"))
    a.jne("tr_rgt")
    a.mov_ri(RBX, 3)
    a.inc(RSI)
    a.jmp("tr_afterop")
    a.label("tr_rgt")
    a.cmp_ri(RAX, ord(">"))
    a.jne("tr_rdiv")
    a.mov_ri(RBX, 4)
    a.inc(RSI)
    a.jmp("tr_afterop")
    a.label("tr_rdiv")
    a.cmp_ri(RAX, ord("/"))
    a.jne("tr_rmod")
    a.mov_ri(RBX, 5)
    a.inc(RSI)
    a.jmp("tr_afterop")
    a.label("tr_rmod")
    a.cmp_ri(RAX, ord("%"))
    a.jne("tr_afterop")
    a.mov_ri(RBX, 6)
    a.inc(RSI)
    a.label("tr_afterop")
    a.store64(R15, RBX, F_REL)
    skip_spaces(g, RSI)
    # reject a second relative operator such as +> or >+
    a.load8(RAX, RSI)
    a.cmp_ri(RAX, ord("+"))
    a.je("tr_badsize")
    a.cmp_ri(RAX, ord("-"))
    a.je("tr_negnum")
    a.jmp("tr_num")
    a.label("tr_negnum")
    # absolute negative size is invalid; relative already consumed '-'
    a.load64(RAX, R15, F_REL)
    a.test_rr(RAX, RAX)
    a.jnz("tr_badsize")
    a.jmp("tr_badsize")
    a.label("tr_num")
    parse_u64_ptr(g, RSI, R14, "tr_badsize")
    # optional suffix
    a.load8(RAX, RSI)
    a.test_rr(RAX, RAX)
    a.jz("tr_sizedone")
    a.cmp_ri(RAX, 0x20)
    a.je("tr_sizedone")
    # b = 512
    a.cmp_ri(RAX, ord("b"))
    a.jne("tr_sufk")
    a.imul_ri(R14, 512)
    a.inc(RSI)
    a.jmp("tr_sufend")
    a.label("tr_sufk")
    a.mov_ri(R8, 1024)
    a.cmp_ri(RAX, ord("K"))
    a.je("tr_mul")
    a.cmp_ri(RAX, ord("k"))
    a.je("tr_mul")
    a.mov_ri(R8, 1024 * 1024)
    a.cmp_ri(RAX, ord("M"))
    a.je("tr_mul")
    a.mov_ri(R8, 1024 * 1024 * 1024)
    a.cmp_ri(RAX, ord("G"))
    a.je("tr_mul")
    a.jmp("tr_badsize")
    a.label("tr_mul")
    a.mov_rr(RAX, R14)
    a.mul64(R8)
    a.test_rr(RDX, RDX)
    a.jnz("tr_badsize")
    a.mov_rr(R14, RAX)
    a.inc(RSI)
    # optional iB or B
    a.load8(RAX, RSI)
    a.cmp_ri(RAX, ord("i"))
    a.jne("tr_sufb")
    a.inc(RSI)
    a.label("tr_sufb")
    a.load8(RAX, RSI)
    a.cmp_ri(RAX, ord("B"))
    a.jne("tr_sufend")
    a.inc(RSI)
    a.label("tr_sufend")
    a.load8(RAX, RSI)
    a.test_rr(RAX, RAX)
    a.jnz("tr_badsize")
    a.label("tr_sizedone")
    a.store64(R15, R14, F_SIZE)
    a.jmp("tr_afterparse")
    a.label("tr_parse_done_ref")
    a.xor32(RAX)
    a.store64(R15, RAX, F_REL)
    a.label("tr_afterparse")
    # need at least one file
    a.load64(R13, R15, F_IDX)
    a.load64(RBX, R15, F_ARGC)
    a.cmp_rr(R13, RBX)
    a.jl("tr_files")
    g.write_prog_err()
    werr(g, "missf")
    g.try_help()
    g.exit_(1)
    a.label("tr_badsize")
    g.write_prog_err()
    werr(g, "badsize")
    g.exit_(1)
    # reference size
    a.label("tr_files")
    a.load64(RAX, R15, F_SEENREF)
    a.test_rr(RAX, RAX)
    a.jz("tr_loop")
    a.load64(RSI, R15, F_REF)
    stat_path(g, RSI, F_STAT, 0)
    a.test_rr(RAX, RAX)
    a.js("tr_ref_fail")
    a.load64(RAX, R15, F_STAT + 48)  # st_size
    a.store64(R15, RAX, F_REF)  # reuse as size value? keep separately
    a.store64(R15, RAX, F_COUNT)
    a.load64(RAX, R15, F_SEEN)
    a.test_rr(RAX, RAX)
    a.jnz("tr_loop")
    a.load64(RAX, R15, F_COUNT)
    a.store64(R15, RAX, F_SIZE)
    a.jmp("tr_loop")
    a.label("tr_ref_fail")
    a.store64(R15, RAX, F_TMP)
    g.write_prog_err()
    werr(g, "cantopen")
    a.load64(RSI, R15, F_REF)
    g.write_cstr(RSI, 2)
    werr(g, "forwr")
    a.load64(RAX, R15, F_TMP)
    emit_write_errno(g)
    g.exit_(1)

    a.label("tr_loop")
    a.load64(R13, R15, F_IDX)
    a.load64(RBX, R15, F_ARGC)
    a.cmp_rr(R13, RBX)
    a.jge("tr_exit")
    g.argv_i(R13, RSI)
    a.store64(R15, RSI, F_NAME)
    # if no-create, stat and skip missing
    a.load64(RAX, R15, F_NOCREATE)
    a.test_rr(RAX, RAX)
    a.jz("tr_open")
    a.load64(RSI, R15, F_NAME)
    stat_path(g, RSI, F_STAT2, 0)
    a.test_rr(RAX, RAX)
    a.js("tr_nextfile")
    a.label("tr_open")
    a.load64(RSI, R15, F_NAME)
    # O_WRONLY|O_NONBLOCK, plus O_CREAT unless no-create
    a.load64(RAX, R15, F_NOCREATE)
    a.test_rr(RAX, RAX)
    a.jnz("tr_open_nc")
    open_path(g, RSI, O_WRONLY | O_NONBLOCK | O_CREAT, 0o666)
    a.jmp("tr_opened")
    a.label("tr_open_nc")
    a.load64(RSI, R15, F_NAME)
    open_path(g, RSI, O_WRONLY | O_NONBLOCK, 0)
    a.label("tr_opened")
    a.test_rr(RAX, RAX)
    a.js("tr_open_fail")
    a.store64(R15, RAX, F_FD)
    # fstat
    sysc(g, SYS_FSTAT, "fstat")
    a.load64(RDI, R15, F_FD)
    a.lea_base_disp(RSI, R15, F_STAT)
    a.syscall("fstat")
    a.load64(RAX, R15, F_STAT + 24)  # st_mode
    a.mov_ri(RCX, S_IFMT)
    a.and_ri(RAX, S_IFMT)
    a.cmp_ri(RAX, S_IFDIR)
    a.je("tr_isdir")
    a.cmp_ri(RAX, S_IFIFO)
    a.je("tr_fifo")
    # compute target size
    a.load64(R14, R15, F_STAT + 48)
    a.load64(RBX, R15, F_SIZE)
    a.load64(RAX, R15, F_BLOCK)
    a.test_rr(RAX, RAX)
    a.jz("tr_noblk")
    a.load64(R8, R15, F_STAT + 56)  # st_blksize
    a.test_rr(R8, R8)
    a.jnz("tr_blkok")
    a.mov_ri(R8, 512)
    a.label("tr_blkok")
    a.mov_rr(RAX, RBX)
    a.mul64(R8)
    a.test_rr(RDX, RDX)
    a.jnz("tr_over")
    a.mov_rr(RBX, RAX)
    a.label("tr_noblk")
    a.load64(RAX, R15, F_REL)
    a.test_rr(RAX, RAX)
    a.jz("tr_abs")
    a.cmp_ri(RAX, 1)
    a.jne("tr_rel2")
    a.add_rr(R14, RBX)
    a.jmp("tr_got")
    a.label("tr_rel2")
    a.cmp_ri(RAX, 2)
    a.jne("tr_rel3")
    a.cmp_rr(R14, RBX)
    a.jae("tr_subok")
    a.xor32(R14)
    a.jmp("tr_got")
    a.label("tr_subok")
    a.sub_rr(R14, RBX)
    a.jmp("tr_got")
    a.label("tr_rel3")
    a.cmp_ri(RAX, 3)
    a.jne("tr_rel4")
    a.cmp_rr(R14, RBX)
    a.jbe("tr_got")
    a.mov_rr(R14, RBX)
    a.jmp("tr_got")
    a.label("tr_rel4")
    a.cmp_ri(RAX, 4)
    a.jne("tr_rel5")
    a.cmp_rr(R14, RBX)
    a.jae("tr_got")
    a.mov_rr(R14, RBX)
    a.jmp("tr_got")
    a.label("tr_rel5")
    a.cmp_ri(RAX, 5)
    a.jne("tr_rel6")
    a.test_rr(RBX, RBX)
    a.jz("tr_badsize")
    a.mov_rr(RAX, R14)
    a.xor32(RDX)
    a.div(RBX)
    a.mov_rr(R14, RAX)
    a.jmp("tr_got")
    a.label("tr_rel6")
    a.test_rr(RBX, RBX)
    a.jz("tr_badsize")
    a.mov_rr(RAX, R14)
    a.xor32(RDX)
    a.div(RBX)
    a.mov_rr(R14, RDX)
    a.jmp("tr_got")
    a.label("tr_abs")
    a.mov_rr(R14, RBX)
    a.label("tr_got")
    # reject size with high bit set as overflow for this implementation
    a.test_rr(R14, R14)
    a.js("tr_over")
    sysc(g, SYS_FTRUNCATE, "ftruncate")
    a.load64(RDI, R15, F_FD)
    a.mov_rr(RSI, R14)
    a.syscall("ftruncate")
    a.test_rr(RAX, RAX)
    a.js("tr_trunc_fail")
    a.load64(RDI, R15, F_FD)
    close_reg(g, RDI)
    a.jmp("tr_nextfile")
    a.label("tr_fifo")
    a.load64(RDI, R15, F_FD)
    close_reg(g, RDI)
    a.jmp("tr_nextfile")
    a.label("tr_isdir")
    a.load64(RDI, R15, F_FD)
    close_reg(g, RDI)
    a.mov_ri(RAX, -21)
    a.jmp("tr_trunc_fail_closed")
    a.label("tr_over")
    a.load64(RDI, R15, F_FD)
    close_reg(g, RDI)
    g.write_prog_err()
    werr(g, "badsize")
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_STATUS)
    a.jmp("tr_nextfile")
    a.label("tr_open_fail")
    a.store64(R15, RAX, F_TMP)
    g.write_prog_err()
    werr(g, "cantopen")
    a.load64(RSI, R15, F_NAME)
    g.write_cstr(RSI, 2)
    werr(g, "forwr")
    a.load64(RAX, R15, F_TMP)
    emit_write_errno(g)
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_STATUS)
    a.jmp("tr_nextfile")
    a.label("tr_trunc_fail")
    a.store64(R15, RAX, F_TMP)
    a.load64(RDI, R15, F_FD)
    close_reg(g, RDI)
    a.load64(RAX, R15, F_TMP)
    a.label("tr_trunc_fail_closed")
    a.store64(R15, RAX, F_TMP)
    g.write_prog_err()
    werr(g, "cantrunc")
    a.load64(RSI, R15, F_NAME)
    g.write_cstr(RSI, 2)
    werr(g, "sep")
    a.load64(RAX, R15, F_TMP)
    emit_write_errno(g)
    a.mov_ri(RAX, 1)
    a.store64(R15, RAX, F_STATUS)
    a.label("tr_nextfile")
    a.load64(R13, R15, F_IDX)
    a.inc(R13)
    a.store64(R15, R13, F_IDX)
    a.jmp("tr_loop")
    a.label("tr_exit")
    g.exit_(None)
    g.finish(intent_fp(
        "truncate",
        "Shrink or extend files. Support `-c`, `-o`, `-r`, `-s`, relative sizes, and size suffixes.",
        sorted(g.sys),
    ))


def main() -> None:
    emit_truncate()
    from gen_fp_ln import emit_ln
    emit_ln()
    from gen_fp_split import emit_split
    emit_split()
    from gen_fp_rest import main as emit_rest
    emit_rest()
    print("generated file/process batch")


if __name__ == "__main__":
    main()
